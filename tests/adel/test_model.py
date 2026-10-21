from src.adel.model import WorkspaceState

def test_workspace_roundtrip():
    w=WorkspaceState(project_name='demo')
    r=w.add_component('R1','resistor',properties={'resistance':100})
    b=w.add_component('B1','battery',properties={'voltage':12},terminals=['+','-'])
    w.connect(b.id,'+',r.id,'A'); w.connect(r.id,'B',b.id,'-')
    d=w.to_dict(); x=WorkspaceState.from_dict(d)
    assert x.project_name=='demo'; assert len(x.components)==2; assert len(x.connections)==2

def test_connection_rejects_unknown_terminal_and_deduplicates_reverse():
    from src.adel.model import WorkspaceState
    ws=WorkspaceState()
    a=ws.add_component('A','resistor',terminals=['A','B'])
    b=ws.add_component('B','resistor',terminals=['A','B'])
    c1=ws.connect(a.id,'A',b.id,'B')
    c2=ws.connect(b.id,'B',a.id,'A')
    assert c1.id == c2.id
    assert len(ws.connections)==1
    try:
        ws.connect(a.id,'NOPE',b.id,'A')
    except ValueError:
        pass
    else:
        assert False
