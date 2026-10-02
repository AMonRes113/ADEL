from __future__ import annotations
import copy, math, time
from pathlib import Path
from typing import Any
from .model import WorkspaceState, new_id
from .events import EventBus
from .persistence import ProjectStore
from .experiments import Experiment, new_experiment
from .diagnostics import Diagnostics
from .component_catalog import COMPONENT_CATALOG

class ADELService:
    def __init__(self,root:str|Path,ajolote=None,solver=None,classifier=None):
        self.root=Path(root); self.root.mkdir(parents=True,exist_ok=True)
        self.workspace=WorkspaceState(); self.events=EventBus(); self.store=ProjectStore(self.root/"projects")
        self.ajolote=ajolote; self.solver=solver; self.classifier=classifier; self.experiments={}; self.history=[]; self.diagnostics=Diagnostics(self.root)
    def _event(self,typ,**payload):
        e=self.events.publish(typ,**payload); self.history.append(e); return e
    def snapshot(self): return copy.deepcopy(self.workspace.to_dict())
    def add_component(self,name,type_,x=100,y=100,properties=None,terminals=None):
        meta=COMPONENT_CATALOG.get(type_)
        if not meta: raise ValueError(f"Tipo de componente desconocido: {type_}")
        props=copy.deepcopy(meta.get("properties",{})); props.update(properties or {})
        c=self.workspace.add_component(name,type_,x,y,props,terminals or list(meta["terminals"]))
        self._event("component_added",component=c.__dict__); return c
    def connect(self,*args,**kwargs):
        c=self.workspace.connect(*args,**kwargs); self._event("connection_created",connection=c.__dict__); return c
    def disconnect(self,connection_id):
        before=len(self.workspace.connections); self.workspace.connections=[w for w in self.workspace.connections if w.id!=connection_id]
        if len(self.workspace.connections)==before: raise KeyError(connection_id)
        self._event("connection_removed",connection_id=connection_id)
    def set_property(self,component_id,key,value):
        c=next((x for x in self.workspace.components if x.id==component_id),None)
        if not c: raise KeyError(component_id)
        old=c.name if key=="name" else c.properties.get(key)
        if key=="name":
            value=str(value).strip()
            if not value: raise ValueError("El nombre no puede estar vacío")
            if any(o.id!=c.id and o.name==value for o in self.workspace.components): raise ValueError(f"Ya existe un componente llamado {value}")
            c.name=value
        else: c.properties[key]=value
        c.property_history.append({"timestamp":time.time(),"key":key,"old":old,"new":value,"run_id":self.workspace.simulation.get("last_run_id")})
        self._event("property_changed",component_id=component_id,key=key,value=value,old=old); return c
    def property_history(self,component_id):
        c=next((x for x in self.workspace.components if x.id==component_id),None)
        if not c: raise KeyError(component_id)
        return list(reversed(c.property_history))
    def undo_property(self,component_id):
        c=next((x for x in self.workspace.components if x.id==component_id),None)
        if not c or not c.property_history: raise ValueError("No hay cambios para deshacer")
        last=c.property_history[-1]; key=last["key"]; old=last["old"]
        if key=="name": c.name=old or c.name
        elif old is None: c.properties.pop(key,None)
        else: c.properties[key]=old
        c.property_history.append({"timestamp":time.time(),"key":key,"old":last["new"],"new":old,"undo":True,"run_id":self.workspace.simulation.get("last_run_id")})
        self._event("property_changed",component_id=component_id,key=key,value=old,undo=True); return c
    def remove_component(self,component_id):
        if not any(c.id==component_id for c in self.workspace.components): raise KeyError(component_id)
        self.workspace.remove_component(component_id); self._event("component_removed",component_id=component_id)
    def set_position(self,component_id,x,y):
        c=next((x for x in self.workspace.components if x.id==component_id),None)
        if not c: raise KeyError(component_id)
        c.x=float(x); c.y=float(y); self._event("component_moved",component_id=component_id,x=c.x,y=c.y); return c
    def simulate(self):
        self.workspace.simulation={"status":"running","last_run_id":None,"result":None}; self._event("simulation_started")
        try:
            result=self.solver.solve_workspace(self.workspace) if self.solver else {"status":"no_solver"}
            run_id=new_id("run"); result["run_id"]=run_id
            result["timestamp"]=time.time(); result["flow"]=self._build_flow(result)
            self.workspace.simulation={"status":"completed","last_run_id":run_id,"result":result}; self.workspace.errors=result.get("diagnostics",[])
            self._event("simulation_finished",run_id=run_id,result=result); return result
        except Exception as exc:
            err={"type":"solver_error","severity":"error","message":str(exc)}; self.workspace.simulation={"status":"error","last_run_id":None,"result":None}; self.workspace.errors=[err]; self._event("error_detected",error=err); raise
    def _build_flow(self,result):
        if result.get("status")!="ok": return {"active":False,"wires":{},"components":{}}
        cr=result.get("components",{}); comp_flow={};
        for name,v in cr.items():
            i=float(v.get("current",0) or 0); comp_flow[name]={"current":i,"magnitude":abs(i),"direction":"forward" if i>=0 else "reverse"}
        wires={}
        by={c.id:c for c in self.workspace.components}
        for w in self.workspace.connections:
            a,b=by.get(w.from_component),by.get(w.to_component)
            vals=[]
            if a and a.name in cr and a.type not in {"battery","voltage_source"}: vals.append(cr[a.name].get("current",0))
            if b and b.name in cr and b.type not in {"battery","voltage_source"}: vals.append(cr[b.name].get("current",0))
            if not vals:
                if a and a.name in cr: vals.append(cr[a.name].get("current",0))
                if b and b.name in cr: vals.append(cr[b.name].get("current",0))
            i=float(vals[0]) if vals else 0.0
            wires[w.id]={"current":i,"magnitude":abs(i),"direction":"from" if i>=0 else "to","from":w.from_component+"."+w.from_terminal,"to":w.to_component+"."+w.to_terminal}
        return {"active":True,"wires":wires,"components":comp_flow}
    def chat(self,text):
        if not self.ajolote: return {"answer":"Ajolote no pudo iniciar. Revisa el diagnóstico del sistema.","source":"system"}
        context="Estado actual de ADEL 3.3:\n"+str(self.workspace.to_dict())
        raw=self.ajolote.conversar(context+"\n\nConsulta del usuario:\n"+text)
        if isinstance(raw,dict): return {"answer":str(raw.get("respuesta") or raw.get("answer") or ""),"source":"ollama","task":raw.get("task","general"),"confidence":raw.get("confidence",0.0)}
        return {"answer":str(raw),"source":"ollama"}
    def create_experiment(self,title,hypothesis=""):
        exp=new_experiment(title,hypothesis,self.snapshot()); self.experiments[exp.id]=exp; self.workspace.active_experiment_id=exp.id; self._event("experiment_created",experiment_id=exp.id); return exp
    def run_experiment(self,experiment_id,label="Run"):
        exp=self.experiments[experiment_id]; result=self.simulate(); run=exp.add_run(label,self.snapshot()); run.result=copy.deepcopy(result); run.measurements=copy.deepcopy(self.workspace.measurements); return run
    def compare_experiments(self,experiment_id):
        exp=self.experiments[experiment_id]; return {"experiment":exp.title,"runs":[{"run_id":r.run_id,"label":r.label,"result":r.result} for r in exp.runs]}
    def save(self): return self.store.save(self.workspace,[e.to_dict() for e in self.experiments.values()])
    def get_workspace(self): return self.workspace.to_dict()
    def get_circuit(self): return {"components":[c.__dict__ for c in self.workspace.components],"connections":[c.__dict__ for c in self.workspace.connections]}
    def get_measurements(self): return [m.__dict__ for m in self.workspace.measurements]
    def measure_instrument(self,instrument,component_name):
        result=self.workspace.simulation.get("result") or {}; components=result.get("components",{})
        if component_name not in components: raise ValueError("El componente no tiene un resultado calculado; simula primero.")
        c=components[component_name]; inst=instrument.lower()
        if inst in {"multimetro","voltimetro","voltmeter"}: value,unit=c.get("voltage"),"V"
        elif inst in {"amperimetro","ammeter"}: value,unit=c.get("current"),"A"
        elif inst in {"ohmetro","ohmmeter"}: value,unit=c.get("resistance"),"Ω"
        elif inst in {"potencia","wattmeter"}: value,unit=c.get("power"),"W"
        else: raise ValueError("Ese instrumento necesita un modelo temporal o una magnitud no disponible.")
        return self.add_measurement(instrument,component_name,value,unit,self.workspace.simulation.get("last_run_id"))
    def add_measurement(self,instrument,source,value,unit,run_id=None):
        from .model import Measurement
        m=Measurement(new_id("meas"),instrument,source,float(value),unit,run_id=run_id); self.workspace.measurements.append(m); self._event("measurement_changed",measurement=m.__dict__); return m
    # --- Proto-bro ---------------------------------------------------------
    def _hole_info(self,h):
        if h in {"rail:+","rail:-"}: return {"kind":"rail","rail":h[-1]}
        import re
        m=re.fullmatch(r"([A-J])([1-9]|[12][0-9]|30)",h or "")
        if m:
            row,col=m.group(1),int(m.group(2)); bank="top" if row<="E" else "bottom"; return {"kind":"hole","row":row,"col":col,"bank":bank,"canonical":h}
        m=re.fullmatch(r"(top|bottom):(\d+):(\d+)",h or "")
        if m and 0<=int(m.group(2))<=4 and 0<=int(m.group(3))<30:
            bank=m.group(1); idx=int(m.group(2)); col=int(m.group(3))+1; row=("ABCDE" if bank=="top" else "FGHIJ")[idx]; return {"kind":"hole","row":row,"col":col,"bank":bank,"canonical":f"{row}{col}"}
        raise ValueError(f"Agujero inválido: {h}")
    def _proto_net(self,h):
        x=self._hole_info(h)
        if x["kind"]=="rail": return {h}
        out={h}; bank=x["bank"]; col=x["col"]
        for r in ("A","B","C","D","E") if bank=="top" else ("F","G","H","I","J"):
            out.add(f"{r}{col}")
        changed=True
        while changed:
            changed=False
            for j in self.workspace.proto_board.jumpers:
                a=self._hole_info(j["a"])["canonical"] if j.get("a") else j.get("a")
                b=self._hole_info(j["b"])["canonical"] if j.get("b") else j.get("b")
                if a in out and b not in out: out.add(b); changed=True
                if b in out and a not in out: out.add(a); changed=True
        return out
    def proto_add_jumper(self,a,b):
        self._hole_info(a); self._hole_info(b)
        if a==b: raise ValueError("Selecciona dos agujeros distintos")
        if any({j["a"],j["b"]}=={a,b} for j in self.workspace.proto_board.jumpers): raise ValueError("Ese jumper ya existe")
        j={"id":new_id("jumper"),"a":a,"b":b,"color":"red"}; self.workspace.proto_board.jumpers.append(j); self.workspace.proto_board.selected_holes=[]; self.workspace.proto_board.revision+=1; self._event("proto_jumper_added",jumper=j); return j
    def proto_remove_jumper(self,jumper_id):
        old=len(self.workspace.proto_board.jumpers); self.workspace.proto_board.jumpers=[j for j in self.workspace.proto_board.jumpers if j["id"]!=jumper_id]
        if len(self.workspace.proto_board.jumpers)==old: raise KeyError(jumper_id)
        self.workspace.proto_board.revision+=1; self._event("proto_jumper_removed",jumper_id=jumper_id)
    def proto_place(self,type_,holes,name,properties=None):
        import re
        meta=COMPONENT_CATALOG.get(type_)
        if not meta: raise ValueError("Componente desconocido")
        if not isinstance(holes,list):
            holes=[holes]
        # Backward compatibility with 3.2 calls: proto_place(type, a, b, name).
        if len(holes)==1 and isinstance(holes[0],str) and isinstance(name,str) and (":" in name or re.fullmatch(r"[A-J](?:[1-9]|[12][0-9]|30)",name or "")):
            holes=[holes[0],name]; name=str(properties or "R1"); properties=None
        if len(holes)!=len(meta["terminals"]): raise ValueError(f"{meta['label']} necesita {len(meta['terminals'])} puntos: {', '.join(meta['terminals'])}")
        for h in holes:self._hole_info(h)
        if len(set(holes))!=len(holes): raise ValueError("No puedes poner dos terminales en el mismo agujero")
        if any(p.get("name")==name for p in self.workspace.proto_board.placements): raise ValueError(f"Ya existe una pieza Proto-bro llamada {name}")
        p={"id":new_id("proto"),"type":type_,"holes":holes,"name":name,"terminals":meta["terminals"],"properties":copy.deepcopy(meta.get("properties",{}))}; p["properties"].update(properties or {})
        self.workspace.proto_board.placements.append(p); self.workspace.proto_board.selected_holes=[]; self.workspace.proto_board.revision+=1; self._event("proto_component_placed",placement=p); return p
    def proto_remove(self,pid):
        old=len(self.workspace.proto_board.placements); self.workspace.proto_board.placements=[p for p in self.workspace.proto_board.placements if p["id"]!=pid]
        if len(self.workspace.proto_board.placements)==old: raise KeyError(pid)
        self.workspace.proto_board.revision+=1; self._event("proto_component_removed",placement_id=pid)
    def proto_select(self,h):
        self._hole_info(h); self.workspace.proto_board.selected_holes.append(h); self.workspace.proto_board.selected_holes=self.workspace.proto_board.selected_holes[-8:]; self._event("proto_selection_changed",holes=self.workspace.proto_board.selected_holes); return self.workspace.proto_board.selected_holes
    def proto_clear_selection(self):
        self.workspace.proto_board.selected_holes=[]
        self._event("proto_selection_changed",holes=[])
    def proto_networks(self):
        holes=[f"{r}{c}" for r in "ABCDEFGHIJ" for c in range(1,31)]+["rail:+","rail:-"]; seen=set(); nets=[]
        for h in holes:
            if h in seen: continue
            net=self._proto_net(h); seen|=net; nets.append(sorted(net))
        return nets
    def proto_reset(self): self.workspace.proto_board.jumpers=[]; self.workspace.proto_board.placements=[]; self.workspace.proto_board.selected_holes=[]; self.workspace.proto_board.revision+=1; self._event("proto_reset")
    def diagnostics_report(self): return self.diagnostics.run(self.workspace,self.ajolote,self.solver,self.store,self.classifier)
