from __future__ import annotations
import json, math, re
from pathlib import Path
import numpy as np

class NeuralIntentClassifier:
    """Pequeño clasificador neuronal supervisado y auditable.

    Entrada: bolsa de palabras + bigramas.
    Red: input -> 32 neuronas ReLU -> 16 ReLU -> softmax de intenciones.
    No sustituye al LLM: decide qué subsistema debe atender una consulta.
    """
    def __init__(self, path: str | Path | None = None, hidden=(32,16), seed=42, threshold=.65):
        self.path=Path(path) if path else None; self.hidden=hidden; self.threshold=threshold
        self.rng=np.random.default_rng(seed); self.vocab={}; self.classes=[]; self.W1=None; self.b1=None; self.W2=None; self.b2=None; self.W3=None; self.b3=None; self.metrics={}; self.samples=[]
        if self.path and self.path.exists(): self.load()

    @staticmethod
    def tokenize(text):
        normalized=" ".join(re.findall(r"[a-záéíóúüñ0-9]+", text.lower()))
        words=normalized.split()
        feats=words+[f"{a}::{b}" for a,b in zip(words,words[1:])]
        compact=normalized.replace(" ","_")
        feats += [compact[i:i+3] for i in range(max(0,len(compact)-2))]
        return feats

    def _build_vocab(self):
        counts={}
        for text,_ in self.samples:
            for tok in self.tokenize(text): counts[tok]=counts.get(tok,0)+1
        self.vocab={tok:i for i,tok in enumerate(sorted(counts))}
        self.classes=sorted({task for _,task in self.samples})
        scale=lambda a: self.rng.normal(0,math.sqrt(2/max(1,a)),a)
        n=len(self.vocab); h1,h2=self.hidden; k=len(self.classes)
        self.W1=self.rng.normal(0,math.sqrt(2/max(1,n)),(n,h1)); self.b1=np.zeros(h1)
        self.W2=self.rng.normal(0,math.sqrt(2/h1),(h1,h2)); self.b2=np.zeros(h2)
        self.W3=self.rng.normal(0,math.sqrt(2/h2),(h2,k)); self.b3=np.zeros(k)

    def _features(self,text):
        x=np.zeros(len(self.vocab))
        for tok in self.tokenize(text):
            if tok in self.vocab: x[self.vocab[tok]]+=1
        norm=np.linalg.norm(x)
        return x/norm if norm else x

    def _forward(self,x):
        z1=x@self.W1+self.b1; h1=np.maximum(z1,0); z2=h1@self.W2+self.b2; h2=np.maximum(z2,0); z3=h2@self.W3+self.b3; z3-=z3.max(); p=np.exp(z3); p/=p.sum(); return z1,h1,z2,h2,p

    def add(self,text,task): self.samples.append((text,task))

    def train(self,epochs=100,lr=.03,validation_ratio=.2):
        if len(self.samples)<len(set(t for _,t in self.samples))*2: raise ValueError("Dataset demasiado pequeño")
        self._build_vocab()
        # Split estratificado: cada intención aparece en train y validación.
        by_class={c:[] for c in self.classes}
        for i,(_,task) in enumerate(self.samples): by_class[task].append(i)
        tr=[]; va=[]
        for ids in by_class.values():
            ids=list(self.rng.permutation(ids)); cut=max(1,int(len(ids)*(1-validation_ratio))); tr.extend(ids[:cut]); va.extend(ids[cut:])
        tr=np.array(tr,dtype=int); va=np.array(va,dtype=int)
        losses=[]
        for _ in range(epochs):
            order=self.rng.permutation(tr)
            for ii in order:
                text,task=self.samples[ii]; x=self._features(text); y=np.zeros(len(self.classes)); y[self.classes.index(task)]=1
                z1,h1,z2,h2,p=self._forward(x); loss=-np.log(p[self.classes.index(task)]+1e-12); losses.append(loss)
                dz3=p-y; dW3=np.outer(h2,dz3); db3=dz3; dh2=dz3@self.W3.T; dz2=dh2*(z2>0); dW2=np.outer(h1,dz2); db2=dz2; dh1=dz2@self.W2.T; dz1=dh1*(z1>0); dW1=np.outer(x,dz1); db1=dz1
                for w,g in ((self.W3,dW3),(self.W2,dW2),(self.W1,dW1)): w-=lr*np.clip(g,-1,1)
                self.b3-=lr*np.clip(db3,-1,1); self.b2-=lr*np.clip(db2,-1,1); self.b1-=lr*np.clip(db1,-1,1)
        correct=0; matrix={}
        for ii in va:
            text,truth=self.samples[ii]; pred=self.predict(text); matrix.setdefault(truth,{}); matrix[truth][pred["task"]]=matrix[truth].get(pred["task"],0)+1; correct+=pred["task"]==truth
        self.metrics={"samples":len(self.samples),"train":len(tr),"validation":len(va),"epochs":epochs,"loss":float(np.mean(losses)),"accuracy":correct/len(va) if len(va) else 1.0,"confusion_matrix":matrix,"threshold":self.threshold}
        if self.path:self.save()
        return self.metrics

    def predict(self,text):
        if self.W1 is None: return {"task":"general","confidence":0.0,"accepted":False,"fallback":True,"probabilities":{}}
        *_,p=self._forward(self._features(text)); i=int(np.argmax(p)); conf=float(p[i]); accepted=conf>=self.threshold; task=self.classes[i] if accepted else "general"
        return {"task":task,"confidence":conf,"accepted":accepted,"fallback":not accepted,"probabilities":{c:float(v) for c,v in zip(self.classes,p)}}

    def save(self):
        if not self.path:return
        self.path.parent.mkdir(parents=True,exist_ok=True)
        data={"vocab":self.vocab,"classes":self.classes,"hidden":self.hidden,"threshold":self.threshold,"samples":self.samples,"metrics":self.metrics,"W1":self.W1.tolist(),"b1":self.b1.tolist(),"W2":self.W2.tolist(),"b2":self.b2.tolist(),"W3":self.W3.tolist(),"b3":self.b3.tolist()}
        self.path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')

    def load(self):
        d=json.loads(self.path.read_text(encoding='utf-8')); self.vocab={k:int(v) for k,v in d['vocab'].items()}; self.classes=d['classes']; self.hidden=tuple(d['hidden']); self.threshold=d.get('threshold',.8); self.samples=[tuple(x) for x in d.get('samples',[])]; self.metrics=d.get('metrics',{}); self.W1=np.array(d['W1']); self.b1=np.array(d['b1']); self.W2=np.array(d['W2']); self.b2=np.array(d['b2']); self.W3=np.array(d['W3']); self.b3=np.array(d['b3'])

# Alias público para mantener la API que ya empezamos a usar.
IntentClassifier=NeuralIntentClassifier
