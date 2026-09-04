from .base import Component


class Resistor(Component):
    """Representa una resistencia eléctrica."""

    def __init__(self, name: str, resistance: float):
        super().__init__(name, ["A", "B"])

        if resistance < 0:
            raise ValueError(
                "La resistencia no puede ser negativa."
            )

        self.resistance = resistance

    def get_resistance(self) -> float:
        """Devuelve el valor de la resistencia en ohmios."""
        return self.resistance

    def __repr__(self):
        return (
            f"Resistor(name='{self.name}', "
            f"resistance={self.resistance}Ω)"
        )