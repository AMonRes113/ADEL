from __future__ import annotations
import asyncio, time, sys
from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from src.adel.service import ADELService
from src.simulator.solver import NetlistSolver
from src.adel.classifier import NeuralIntentClassifier
from src.adel.component_catalog import catalog_for_api, COMPONENT_CATALOG
from src.assistant.ajolote_v7.core.ajolote_core import AjoloteCore

class AppRuntime:
    def __init__(self):
        cfg=ROOT/"config_ajolote_v7.json"
        try:self.ajolote=AjoloteCore(str(cfg)); self.ajolote_error=None
        except Exception as exc:self.ajolote=None; self.ajolote_error=str(exc)
        if self.ajolote:
            try:self.ajolote.generador.seleccionar_modelo_disponible()
            except Exception:pass
        self.classifier=NeuralIntentClassifier(ROOT/"ajolote_core"/"brain"/"router_classifier.json")
        self.service=ADELService(ROOT/".adel_data",self.ajolote,NetlistSolver(),self.classifier); self.clients=set()
    async def broadcast(self,event):
        dead=[]
        for ws in self.clients:
            try: await ws.send_json({"type":"event","event":event.type,"payload":event.payload,"timestamp":event.timestamp})
            except Exception: dead.append(ws)
        for ws in dead:self.clients.discard(ws)

runtime=AppRuntime()
if runtime.ajolote:
    for n,fn,d in [("get_workspace",runtime.service.get_workspace,"Obtiene el estado completo del laboratorio"),("get_circuit",runtime.service.get_circuit,"Obtiene componentes y conexiones reales"),("simulate",runtime.service.simulate,"Ejecuta el solver físico"),("get_measurements",runtime.service.get_measurements,"Obtiene mediciones"),("create_experiment",runtime.service.create_experiment,"Crea experimento"),("save_project",runtime.service.save,"Guarda ADEL") ,("get_component_history",runtime.service.property_history,"Obtiene historial de propiedades")]:
        try:runtime.ajolote.registrar_herramienta(n,fn,d,"adel")
        except Exception:pass
app=FastAPI(title="ADEL 3.3",version="3.3.0")
app.mount("/static",StaticFiles(directory=ROOT/"src/frontend/static"),name="static")
app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_methods=["*"],allow_headers=["*"])
def state_payload():return runtime.service.workspace.to_dict()
@app.get("/")
def index():return FileResponse(ROOT/"src/frontend/index.html")
@app.get("/api/state")
def state():return state_payload()
@app.get("/api/component-types")
def types():return catalog_for_api()
@app.get("/api/diagnostics")
def diagnostics():return runtime.service.diagnostics_report()
@app.get("/api/classifier")
def classifier():return {"active":bool(runtime.classifier.metrics.get("accuracy",0)>=.8),"metrics":runtime.classifier.metrics}
@app.post("/api/classifier/retrain")
def retrain():
    from src.adel.classifier_dataset import SAMPLES
    clf=NeuralIntentClassifier(ROOT/"ajolote_core"/"brain"/"router_classifier.json")
    for text,task in SAMPLES:clf.add(text,task)
    return clf.train(epochs=300,lr=.03)
@app.get("/api/ollama/status")
def ollama_status():
    if not runtime.ajolote:return {"provider":"ollama","available":False,"model_ready":False,"models":[],"error":runtime.ajolote_error}
    return runtime.ajolote.generador.estado()
@app.post("/api/ollama/select")
def ollama_select(body:dict):
    if not runtime.ajolote:raise HTTPException(503,"Ajolote no está disponible")
    model=str(body.get("model","")).strip(); models=runtime.ajolote.generador.modelos()
    if model not in models:raise HTTPException(400,"Ese modelo no está instalado en Ollama")
    runtime.ajolote.generador.cfg.setdefault("ollama",{})["model"]=model; return runtime.ajolote.generador.estado()
@app.get("/api/tools")
def tools():return runtime.ajolote.herramientas.listar() if runtime.ajolote else {"available":False,"error":runtime.ajolote_error}
@app.get("/api/projects")
def projects():return runtime.service.store.list_projects()
async def after(event=None):
    if event:await runtime.broadcast(event)
@app.post("/api/project/save")
async def save():
    path=runtime.service.save(); return {"saved":True,"path":str(path),"state":state_payload()}
@app.post("/api/project/open")
async def open_project(body:dict):
    try:ws,exps=runtime.service.store.load(body["project_id"])
    except Exception as e:raise HTTPException(404,str(e))
    from src.adel.experiments import Experiment
    runtime.service.workspace=ws; runtime.service.experiments={e.id:e for e in [Experiment.from_dict(x) for x in exps]}; return state_payload()
@app.post("/api/components")
async def add(body:dict):
    try:c=runtime.service.add_component(body.get("name","C"),body.get("type","resistor"),body.get("x",100),body.get("y",100),body.get("properties",{}),body.get("terminals"))
    except ValueError as e:raise HTTPException(400,str(e))
    await after(runtime.service.events.history[-1]); return c.__dict__
@app.delete("/api/components/{cid}")
async def remove(cid):
    try:runtime.service.remove_component(cid)
    except KeyError:raise HTTPException(404,"componente inexistente")
    await after(runtime.service.events.history[-1]); return state_payload()
@app.patch("/api/components/{cid}")
async def prop(cid,body:dict):
    try:c=runtime.service.set_property(cid,body["key"],body.get("value"))
    except (KeyError,ValueError) as e:raise HTTPException(400,str(e))
    await after(runtime.service.events.history[-1]); return c.__dict__
@app.get("/api/components/{cid}/history")
def history(cid):
    try:return runtime.service.property_history(cid)
    except KeyError:raise HTTPException(404,"componente inexistente")
@app.post("/api/components/{cid}/undo-property")
async def undo(cid):
    try:c=runtime.service.undo_property(cid)
    except (KeyError,ValueError) as e:raise HTTPException(400,str(e))
    await after(runtime.service.events.history[-1]); return c.__dict__
@app.patch("/api/components/{cid}/position")
async def position(cid,body:dict):
    try:c=runtime.service.set_position(cid,body["x"],body["y"])
    except (KeyError,ValueError) as e:raise HTTPException(400,str(e))
    await after(runtime.service.events.history[-1]); return c.__dict__
@app.post("/api/connections")
async def connect(body:dict):
    try:c=runtime.service.connect(body["from_component"],body["from_terminal"],body["to_component"],body["to_terminal"])
    except (KeyError,ValueError) as e:raise HTTPException(400,str(e))
    await after(runtime.service.events.history[-1]); return c.__dict__
@app.delete("/api/connections/{wid}")
async def disconnect(wid):
    try:runtime.service.disconnect(wid)
    except KeyError:raise HTTPException(404,"conexión inexistente")
    await after(runtime.service.events.history[-1]); return state_payload()
@app.post("/api/workspace/reset")
async def reset():
    from src.adel.model import WorkspaceState
    runtime.service.workspace=WorkspaceState(); runtime.service.experiments={}; e=runtime.service._event("workspace_reset"); await after(e); return state_payload()
@app.patch("/api/project/name")
async def project_name(body:dict):
    runtime.service.workspace.project_name=str(body.get("name","Sin título")).strip() or "Sin título"; e=runtime.service._event("project_renamed",name=runtime.service.workspace.project_name); await after(e); return state_payload()
@app.post("/api/simulate")
async def simulate():return runtime.service.simulate()
@app.post("/api/chat")
async def chat(body:dict):
    text=str(body.get("message","")).strip()
    if not text:raise HTTPException(400,"message vacío")
    return await asyncio.to_thread(runtime.service.chat,text)
@app.post("/api/experiments")
async def experiment(body:dict):
    e=runtime.service.create_experiment(body.get("title","Experimento"),body.get("hypothesis","")); await after(runtime.service.events.history[-1]); return e.to_dict()
@app.post("/api/experiments/{eid}/run")
async def exp_run(eid,body:dict|None=None):
    try:r=await asyncio.to_thread(runtime.service.run_experiment,eid,(body or {}).get("label","Run"))
    except KeyError:raise HTTPException(404,"experimento inexistente")
    return r.__dict__
@app.get("/api/experiments/{eid}/compare")
def compare(eid):
    try:return runtime.service.compare_experiments(eid)
    except KeyError:raise HTTPException(404,"experimento inexistente")
@app.post("/api/instruments/measure")
async def measure(body:dict):
    try:m=runtime.service.measure_instrument(body["instrument"],body["component"])
    except ValueError as e:raise HTTPException(400,str(e))
    await after(runtime.service.events.history[-1]); return m.__dict__
@app.get("/api/proto")
def proto():return {**runtime.service.workspace.proto_board.__dict__,"networks":runtime.service.proto_networks()}
@app.post("/api/proto/select")
def proto_select(body:dict):
    try:return {"selected":runtime.service.proto_select(str(body["hole"]))}
    except ValueError as e:raise HTTPException(400,str(e))
@app.post("/api/proto/clear-selection")
def proto_clear_selection():
    runtime.service.proto_clear_selection(); return {"selected":[]}
@app.post("/api/proto/jumper")
async def jumper(body:dict):
    try:j=runtime.service.proto_add_jumper(str(body.get("a","")),str(body.get("b","")))
    except ValueError as e:raise HTTPException(400,str(e))
    await after(runtime.service.events.history[-1]);return j
@app.delete("/api/proto/jumper/{jid}")
async def jumper_delete(jid):
    try:runtime.service.proto_remove_jumper(jid)
    except KeyError:raise HTTPException(404,"jumper inexistente")
    await after(runtime.service.events.history[-1]);return runtime.service.workspace.proto_board.__dict__
@app.post("/api/proto/component")
async def proto_component(body:dict):
    try:p=runtime.service.proto_place(str(body.get("type","resistor")),body.get("holes",[body.get("a","") ,body.get("b","")]),str(body.get("name","R1")),body.get("properties"))
    except ValueError as e:raise HTTPException(400,str(e))
    await after(runtime.service.events.history[-1]);return p
@app.delete("/api/proto/component/{pid}")
async def proto_delete(pid):
    try:runtime.service.proto_remove(pid)
    except KeyError:raise HTTPException(404,"componente Proto-bro inexistente")
    await after(runtime.service.events.history[-1]);return runtime.service.workspace.proto_board.__dict__
@app.post("/api/proto/reset")
async def proto_reset():runtime.service.proto_reset(); await after(runtime.service.events.history[-1]);return runtime.service.workspace.proto_board.__dict__
@app.post("/api/measurements")
async def measurement(body:dict):return (await measure(body))
@app.websocket("/ws")
async def websocket(ws:WebSocket):
    await ws.accept();runtime.clients.add(ws);await ws.send_json({"type":"state","payload":state_payload()})
    try:
        while True:
            if (await ws.receive_json()).get("type")=="ping":await ws.send_json({"type":"pong"})
    except WebSocketDisconnect:runtime.clients.discard(ws)
if __name__=="__main__":
    import uvicorn;uvicorn.run("src.backend.api:app",host="127.0.0.1",port=8000,reload=False)
