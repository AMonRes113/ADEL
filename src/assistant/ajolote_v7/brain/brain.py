from __future__ import annotations
import numpy as np
from .linear import Linear
from ..utils import relu, relu_derivative

class Brain:

    def __init__(self, cfg):

        self.cfg = cfg
        dims = [cfg["dim_input"]] + cfg["dim_hidden"] + [cfg["dim_output"]]
        self.layers = [
            Linear(dims[i], dims[i + 1], f"L{i}", cfg) for i in range(len(dims) - 1)
        ]

    def forward(self, x):

        if x.ndim == 1:
            x = x[None, :]

        out = x

        for i, layer in enumerate(self.layers):

            z = layer.forward(out)

            if i == len(self.layers) - 1:
                out = z
            else:
                out = relu(z)
                layer.activation = out

        return out

    def train_batch(self, X, Y, lr, clip):

        X = np.asarray(X)
        Y = np.asarray(Y)

        prediction = self.forward(X)
        error = prediction - Y
        loss = float(np.mean(error ** 2))

        grad = 2.0 * error / X.shape[0]

        for i in reversed(range(len(self.layers))):

            layer = self.layers[i]

            if i != len(self.layers) - 1:
                grad = grad * relu_derivative(layer.last_z)

            grad = layer.backward(grad, lr, clip)

        return loss

