"""Run from backend: python -m tools.verify."""
import json
import pathlib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from app.ai.model_loader import ModelLoader
from app.simulation.battery_model import BatteryModel
from app.simulation.load_profile import build_profile
from app.validation.metrics import compute_metrics
from fastapi.testclient import TestClient
from app.main import app

out = pathlib.Path("../evidence")
out.mkdir(exist_ok=True)
m = ModelLoader()
m.try_load()
assert m.is_ready, m.error_message
preds = []
for v in (3.3, 3.8, 4.1):
    feature = np.tile([v, -1., 27.], (50, 1))
    preds.append({"cell_voltage_V":v, "current_A":-1., "temperature_C":27.,
                  "soc_percent":m.predict(feature)})
assert 0 <= preds[0]["soc_percent"] < preds[1]["soc_percent"] < preds[2]["soc_percent"] <= 100
assert m.predict(np.zeros((49,3))) is None
assert m.predict(np.full((50,3), np.nan)) is None
sim = BatteryModel(initial_soc=1., noise_std_v=0., noise_std_i=0., rng_seed=42)
for _ in range(100):
    sim.step(1.,1.)
assert abs(sim.soc - (1-100/7200)) < 1e-8
apis = {}
with TestClient(app) as c:
    for url in ("/api/health","/api/model/status","/api/experiments/","/api/simulation/profiles","/api/diagnostics/health","/api/matlab/status"):
        r=c.get(url); apis[url]=r.status_code; assert r.status_code == 200
    assert c.get("/api/model/status").json()["is_ready"]
    assert c.get("/api/experiments/not-found").status_code == 404

# Fresh simulation, replay the original physics / thermal / inference pipeline.
sim = BatteryModel(initial_soc=.9, noise_std_v=0., noise_std_i=0., rng_seed=42)
rows=[]; window=[]; temp=25.; filtered=None
for step in range(150):
    current=2. if step%15<10 else 0.
    voltage,soc,power=sim.step(current,1.)
    temp += (current**2*.075-.15*(temp-25))/40
    window.append([voltage/3,-current,temp])
    window=window[-50:]
    feature=np.array([window[0]]*(50-len(window))+window)
    raw=m.predict(feature)
    assert raw is not None
    filtered=raw if filtered is None else .25*raw+.75*filtered
    rows.append((step+1,voltage,current,temp,soc*100,raw,filtered))
df=pd.DataFrame(rows,columns=["elapsed_s","pack_voltage_V","current_A","simulated_temp_C","reference_soc_percent","raw_ai_soc_percent","ai_soc_percent"])
df.to_csv(out/"fresh_simulation.csv", index=False)
metrics=compute_metrics(df.reference_soc_percent.tolist(),df.ai_soc_percent.tolist())
fig,ax=plt.subplots(2,1,figsize=(10,6),sharex=True,layout="constrained")
ax[0].plot(df.elapsed_s,df.reference_soc_percent,label="Simulated reference",color="#14365d")
ax[0].plot(df.elapsed_s,df.ai_soc_percent,label="Saved-model inference (smoothed)",color="#159a94")
ax[0].set_ylabel("SoC (%)"); ax[0].legend(); ax[0].grid(alpha=.2)
ax[1].plot(df.elapsed_s,df.pack_voltage_V,color="#14365d")
ax[1].set(xlabel="Simulation time (s)",ylabel="Pack voltage (V)"); ax[1].grid(alpha=.2)
fig.suptitle("Fresh 150-second pulsed-load simulation")
fig.savefig(out/"fresh_simulation.png",dpi=150); plt.close(fig)
saved=[]
for p in sorted(pathlib.Path("data/experiments").glob("*.csv")):
    try:
        d=pd.read_csv(p).dropna(subset=["reference_soc_percent","ai_soc_percent"])
        if len(d)>1:
            result=compute_metrics(d.reference_soc_percent.tolist(),d.ai_soc_percent.tolist())
            result["file"]=p.name
            result["logged_error_mismatch_count"]=int((abs((d.ai_soc_percent-d.reference_soc_percent)-d.soc_error_percent)>.001).sum())
            saved.append(result)
    except (ValueError, KeyError): pass
(out/"validation.json").write_text(json.dumps({"controlled_windows":preds,"api_status":apis,"fresh_simulation":metrics,"archived_csv_metrics":saved},indent=2))
print(json.dumps({"controlled_windows":preds,"fresh_simulation":metrics,"api_status":apis},indent=2))
