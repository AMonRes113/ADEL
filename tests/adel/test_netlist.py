from src.adel.model import WorkspaceState
from src.simulator.solver import NetlistSolver

def test_series_circuit_mna():
    w=WorkspaceState(); b=w.add_component('B1','battery',properties={'voltage':12},terminals=['+','-']); r1=w.add_component('R1','resistor',properties={'resistance':100}); r2=w.add_component('R2','resistor',properties={'resistance':200})
    w.connect(b.id,'+',r1.id,'A'); w.connect(r1.id,'B',r2.id,'A'); w.connect(r2.id,'B',b.id,'-')
    out=NetlistSolver().solve_workspace(w)
    assert out['status']=='ok'; assert abs(out['components']['R1']['current']-.04)<1e-9; assert abs(out['components']['R2']['voltage']-8)<1e-9

def test_parallel_circuit_mna():
    w=WorkspaceState(); b=w.add_component('B1','battery',properties={'voltage':12},terminals=['+','-']); r1=w.add_component('R1','resistor',properties={'resistance':100}); r2=w.add_component('R2','resistor',properties={'resistance':100})
    w.connect(b.id,'+',r1.id,'A'); w.connect(r1.id,'B',b.id,'-'); w.connect(b.id,'+',r2.id,'A'); w.connect(r2.id,'B',b.id,'-')
    out=NetlistSolver().solve_workspace(w)
    assert out['status']=='ok'; assert abs(out['components']['R1']['current']-.12)<1e-9; assert abs(out['components']['R2']['current']-.12)<1e-9

def test_unconnected_terminal_diagnostic():
    w=WorkspaceState(); w.add_component('R1','resistor',properties={'resistance':100})
    out=NetlistSolver().solve_workspace(w)
    assert out['status']=='error'; assert out['diagnostics'][0]['type']=='unconnected_terminal'
