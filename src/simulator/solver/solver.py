from .result import SolveResult, ComponentResult


class CircuitSolver:
    """Motor matemático de ADEL para circuitos resistivos simples."""

    @staticmethod
    def calculate_current(
        voltage: float,
        resistance: float
    ) -> float:
        """
        Calcula corriente mediante la Ley de Ohm.

        I = V / R
        """

        if resistance == 0:
            raise ValueError(
                "No se puede calcular la corriente: "
                "resistencia igual a 0 Ω."
            )

        return voltage / resistance

    @staticmethod
    def calculate_voltage(
        current: float,
        resistance: float
    ) -> float:
        """
        Calcula voltaje mediante la Ley de Ohm.

        V = I × R
        """

        return current * resistance

    @staticmethod
    def calculate_power(
        voltage: float,
        current: float
    ) -> float:
        """
        Calcula potencia eléctrica.

        P = V × I
        """

        return voltage * current

    @staticmethod
    def series_resistance(
        resistances: list[float]
    ) -> float:
        """Calcula la resistencia equivalente en serie."""

        if not resistances:
            raise ValueError(
                "Se necesita al menos una resistencia."
            )

        if any(r < 0 for r in resistances):
            raise ValueError(
                "Las resistencias no pueden ser negativas."
            )

        if any(r == 0 for r in resistances):
            raise ValueError(
                "Una resistencia de 0 Ω representa un "
                "cortocircuito y no puede resolverse como "
                "una resistencia normal."
            )

        return sum(resistances)

    @staticmethod
    def parallel_resistance(
        resistances: list[float]
    ) -> float:
        """Calcula la resistencia equivalente en paralelo."""

        if not resistances:
            raise ValueError(
                "Se necesita al menos una resistencia."
            )

        if any(r < 0 for r in resistances):
            raise ValueError(
                "Las resistencias no pueden ser negativas."
            )

        if any(r == 0 for r in resistances):
            raise ValueError(
                "Una resistencia de 0 Ω en paralelo "
                "representa un cortocircuito."
            )

        inverse_sum = sum(
            1 / resistance
            for resistance in resistances
        )

        return 1 / inverse_sum

    def solve_series(
        self,
        voltage: float,
        resistances: list[float]
    ) -> SolveResult:
        """Resuelve un circuito simple de resistencias en serie."""

        total_resistance = self.series_resistance(
            resistances
        )

        total_current = self.calculate_current(
            voltage,
            total_resistance
        )

        total_power = self.calculate_power(
            voltage,
            total_current
        )

        component_results = []

        for index, resistance in enumerate(resistances):
            component_voltage = self.calculate_voltage(
                total_current,
                resistance
            )

            component_power = self.calculate_power(
                component_voltage,
                total_current
            )

            component_results.append(
                ComponentResult(
                    component_name=f"R{index + 1}",
                    voltage=component_voltage,
                    current=total_current,
                    power=component_power
                )
            )

        return SolveResult(
            total_resistance=total_resistance,
            total_current=total_current,
            total_power=total_power,
            component_results=component_results
        )

    def solve_parallel(
        self,
        voltage: float,
        resistances: list[float]
    ) -> SolveResult:
        """Resuelve un circuito simple de resistencias en paralelo."""

        total_resistance = self.parallel_resistance(
            resistances
        )

        total_current = self.calculate_current(
            voltage,
            total_resistance
        )

        total_power = self.calculate_power(
            voltage,
            total_current
        )

        component_results = []

        for index, resistance in enumerate(resistances):
            component_current = self.calculate_current(
                voltage,
                resistance
            )

            component_power = self.calculate_power(
                voltage,
                component_current
            )

            component_results.append(
                ComponentResult(
                    component_name=f"R{index + 1}",
                    voltage=voltage,
                    current=component_current,
                    power=component_power
                )
            )

        return SolveResult(
            total_resistance=total_resistance,
            total_current=total_current,
            total_power=total_power,
            component_results=component_results
        )