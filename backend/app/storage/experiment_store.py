"""
Experiment Store
================
Tracks saved experiments (metadata + CSV path) in memory and on disk.
Uses JSON files for persistence.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional

logger = logging.getLogger("battery_twin.store")

STORE_PATH = "data/experiments/experiments_index.json"


@dataclass
class ExperimentRecord:
    id: str
    name: str
    status: str
    start_time_utc: Optional[str]
    end_time_utc: Optional[str]
    csv_path: Optional[str]
    config: Optional[dict]
    notes: str = ""


class ExperimentStore:
    def __init__(self):
        self._records: Dict[str, ExperimentRecord] = {}
        self._load_index()

    def _load_index(self):
        if os.path.exists(STORE_PATH):
            try:
                with open(STORE_PATH) as f:
                    data = json.load(f)
                for r in data:
                    rec = ExperimentRecord(**r)
                    self._records[rec.id] = rec
                logger.info("Loaded %d experiment records.", len(self._records))
            except Exception as exc:
                logger.warning("Could not load experiment index: %s", exc)

    def _save_index(self):
        os.makedirs(os.path.dirname(STORE_PATH), exist_ok=True)
        try:
            with open(STORE_PATH, "w") as f:
                json.dump([asdict(r) for r in self._records.values()], f, indent=2)
        except Exception as exc:
            logger.warning("Could not save experiment index: %s", exc)

    def upsert(self, record: ExperimentRecord):
        self._records[record.id] = record
        self._save_index()

    def get(self, experiment_id: str) -> Optional[ExperimentRecord]:
        if experiment_id not in self._records:
            self._load_index()
        return self._records.get(experiment_id)

    def list_all(self) -> List[ExperimentRecord]:
        self._load_index()
        return sorted(
            self._records.values(),
            key=lambda r: r.start_time_utc or "",
            reverse=True,
        )

    def delete(self, experiment_id: str) -> bool:
        if experiment_id in self._records:
            del self._records[experiment_id]
            self._save_index()
            return True
        return False

    def from_state(self, state) -> ExperimentRecord:
        """Create/update a record from a SimulationState."""
        cfg = None
        if state.config:
            from dataclasses import asdict
            cfg = asdict(state.config)

        previous = self.get(state.experiment_id)
        rec = ExperimentRecord(
            id=state.experiment_id,
            name=state.experiment_name,
            status=state.status.value if hasattr(state.status, "value") else str(state.status),
            start_time_utc=state.start_time_utc,
            end_time_utc=state.end_time_utc,
            csv_path=state.csv_path,
            config=cfg,
            notes=previous.notes if previous else "",
        )
        self.upsert(rec)
        return rec
