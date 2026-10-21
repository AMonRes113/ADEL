from .base import Component


class DCMotor(Component):
    """Representa un motor de corriente directa."""

    def __init__(self, name: str, resistance: float):
        super().__init__(name, ["+", "-"])

        if resistance < 0:
            raise ValueError(
                "La resistencia no puede ser negativa."
            )

        self.resistance = resistance

    def get_resistance(self) -> float:
        """Devuelve la resistencia interna del motor."""
        return self.resistance

    def __repr__(self):
        return (
            f"DCMotor(name='{self.name}', "
            f"resistance={self.resistance}Ω)"
        )