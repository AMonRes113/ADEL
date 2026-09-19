from __future__ import annotations
import numpy as np
from typing import Any, Dict
from .adam import Adam

class Linear:

    def __init__(self, in_dim: int, out_dim: int, name: str, cfg: Dict[str, Any]):

        self.name = name
        scale = np.sqrt(2.0 / in_dim)

        self.W = np.random.randn(in_dim, out_dim) * scale
        self.b = np.zeros((1, out_dim))

        self.adam = Adam(self.W.shape, self.b.shape, cfg["beta1"], cfg["beta2"], cfg["eps"])

        self.last_x = None
        self.last_z = None

    def forward(self, x):
        self.last_x = x
        self.last_z = x @ self.W + self.b
        return self.last_z

    def backward(self, grad_out, lr, clip):

        grad_W = self.last_x.T @ grad_out
        grad_b = np.sum(grad_out, axis=0, keepdims=True)

        norm = np.linalg.norm(grad_W)
        if norm > clip:
            grad_W *= clip / (norm + 1e-12)

        norm_b = np.linalg.norm(grad_b)
        if norm_b > clip:
            grad_b *= clip / (norm_b + 1e-12)

        old_W = self.W.copy()
        self.adam.step(self.W, self.b, grad_W, grad_b, lr)
        grad_input = grad_out @ old_W.T

        return grad_input

    def save(self):
        return {
            "W": self.W.tolist(), "b": self.b.tolist(),
            "mW": self.adam.mW.tolist(), "vW": self.adam.vW.tolist(),
            "mb": self.adam.mb.tolist(), "vb": self.adam.vb.tolist(),
            "t": self.adam.t
        }

    def load(self, data):
        self.W = np.array(data["W"], dtype=float)
        self.b = np.array(data["b"], dtype=float)
        self.adam.mW = np.array(data["mW"], dtype=float)
        self.adam.vW = np.array(data["vW"], dtype=float)
        self.adam.mb = np.array(data["mb"], dtype=float)
        self.adam.vb = np.array(data["vb"], dtype=float)
        self.adam.t = int(data["t"])

