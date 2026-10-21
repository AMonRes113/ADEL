from __future__ import annotations
from dataclasses import dataclass, asdict
import math
import numpy as np

@dataclass
class Diagnostic:
    type:str; severity:str; message:str; component:str|None=None; suggestion:str|None=None
    def to_dict(self): return asdict(self)

class NetlistSolver:
    """DC educational MNA solver shared by the visual editor and measurements.

    Models: ideal DC sources, resistors, motors, switches/buttons, inductors
    (DC short), capacitors (DC open), and piecewise-linear diode/LED/Zener.
    Other parts remain visible and fully editable but are explicitly reported
    as not yet solved instead of producing invented measurements.
    """
    RESISTIVE={"resistor","resistencia","dc_motor","motor_dc"}
    SOURCES={"battery","bateria","voltage_source","fuente","ac_source"}
    SWITCHES={"switch","push_button"}
    DIODES={"diode","led","zener"}
    SUPPORTED=RESISTIVE|SOURCES|SWITCHES|DIODES|{"inductor","capacitor","ground","tierra"}
    def _props(self,c): return {str(k).lower():v for k,v in (c.properties or {}).items()}
    def _value(self,c,*keys,default=0.0):
        p=self._props(c)
        for k in keys:
            if k in p:
                try:return float(p[k])
                except:return default
        return float(default)
    def _terms(self,c): return c.terminals or ["A","B"]
    def solve_workspace(self,workspace):
        comps=list(workspace.components); diagnostics=[]
        if not comps:return {"status":"empty","diagnostics":[],"components":{},"nodes":[]}
        unsupported=[c for c in comps if c.type.lower() not in self.SUPPORTED]
        if unsupported:
            return self._payload([Diagnostic("unsupported_component","error",f"{c.name} ({c.type}) tiene representación y propiedades, pero su modelo físico todavía no está implementado.",c.name,"Puedes editarlo o retirarlo; ADEL no inventará una medición.")])
        keys=[(c.id,t) for c in comps for t in self._terms(c)]; parent={k:k for k in keys}
        def find(x):
            while parent[x]!=x: parent[x]=parent[parent[x]]; x=parent[x]
            return x
        def union(a,b):
            if a in parent and b in parent:
                ra,rb=find(a),find(b)
                if ra!=rb: parent[rb]=ra
        by={c.id:c for c in comps}
        for w in workspace.connections: union((w.from_component,w.from_terminal),(w.to_component,w.to_terminal))
        # GND forces its node to reference.
        ground_roots=[]
        for c in comps:
            if c.type.lower() in {"ground","tierra"} and self._terms(c): ground_roots.append(find((c.id,self._terms(c)[0])))
        groups={}
        for k in keys: groups.setdefault(find(k),[]).append(k)
        roots=list(groups)
        ref=ground_roots[0] if ground_roots else roots[0]
        node_names={r:("GND" if r==ref else f"N{i}") for i,r in enumerate(roots)}
        terminal_node={k:node_names[find(k)] for k in keys}; names=list(node_names.values())
        # Terminal connectivity diagnostics. A one-terminal GND is valid.
        for c in comps:
            connected={(x[0],x[1]) for w in workspace.connections for x in ((w.from_component,w.from_terminal),(w.to_component,w.to_terminal))}
            for t in self._terms(c):
                if c.type.lower() in {"ground","tierra"}: continue
                if (c.id,t) not in connected: diagnostics.append(Diagnostic("unconnected_terminal","error",f"El terminal {c.name}.{t} está sin conexión.",c.name,"Conecta ese terminal antes de simular."))
        if diagnostics:return self._payload(diagnostics,nodes=names)
        sources=[c for c in comps if c.type.lower() in self.SOURCES]
        nonref=[n for n in names if n!="GND" and n!=names[0] if True]
        # If there is no explicit GND, the first node is reference. Rename it already.
        nonref=[n for n in names if n!="GND"]
        n=len(nonref); m=len(sources); node_index={v:i for i,v in enumerate(nonref)}; size=n+m
        if size==0:return self._payload([Diagnostic("no_equations","error","No hay elementos resolubles.",None,"Añade una fuente y una carga.")])
        resistor_info=[]; diode_info=[]; linear_shorts=[]
        def solve_matrix(prev=None):
            A=np.zeros((size,size)); z=np.zeros(size)
            def stamp_g(a,b,g):
                if a!="GND": A[node_index[a],node_index[a]]+=g
                if b!="GND": A[node_index[b],node_index[b]]+=g
                if a!="GND" and b!="GND":
                    ia,ib=node_index[a],node_index[b]; A[ia,ib]-=g; A[ib,ia]-=g
            def stamp_i(a,b,current): # current from a -> b
                if a!="GND": z[node_index[a]]-=current
                if b!="GND": z[node_index[b]]+=current
            def stamp_source(a,b,v,k):
                row=n+k
                if a!="GND": A[node_index[a],row]+=1; A[row,node_index[a]]+=1
                if b!="GND": A[node_index[b],row]-=1; A[row,node_index[b]]-=1
                z[row]=v
            local_res=[]; local_d=[]
            for c in comps:
                typ=c.type.lower(); ts=self._terms(c); a=terminal_node[(c.id,ts[0])]; b=terminal_node[(c.id,ts[1])] if len(ts)>1 else "GND"
                if typ in self.RESISTIVE:
                    r=self._value(c,"resistance",default=0)
                    if r<=0: diagnostics.append(Diagnostic("invalid_value","error",f"{c.name} necesita una resistencia mayor que 0 Ω.",c.name,"Usa un valor positivo.")); continue
                    stamp_g(a,b,1/r); local_res.append((c,a,b,r))
                elif typ in self.SWITCHES:
                    p=self._props(c); closed=(p.get("state")=="closed") or bool(p.get("pressed",False)); r=self._value(c,"on_resistance" if closed else "off_resistance",default=.01 if closed else 1e12); stamp_g(a,b,1/max(r,1e-12)); local_res.append((c,a,b,r))
                elif typ=="inductor":
                    # Ideal DC inductor = short. Use a very small resistance to avoid singularity.
                    r=1e-6; stamp_g(a,b,1/r); local_res.append((c,a,b,r))
                elif typ=="capacitor":
                    # Open circuit at DC: no conductance. It is still tracked in the result.
                    local_res.append((c,a,b,float("inf")))
                elif typ in self.DIODES:
                    p=self._props(c); vf=self._value(c,"forward_voltage",default=0.7); r=max(self._value(c,"on_resistance",default=10),1e-6)
                    prev_v=(prev.get(a,0)-prev.get(b,0)) if prev else 0
                    on=prev_v>=vf
                    g=1/r if on else 1e-12; stamp_g(a,b,g)
                    if on:
                        stamp_i(a,b,-g*vf)
                    local_d.append((c,a,b,vf,r,on))
            for k,c in enumerate(sources):
                ts=self._terms(c); a=terminal_node[(c.id,ts[0])]; b=terminal_node[(c.id,ts[1])]
                value=(self._value(c,"amplitude",default=0)/math.sqrt(2)) if c.type.lower()=="ac_source" else self._value(c,"voltage",default=0)
                stamp_source(a,b,value,k)
            return A,z,local_res,local_d
        prev={}; x=None
        for _ in range(8):
            A,z,res_info,diodes=solve_matrix(prev)
            if diagnostics:return self._payload(diagnostics,names)
            try:x=np.linalg.solve(A,z)
            except np.linalg.LinAlgError:
                return self._payload([Diagnostic("singular_matrix","error","El circuito no tiene una solución única. Puede existir un corto, una carga flotante o una topología indeterminada.",None,"Revisa GND, conexiones, interruptores y valores.")],names)
            volts={"GND":0.0}; volts.update({node:float(x[i]) for node,i in node_index.items()});
            if max([abs(volts.get(k,0)-prev.get(k,0)) for k in volts] or [0])<1e-8: break
            prev=volts
        results={}; total_power=0.0
        for c,a,b,r in res_info:
            v=prev.get(a,0)-prev.get(b,0) if prev else 0
            i=0 if math.isinf(r) else v/r; p=v*i; total_power+=p
            results[c.name]={"type":c.type,"voltage":v,"current":i,"power":p,"resistance":r,"nodes":[a,b],"source":"calculated"}
        for c,a,b,vf,r,on in diodes:
            v=prev.get(a,0)-prev.get(b,0) if prev else 0; i=(v-vf)/r if on else 0; p=v*i; total_power+=p
            results[c.name]={"type":c.type,"voltage":v,"current":i,"power":p,"resistance":r,"forward_voltage":vf,"state":"on" if on else "off","nodes":[a,b],"source":"piecewise_linear"}
        for c in comps:
            if c.type.lower()=="capacitor":
                ts=self._terms(c); a,b=terminal_node[(c.id,ts[0])],terminal_node[(c.id,ts[1])]; v=prev.get(a,0)-prev.get(b,0); results[c.name]={"type":c.type,"voltage":v,"current":0.0,"power":0.0,"capacitance":self._value(c,"capacitance"),"state":"open_at_dc","nodes":[a,b],"source":"dc_model"}
        for k,c in enumerate(sources):
            ts=self._terms(c); a,b=terminal_node[(c.id,ts[0])],terminal_node[(c.id,ts[1])]; v=prev.get(a,0)-prev.get(b,0); i=float(x[n+k]); p=v*i; total_power+=p
            results[c.name]={"type":c.type,"voltage":v,"current":i,"power":p,"voltage_source":(self._value(c,"amplitude",default=0)/math.sqrt(2) if c.type.lower()=="ac_source" else self._value(c,"voltage")),"nodes":[a,b],"source":"calculated"}
        return {"status":"ok","diagnostics":[],"nodes":prev,"components":results,"total_power":float(total_power),"reference_node":"GND","source":"CircuitSolver/MNA","model_notes":["CA: fuente senoidal; resultados RMS válidos para redes resistivas","C: circuito abierto en DC","L: corto ideal aproximado","D/LED/Zener: modelo lineal por tramos educativo"]}
    def _payload(self,diagnostics,nodes=None):return {"status":"error","diagnostics":[d.to_dict() if hasattr(d,"to_dict") else d for d in diagnostics],"nodes":nodes or [],"components":{},"source":"CircuitSolver/MNA"}
