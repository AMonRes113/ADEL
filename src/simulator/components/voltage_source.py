from .base import Component

class VoltageSource(Component):
    """Fuente ideal DC: V(+) - V(-) = voltage."""
    def __init__(self, name: str, voltage: float):
        super().__init__(name, ["+", "-"])
        self.source_voltage=float(voltage)
        self.voltage=float(voltage)
    def get_voltage(self): return self.source_voltage
    def __repr__(self): return f"VoltageSource(name='{self.name}', voltage={self.source_voltage}V)"
