class ComponentResult:
    """Contiene los resultados eléctricos de un componente."""

    def __init__(
        self,
        component_name: str,
        voltage: float,
        current: float,
        power: float,
        resistance: float
    ):
        self.component_name = component_name
        self.voltage = voltage
        self.current = current
        self.power = power
        self.resistance = resistance

    def __repr__(self):
        return (
            f"ComponentResult("
            f"component='{self.component_name}', "
            f"voltage={self.voltage}V, "
            f"current={self.current}A, "
            f"power={self.power}W, "
            f"resistance={self.resistance}Ω)"
        )


class SolveResult:
    """Contiene el resultado completo de la resolución."""

    def __init__(
        self,
        total_resistance: float,
        total_current: float,
        total_power: float,
        component_results: list[ComponentResult]
    ):
        self.total_resistance = total_resistance
        self.total_current = total_current
        self.total_power = total_power
        self.component_results = component_results

    def __repr__(self):
        return (
            f"SolveResult("
            f"R_total={self.total_resistance}Ω, "
            f"I_total={self.total_current}A, "
            f"P_total={self.total_power}W, "
            f"components={len(self.component_results)})"
        )