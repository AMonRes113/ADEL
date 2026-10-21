from __future__ import annotations
import numpy as np

class Adam:

    def __init__(self, shape_w, shape_b, beta1=0.9, beta2=0.999, eps=1e-8):

        self.beta1 = beta1
        self.beta2 = beta2
        self.eps = eps

        self.mW = np.zeros(shape_w)
        self.vW = np.zeros(shape_w)
        self.mb = np.zeros(shape_b)
        self.vb = np.zeros(shape_b)

        self.t = 0

    def step(self, W, b, grad_W, grad_b, lr):

        self.t += 1

        self.mW = self.beta1 * self.mW + (1 - self.beta1) * grad_W
        self.vW = self.beta2 * self.vW + (1 - self.beta2) * (grad_W ** 2)
        self.mb = self.beta1 * self.mb + (1 - self.beta1) * grad_b
        self.vb = self.beta2 * self.vb + (1 - self.beta2) * (grad_b ** 2)

        mW_hat = self.mW / (1 - self.beta1 ** self.t)
        vW_hat = self.vW / (1 - self.beta2 ** self.t)
        mb_hat = self.mb / (1 - self.beta1 ** self.t)
        vb_hat = self.vb / (1 - self.beta2 ** self.t)

        W -= lr * (mW_hat / (np.sqrt(vW_hat) + self.eps))
        b -= lr * (mb_hat / (np.sqrt(vb_hat) + self.eps))

