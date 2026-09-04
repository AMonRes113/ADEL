from .base import Component


class Battery(Component):
    """Representa una batería ideal como fuente de voltaje."""

    def __init__(self, name: str, voltage: float):
        super().__init__(name, ["+", "-"])

        self.voltage = voltage

    def get_voltage(self) -> float:
        """Devuelve el voltaje de la batería."""
        return self.voltage

    def __repr__(self):
        return (
            f"Battery(name='{self.name}', "
            f"voltage={self.voltage}V)"
        )