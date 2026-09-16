import re

from src.simulator.solver import CircuitSolver


class ADELBridge:
    """Puente entre Ajolote y el solver de ADEL."""

    def __init__(self):
        self.solver = CircuitSolver()

    def resolver_serie(
        self,
        voltage: float,
        resistances: list[float]
    ):
        """Resuelve un circuito de resistencias en serie."""
        return self.solver.solve_series(
            voltage,
            resistances
        )

    def resolver_paralelo(
        self,
        voltage: float,
        resistances: list[float]
    ):
        """Resuelve un circuito de resistencias en paralelo."""
        return self.solver.solve_parallel(
            voltage,
            resistances
        )

    def resolver_mixto(
        self,
        voltage: float,
        resistances: list[float]
    ):
        """Resuelve un circuito mixto."""
        return self.solver.solve_mixed(
            voltage,
            resistances
        )

    def extraer_serie(self, texto: str):
        """Extrae voltaje y resistencias de una frase sobre un circuito en serie."""

        if not isinstance(texto, str):
            return None

        texto_normalizado = texto.lower()

        if "serie" not in texto_normalizado:
            return None

        numeros = re.findall(
            r"\d+(?:\.\d+)?",
            texto_normalizado
        )

        if len(numeros) < 3:
            return None

        valores = [float(numero) for numero in numeros]

        voltage = valores[0]
        resistances = valores[1:]

        return {
            "voltage": voltage,
            "resistances": resistances
        }
