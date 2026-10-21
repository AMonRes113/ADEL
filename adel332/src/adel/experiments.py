from __future__ import annotations
from dataclasses import dataclass, field, asdict
from time import time
from typing import Any
import uuid
import copy


def rid(): return "run_" + uuid.uuid4().hex[:10]

def eid(): return "exp_" + uuid.uuid4().hex[:10]

@dataclass
class ExperimentRun:
    run_id: str
    label: str
    snapshot: dict[str, Any]
    result: dict[str, Any] | None = None
    measurements: list[dict[str, Any]] = field(default_factory=list)
    timestamp: float = field(default_factory=time)

@dataclass
class Experiment:
    id: str
    title: str
    hypothesis: str = ""
    variables: list[dict[str, Any]] = field(default_factory=list)
    initial_state: dict[str, Any] = field(default_factory=dict)
    runs: list[ExperimentRun] = field(default_factory=list)
    conclusion: str = ""
    created_at: float = field(default_factory=time)

    def add_run(self, label: str, snapshot: dict[str, Any]) -> ExperimentRun:
        run = ExperimentRun(rid(), label, copy.deepcopy(snapshot))
        self.runs.append(run)
        return run

    def to_dict(self): return asdict(self)

    @classmethod
    def from_dict(cls, d):
        return cls(id=d["id"], title=d["title"], hypothesis=d.get("hypothesis", ""), variables=d.get("variables", []), initial_state=d.get("initial_state", {}), runs=[ExperimentRun(**r) for r in d.get("runs", [])], conclusion=d.get("conclusion", ""), created_at=d.get("created_at", time()))

def new_experiment(title: str, hypothesis: str, workspace: dict[str, Any]) -> Experiment:
    return Experiment(eid(), title, hypothesis, initial_state=copy.deepcopy(workspace))
