from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from .model import WorkspaceState

FORMAT_VERSION = "3.3"

class ProjectStore:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def path_for(self, project_id: str) -> Path:
        return self.root / f"{project_id}.adel"

    def save(self, workspace: WorkspaceState, experiments: list[dict[str, Any]] | None = None) -> Path:
        payload = {"format": "ADEL", "format_version": FORMAT_VERSION, "workspace": workspace.to_dict(), "experiments": experiments or []}
        path = self.path_for(workspace.project_id)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)
        return path

    def load(self, project_id: str) -> tuple[WorkspaceState, list[dict[str, Any]]]:
        path = self.path_for(project_id)
        data = json.loads(path.read_text(encoding="utf-8"))
        data = self.migrate(data)
        return WorkspaceState.from_dict(data["workspace"]), data.get("experiments", [])

    def migrate(self, data: dict[str, Any]) -> dict[str, Any]:
        """Migración conservadora: nunca destruye campos desconocidos."""
        version=str(data.get("format_version", "1.0"))
        if "workspace" not in data and "components" in data:
            data={"format":"ADEL","format_version":"2.0","workspace":data,"experiments":data.get("experiments",[])}
        data.setdefault("format","ADEL")
        data["format_version"]=FORMAT_VERSION
        ws=data.setdefault("workspace",{})
        ws.setdefault("version",FORMAT_VERSION)
        ws.setdefault("measurements",[])
        ws.setdefault("errors",[])
        ws.setdefault("simulation",{"status":"idle","last_run_id":None,"result":None})
        ws.setdefault("proto_board", {"rows": 5, "columns": 30, "jumpers": [], "placements": [], "selected_holes": [], "rail_breaks": [], "revision": 0})
        pb=ws.get("proto_board", {})
        if "selected_hole" in pb and "selected_holes" not in pb:
            pb["selected_holes"]=[pb.pop("selected_hole")] if pb.get("selected_hole") else []
        pb.setdefault("selected_holes", []); pb.setdefault("rail_breaks", []); pb.setdefault("revision", 0)
        return data

    def list_projects(self) -> list[dict[str, Any]]:
        out = []
        for path in sorted(self.root.glob("*.adel")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                ws = data.get("workspace", {})
                out.append({"project_id": ws.get("project_id", path.stem), "name": ws.get("project_name", path.stem), "path": str(path)})
            except Exception:
                continue
        return out
