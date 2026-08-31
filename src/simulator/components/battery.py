from .base import Component
from ..circuit.terminal import Terminal


class Battery(Component):
    """Representa una batería ideal como fuente de voltaje."""

    def __init__(self, name: str, voltage: float):
        super().__init__(name, 2)

        self.voltage = voltage

        self.terminals = [
            Terminal(self, "+"),
            Terminal(self, "-")
        ]

    def __repr__(self):
        return (
            f"Battery(name='{self.name}', "
            f"voltage={self.voltage}V)"
        )