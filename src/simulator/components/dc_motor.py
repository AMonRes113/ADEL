from .base import Component
from ..circuit.terminal import Terminal

class DCMotor (Component):
    """Representa un motor de corriente directa."""
    def __init__(self, name: str, resistance: float):
        super().__init__(name, 2)
        self.resistance = resistance
        self.terminals =[
            Terminal(self, "+"),
            Terminal(self, "-")
        ]
    def __repr__(self):
        return (
            f"DCMotor(name='{self.name}', "
            f"resistance={self.resistance}Ω)"
        )