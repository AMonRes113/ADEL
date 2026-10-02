from __future__ import annotations
import numpy as np
from .adam import Adam
from ..utils import relu, relu_derivative, softmax, _sin_tildes

class Router:

    TAREAS = ["electronica", "matematica", "lenguaje", "memoria", "creatividad", "general"]

    def __init__(self, dim, cfg):

        self.dim = dim
        self.config = cfg
        self.hidden = cfg["router_hidden"]

        self.W1 = np.random.randn(dim, self.hidden) * 0.05
        self.b1 = np.zeros((1, self.hidden))
        self.W2 = np.random.randn(self.hidden, len(self.TAREAS)) * 0.05
        self.b2 = np.zeros((1, len(self.TAREAS)))

        self.adam1 = Adam(self.W1.shape, self.b1.shape, cfg["beta1"], cfg["beta2"], cfg["eps"])
        self.adam2 = Adam(self.W2.shape, self.b2.shape, cfg["beta1"], cfg["beta2"], cfg["eps"])

    def reglas(self, entrada):

        if isinstance(entrada, dict):
            keys = set(str(k).lower() for k in entrada.keys())
            if keys & {"v", "r", "i", "p", "voltaje", "resistencia", "corriente", "potencia"}:
                return "electronica"

        if isinstance(entrada, str):

            texto = _sin_tildes(entrada.lower())

            if any(p in texto for p in [
                "cuanto", "calcula", "resolver", "suma", "resta",
                "multiplica", "divide", "ecuacion", "derivada", "porcentaje"
            ]):
                return "matematica"

            if any(p in texto for p in ["recuerda", "recordar", "antes", "memoria", "te dije"]):
                return "memoria"

            if any(p in texto for p in ["inventa", "crea", "imagina", "disena", "historia", "idea"]):
                return "creatividad"

        return None

    def predict(self, vector):

        x = np.asarray(vector, dtype=float).reshape(1, -1)
        h = relu(x @ self.W1 + self.b1)
        logits = h @ self.W2 + self.b2
        probs = softmax(logits)[0]
        idx = int(np.argmax(probs))

        return self.TAREAS[idx], float(probs[idx]), probs

    def route(self, entrada, vector):

        regla = self.reglas(entrada)
        tarea, conf, probs = self.predict(vector)

        if regla is not None:
            tarea = regla
            conf = max(conf, 0.90)
            accepted = True
            fallback = False
        else:
            threshold = float(self.config.get("confidence_threshold", 0.60)) if hasattr(self, "config") else 0.60
            accepted = conf >= threshold
            fallback = not accepted
            if fallback:
                tarea = "general"

        return {"task": tarea, "confidence": float(conf), "probabilities": probs, "accepted": accepted, "fallback": fallback}

    def train(self, vector, target_task, lr=0.001):

        if target_task not in self.TAREAS:
            return 0.0

        x = np.asarray(vector).reshape(1, -1)
        y = np.zeros((1, len(self.TAREAS)))
        y[0, self.TAREAS.index(target_task)] = 1.0

        z1 = x @ self.W1 + self.b1
        h = relu(z1)
        logits = h @ self.W2 + self.b2
        probs = softmax(logits)

        loss = -np.sum(y * np.log(probs + 1e-12))

        grad2 = probs - y
        gW2 = h.T @ grad2
        gb2 = grad2

        grad_h = grad2 @ self.W2.T
        grad_z1 = grad_h * relu_derivative(z1)

        gW1 = x.T @ grad_z1
        gb1 = grad_z1

        self.adam2.step(self.W2, self.b2, gW2, gb2, lr)
        self.adam1.step(self.W1, self.b1, gW1, gb1, lr)

        return float(loss)

    def save(self):
        return {"W1": self.W1.tolist(), "b1": self.b1.tolist(), "W2": self.W2.tolist(), "b2": self.b2.tolist()}

    def load(self, data):
        self.W1 = np.array(data["W1"])
        self.b1 = np.array(data["b1"])
        self.W2 = np.array(data["W2"])
        self.b2 = np.array(data["b2"])

