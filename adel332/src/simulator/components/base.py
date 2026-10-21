from ..circuit.terminal import Terminal


class Component:
    """Clase base para todos los componentes electrónicos de ADEL."""

    def __init__(self, name: str, terminal_names: list[str]):
        self.name = name

        self.terminals = [
            Terminal(self, terminal_name)
            for terminal_name in terminal_names
        ]

        self.voltage = 0.0
        self.current = 0.0

    def get_resistance(self) -> float | None:
        """
        Devuelve la resistencia equivalente del componente.

        Los componentes que no sean puramente resistivos
        pueden devolver None.
        """
        return None

    def get_voltage(self) -> float:
        """Devuelve el voltaje del componente."""
        return self.voltage

    def get_current(self) -> float:
        """Devuelve la corriente del componente."""
        return self.current

    def __repr__(self):
        return f"{self.__class__.__name__}(name='{self.name}')"
#RESTRUCTURADO PARA FUTURA IMPLEMENTACION DE CLAUDIO, NO MMOVER#
