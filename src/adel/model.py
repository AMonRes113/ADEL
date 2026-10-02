from __future__ import annotations
from dataclasses import asdict, dataclass, field
from typing import Any
import copy, time, uuid

def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"

@dataclass
class ComponentModel:
    id: str
    name: str
    type: str
    x: float = 0.0
    y: float = 0.0
    properties: dict[str, Any] = field(default_factory=dict)
    terminals: list[str] = field(default_factory=list)
    property_history: list[dict[str, Any]] = field(default_factory=list)

@dataclass
class ConnectionModel:
    id: str
    from_component: str
    from_terminal: str
    to_component: str
    to_terminal: str

@dataclass
class Measurement:
    id: str
    instrument: str
    source: str
    value: float
    unit: str
    timestamp: float = field(default_factory=time.time)
    run_id: str | None = None

@dataclass
class ProtoBoardState:
    rows: int = 5
    columns: int = 30
    jumpers: list[dict[str, Any]] = field(default_factory=list)
    placements: list[dict[str, Any]] = field(default_factory=list)
    selected_holes: list[str] = field(default_factory=list)
    rail_breaks: list[int] = field(default_factory=list)
    revision: int = 0
    def clone(self): return copy.deepcopy(self)

@dataclass
class WorkspaceState:
    version: str = "3.3"
    project_id: str = field(default_factory=lambda: new_id("project"))
    project_name: str = "Sin título"
    components: list[ComponentModel] = field(default_factory=list)
    connections: list[ConnectionModel] = field(default_factory=list)
    measurements: list[Measurement] = field(default_factory=list)
    selection: dict[str, Any] = field(default_factory=dict)
    simulation: dict[str, Any] = field(default_factory=lambda: {"status":"idle","last_run_id":None,"result":None})
    errors: list[dict[str, Any]] = field(default_factory=list)
    active_tool: str | None = None
    active_experiment_id: str | None = None
    ui: dict[str, Any] = field(default_factory=lambda: {"active_panel":"circuit","layout":"default","mode":"normal","flow_visible":False})
    proto_board: ProtoBoardState = field(default_factory=ProtoBoardState)
    def clone(self): return copy.deepcopy(self)
    def to_dict(self): return asdict(self)
    @classmethod
    def from_dict(cls, data):
        comps=[]
        for x in data.get("components",[]):
            x=dict(x); x.setdefault("property_history",[]); comps.append(ComponentModel(**x))
        pb=dict(data.get("proto_board",{})); pb.pop("selected_hole",None); pb.setdefault("selected_holes",[]); pb.setdefault("rail_breaks",[]); pb.setdefault("revision",0)
        return cls(version=data.get("version","3.3"),project_id=data.get("project_id",new_id("project")),project_name=data.get("project_name","Sin título"),components=comps,connections=[ConnectionModel(**x) for x in data.get("connections",[])],measurements=[Measurement(**x) for x in data.get("measurements",[])],selection=data.get("selection",{}),simulation=data.get("simulation",{"status":"idle","last_run_id":None,"result":None}),errors=data.get("errors",[]),active_tool=data.get("active_tool"),active_experiment_id=data.get("active_experiment_id"),ui=data.get("ui",{}),proto_board=ProtoBoardState(**pb))
    def add_component(self,name,type_,x=100,y=100,properties=None,terminals=None):
        if any(c.name==name for c in self.components): raise ValueError(f"Ya existe un componente llamado {name}")
        c=ComponentModel(new_id("cmp"),name,type_,x,y,properties or {},terminals or ["A","B"])
        self.components.append(c); return c
    def remove_component(self,component_id):
        self.components=[c for c in self.components if c.id!=component_id]
        self.connections=[c for c in self.connections if c.from_component!=component_id and c.to_component!=component_id]
        if self.selection.get("component_id")==component_id: self.selection={}
    def connect(self,from_component,from_terminal,to_component,to_terminal):
        if from_component==to_component and from_terminal==to_terminal: raise ValueError("No se puede conectar un terminal consigo mismo")
        by={c.id:c for c in self.components}
        if from_component not in by or to_component not in by: raise ValueError("La conexión referencia un componente inexistente")
        if from_terminal not in by[from_component].terminals or to_terminal not in by[to_component].terminals: raise ValueError("La conexión referencia un terminal inexistente")
        for e in self.connections:
            if ((e.from_component,e.from_terminal,e.to_component,e.to_terminal)==(from_component,from_terminal,to_component,to_terminal) or (e.from_component,e.from_terminal,e.to_component,e.to_terminal)==(to_component,to_terminal,from_component,from_terminal)): return e
        c=ConnectionModel(new_id("wire"),from_component,from_terminal,to_component,to_terminal); self.connections.append(c); return c
