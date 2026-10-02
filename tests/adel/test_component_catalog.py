from src.adel.component_catalog import COMPONENT_CATALOG
from src.adel.service import ADELService
from src.simulator.solver import NetlistSolver


def test_catalog_has_broad_component_set():
    assert len(COMPONENT_CATALOG) >= 30
    for key, meta in COMPONENT_CATALOG.items():
        assert meta["label"]
        assert meta["terminals"]
        assert "properties" in meta
        assert isinstance(meta["simulatable"], bool)


def test_component_name_is_real_name_not_property(tmp_path):
    service = ADELService(tmp_path, solver=NetlistSolver())
    c = service.add_component("R1", "resistor", properties={"resistance": 100})
    service.set_property(c.id, "name", "R100")
    assert c.name == "R100"
    assert "name" not in c.properties
