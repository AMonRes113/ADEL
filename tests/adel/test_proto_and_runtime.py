from pathlib import Path
from src.adel.service import ADELService
from src.adel.model import WorkspaceState
from src.adel.persistence import ProjectStore

class FakeAjolote:
    def __init__(self):
        self.generador = None
    def conversar(self, text):
        return {"respuesta": "respuesta de prueba", "task": "general", "confidence": 1.0}

class FakeSolver:
    def solve_workspace(self, workspace):
        return {"status": "ok", "diagnostics": [], "components": {}, "nodes": {}}

def test_proto_jumper_and_component_roundtrip(tmp_path):
    s=ADELService(tmp_path, FakeAjolote(), FakeSolver())
    j=s.proto_add_jumper("top:0:0", "top:0:1")
    assert j["a"] == "top:0:0"
    p=s.proto_place("resistor", "top:0:1", "top:0:2", "R1")
    assert p["name"] == "R1"
    path=s.save()
    assert path.exists()
    ws, _=s.store.load(s.workspace.project_id)
    assert ws.proto_board.jumpers[0]["id"] == j["id"]
    assert ws.proto_board.placements[0]["name"] == "R1"

def test_proto_rejects_same_hole(tmp_path):
    s=ADELService(tmp_path)
    try:
        s.proto_add_jumper("top:0:0", "top:0:0")
    except ValueError:
        pass
    else:
        assert False

def test_chat_normalizes_ajolote_response(tmp_path):
    s=ADELService(tmp_path, FakeAjolote(), FakeSolver())
    r=s.chat("hola")
    assert r["answer"] == "respuesta de prueba"
    assert isinstance(r["answer"], str)

def test_workspace_33_has_proto_board():
    ws=WorkspaceState()
    data=ws.to_dict()
    assert data["version"] == "3.3"
    assert "proto_board" in data
    assert data["proto_board"]["columns"] == 30
