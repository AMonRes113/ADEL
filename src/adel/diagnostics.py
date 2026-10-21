from __future__ import annotations
import importlib
from pathlib import Path
from typing import Any

class Diagnostics:
    def __init__(self, project_root: str | Path):
        self.root = Path(project_root)

    def run(self, workspace=None, ajolote=None, solver=None, store=None, classifier=None) -> dict[str, Any]:
        checks = []
        def check(name, ok, detail, severity="error"): checks.append({"name": name, "ok": bool(ok), "detail": detail, "severity": severity})
        for module in ("numpy", "fastapi", "src.adel.model", "src.simulator.solver"):
            try: importlib.import_module(module); check(f"dependency:{module}", True, "disponible")
            except Exception as e: check(f"dependency:{module}", False, str(e))
        if workspace is not None:
            check("workspace.serializable", isinstance(workspace.to_dict(), dict), "WorkspaceState serializable")
            check("workspace.version", workspace.version == "3.3", workspace.version)
        if solver is not None: check("solver.available", True, solver.__class__.__name__)
        if ajolote is not None: check("ajolote.available", True, getattr(ajolote, "VERSION", "unknown"))
        if store is not None: check("persistence.path", Path(store.root).exists(), str(store.root))
        if classifier is not None:
            metrics=getattr(classifier,"metrics",{})
            accuracy=metrics.get("accuracy")
            check("classifier.available", True, f"accuracy={accuracy}")
            check("classifier.production_gate", accuracy is not None and accuracy >= 0.80, "requiere >= 0.80 para activar como router principal", "warning")
        return {"ok": all(c["ok"] or c.get("severity")=="warning" for c in checks), "checks": checks, "warnings":[c for c in checks if c.get("severity")=="warning" and not c["ok"]]}
