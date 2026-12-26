"""Regression suite. Run from backend: python -m tools.verify_api."""
import asyncio
import csv
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import main as entry
from app.simulation import experiment_runner as runners
from app.simulation.experiment_runner import ExperimentRunner, SimulationConfig, SimStatus
from app.storage import experiment_store as stores
from app.validation.metrics import compute_metrics

class TestMetrics(unittest.TestCase):
    def test_constant_reference_and_nonfinite_inputs(self):
        self.assertEqual(compute_metrics([2,2],[2,2])["r2"],1.0)
        self.assertIsNone(compute_metrics([2,2],[1,2])["r2"])
        json.dumps(compute_metrics([2,2],[1,2]),allow_nan=False)
        for a,b in (([float("nan")],[0]),([[1]],[[2]]),([1],[1,2])):
            with self.assertRaises(ValueError):compute_metrics(a,b)

class TestRunner(unittest.IsolatedAsyncioTestCase):
    async def test_pause_rejects_overlapping_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            runner=ExperimentRunner(tmp)
            config=SimulationConfig(duration_s=20,experiment_name="pause_regression")
            first=await runner.start(config)
            await runner.pause()
            self.assertEqual(runner.state.status,SimStatus.PAUSED)
            with self.assertRaises(RuntimeError):await runner.start(config)
            self.assertEqual(runner.state.experiment_id,first)
            await runner.stop()
            await asyncio.wait_for(runner._task,10)
            self.assertEqual(runner.state.status,SimStatus.IDLE)

class TestAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)
        cls.runner=ExperimentRunner(cls.root)
        cls.patches=[
            patch.object(stores,"STORE_PATH",str(cls.root/"index.json")),
            patch.object(runners,"_runner",cls.runner)
        ]
        for p in cls.patches:p.start()
        cls.store_patch=patch.object(entry,"experiment_store",stores.ExperimentStore())
        cls.store_patch.start()
        cls.context=TestClient(entry.app)
        cls.client=cls.context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None,None,None)
        cls.store_patch.stop()
        for p in reversed(cls.patches):p.stop()
        cls.tmp.cleanup()

    def test_profile_preview(self):
        r=self.client.get("/api/simulation/profile/variable_load",params={"duration_s":1001,"dt_s":1})
        self.assertEqual(r.status_code,200,r.text)
        data=r.json()["data"]
        self.assertEqual(len(data),500)
        self.assertEqual(data[0]["time_s"],0)
        self.assertEqual(data[-1]["time_s"],1000)
        self.assertTrue(all(a["time_s"]<b["time_s"] for a,b in zip(data,data[1:])))
        from app.simulation.load_profile import build_profile
        expected=build_profile("variable_load",1001,1,2)
        for row in data:
            self.assertAlmostEqual(row["current_A"],expected[int(row["time_s"])])

    def test_invalid_request_bounds(self):
        for url in ("/api/simulation/profile/constant_low?dt_s=0",
                    "/api/simulation/profile/constant_low?duration_s=100000",
                    "/api/simulation/measurements?n=0",
                    "/api/simulation/measurements?n=3601"):
            self.assertEqual(self.client.get(url).status_code,422,url)
        for body in ({"load_profile":"unknown"},{"load_profile":"custom"},
                     {"load_profile":"custom","custom_breakpoints":[[1,2],[0,3]]},
                     {"rng_seed":-1}):
            self.assertEqual(self.client.post("/api/simulation/start",json=body).status_code,422,body)

    def test_full_flow(self):
        c=self.client
        # No user-controlled filename in generated CSV; metadata is preserved.
        body={"experiment_name":"sample regression / metadata","duration_s":3,"dt_s":1,
              "load_profile":"constant_low","initial_soc_percent":90,
              "noise_std_v":0,"noise_std_i":0}
        r=c.post("/api/simulation/start",json=body)
        self.assertEqual(r.status_code,200,r.text)
        eid=r.json()["experiment_id"]
        end=time.monotonic()+60
        while time.monotonic()<end:
            state=c.get("/api/simulation/status").json()
            if state["status"] in ("completed","error"):break
            time.sleep(.05)
        self.assertEqual(state["status"],"completed",state)
        self.assertEqual(state["completed_steps"],3)
        self.assertEqual(state["config"]["dt_s"],1)
        self.assertEqual(state["config"]["initial_soc_percent"],90)
        self.assertEqual(len(c.get("/api/simulation/measurements?n=2").json()),2)
        # Record must exist before the first listing request.
        rec=c.get("/api/experiments/"+eid)
        self.assertEqual(rec.status_code,200,rec.text)
        self.assertEqual(rec.json()["name"],body["experiment_name"])
        self.assertEqual(Path(rec.json()["csv_path"]).parent,self.root)
        self.assertEqual(Path(rec.json()["csv_path"]).name,eid+".csv")
        self.assertEqual(c.post("/api/experiments/"+eid+"/notes",json={"notes":"regression note"}).status_code,200)
        listing=c.get("/api/experiments/").json()
        self.assertEqual(next(r for r in listing if r["id"]==eid)["notes"],"regression note")
        rows=list(csv.DictReader(c.get("/api/experiments/"+eid+"/download").text.splitlines()))
        self.assertEqual(len(rows),3)
        self.assertTrue(all(row["ai_soc_percent"] for row in rows))
        m=c.post("/api/validation/analyze",json={"experiment_id":eid})
        self.assertEqual(m.status_code,200,m.text)
        self.assertEqual(m.json()["ai_vs_reference"]["n_samples"],3)
        self.assertEqual(c.delete("/api/experiments/"+eid).status_code,200)
        self.assertFalse(any(r["id"]==eid for r in c.get("/api/experiments/").json()))
        self.assertEqual(c.get("/api/experiments/"+eid).status_code,404)

if __name__=="__main__":
    unittest.main(verbosity=2)
