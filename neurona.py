import numpy as np

def sigmoid(x):
    return 1 / (1 + np.exp(-x))

def neuron_output(weights, inputs, bias):
    weighted_sum = np.dot(weights, inputs) + bias
    return sigmoid(weighted_sum)

inputs = np.array([0.5, 0.2, 0.1])
weights = np.array([0.4, 0.3, 0.9])
bias = 0.1

output = neuron_output(weights, inputs, bias)
print(f"Output: {output:.4f}")