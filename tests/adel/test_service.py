from src.adel.service import ADELService
from src.simulator.solver import NetlistSolver

def test_service_experiment_and_save(tmp_path):
    s=ADELService(tmp_path, solver=NetlistSolver())
    b=s.add_component('B1','battery',properties={'voltage':12},terminals=['+','-'])
    r=s.add_component('R1','resistor',properties={'resistance':100})
    s.connect(b.id,'+',r.id,'A'); s.connect(r.id,'B',b.id,'-')
    e=s.create_experiment('Ohm','La corriente será 0.12 A')
    run=s.run_experiment(e.id,'base')
    assert run.result['status']=='ok'
    p=s.save(); assert p.exists()
    assert s.diagnostics_report()['ok']
