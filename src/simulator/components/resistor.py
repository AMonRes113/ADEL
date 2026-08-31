from .base import Component
from ..circuit.terminal import Terminal
from .base import Component


class Resistor(Component):
    """Representa una resistencia eléctrica."""

    def __init__(self, name: str, resistance: float):
        super().__init__(name, 2)

        self.resistance = resistance

        self.terminals = [
            Terminal(self, "A"),
            Terminal(self, "B")
        ]

    def __repr__(self):
        return (
            f"Resistor(name='{self.name}', "
            f"resistance={self.resistance}Ω)"
        )