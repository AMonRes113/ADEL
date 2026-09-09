from .base import Component


class Resistor(Component):
    """Representa una resistencia eléctrica."""

    COLOR_VALUES = {
        "negro": 0,
        "marron": 1,
        "rojo": 2,
        "naranja": 3,
        "amarillo": 4,
        "verde": 5,
        "azul": 6,
        "violeta": 7,
        "gris": 8,
        "blanco": 9,
    }







    

    MULTIPLIERS = {
        "negro": 1,
        "marron": 10,
        "rojo": 100,
        "naranja": 1_000,
        "amarillo": 10_000,
        "verde": 100_000,
        "azul": 1_000_000,
        "violeta": 10_000_000,
        "gris": 100_000_000,
        "blanco": 1_000_000_000,
        "dorado": 0.1,
        "plateado": 0.01,
    }

    TOLERANCES = {
        "dorado": 5,
        "plateado": 10,
        "sin color": 20,
    }

    def __init__(
        self,
        name: str,
        resistance: float,
        first_band: str | None = None,
        second_band: str | None = None,
        multiplier: str | None = None,
        tolerance: str | None = None
    ):
        super().__init__(name, ["A", "B"])

        if resistance < 0:
            raise ValueError(
                "La resistencia no puede ser negativa."
            )

        self.resistance = resistance
        self.first_band = first_band
        self.second_band = second_band
        self.multiplier = multiplier
        self.tolerance = tolerance

    def get_resistance(self) -> float:
        return self.resistance

    @classmethod
    def from_color_code(
        cls,
        name: str,
        first_band: str,
        second_band: str,
        multiplier: str,
        tolerance: str = "sin color"
    ):
        first_band = first_band.strip().lower()
        second_band = second_band.strip().lower()
        multiplier = multiplier.strip().lower()
        tolerance = tolerance.strip().lower()

        if first_band not in cls.COLOR_VALUES:
            raise ValueError(
                f"Color inválido en primera banda: {first_band}"
            )

        if second_band not in cls.COLOR_VALUES:
            raise ValueError(
                f"Color inválido en segunda banda: {second_band}"
            )

        if first_band == "negro":
            raise ValueError(
                "La primera banda no puede ser negra."
            )

        if multiplier not in cls.MULTIPLIERS:
            raise ValueError(
                f"Multiplicador inválido: {multiplier}"
            )

        if tolerance not in cls.TOLERANCES:
            raise ValueError(
                f"Tolerancia inválida: {tolerance}"
            )

        primer_digito = cls.COLOR_VALUES[first_band]
        segundo_digito = cls.COLOR_VALUES[second_band]

        valor_base = primer_digito * 10 + segundo_digito

        resistance = (
            valor_base * cls.MULTIPLIERS[multiplier]
        )

        return cls(
            name=name,
            resistance=resistance,
            first_band=first_band,
            second_band=second_band,
            multiplier=multiplier,
            tolerance=tolerance
        )

    def get_tolerance(self) -> float | None:
        if self.tolerance is None:
            return None

        return self.TOLERANCES[self.tolerance]

    def get_color_code(self) -> dict:
        return {
            "primera_banda": self.first_band,
            "segunda_banda": self.second_band,
            "multiplicador": self.multiplier,
            "tolerancia": self.tolerance
        }

    def get_resistance_range(self):
        tolerance = self.get_tolerance()

        if tolerance is None:
            return None

        variation = self.resistance * tolerance / 100

        return (
            self.resistance - variation,
            self.resistance + variation
        )

    def __repr__(self):
        if self.tolerance is not None:
            return (
                f"Resistor("
                f"name='{self.name}', "
                f"resistance={self.resistance}Ω, "
                f"tolerance=±{self.get_tolerance()}%"
                f")"
            )

        return (
            f"Resistor("
            f"name='{self.name}', "
            f"resistance={self.resistance}Ω"
            f")"
        )