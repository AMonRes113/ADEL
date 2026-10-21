import math
from src.adel.component_catalog import COMPONENT_CATALOG
from src.adel.model import WorkspaceState
from src.simulator.solver.netlist import NetlistSolver


def test_ac_source_is_catalogued_with_wave_parameters():
    source = COMPONENT_CATALOG["ac_source"]
    assert source["terminals"] == ["+", "-"]
    assert source["properties"] == {"amplitude": 12, "frequency": 60, "phase": 0}
    assert source["simulatable"] is True


def test_ac_source_resistive_load_uses_rms_values():
    workspace = WorkspaceState()
    source = workspace.add_component(
        "AC1", "ac_source", properties={"amplitude": 12, "frequency": 60, "phase": 0}, terminals=["+", "-"]
    )
    load = workspace.add_component("R1", "resistor", properties={"resistance": 100}, terminals=["A", "B"])
    workspace.connect(source.id, "+", load.id, "A")
    workspace.connect(load.id, "B", source.id, "-")

    result = NetlistSolver().solve_workspace(workspace)
    assert result["status"] == "ok"
    assert math.isclose(result["components"]["R1"]["voltage"], 12 / math.sqrt(2), rel_tol=1e-8)
    assert math.isclose(result["components"]["R1"]["current"], 12 / math.sqrt(2) / 100, rel_tol=1e-8)
    assert math.isclose(result["components"]["R1"]["power"], 0.72, rel_tol=1e-8)
