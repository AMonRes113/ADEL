from .result import SolveResult, ComponentResult
from .topology import Serie, Paralelo


class CircuitSolver:
    """Motor matemático de ADEL para circuitos resistivos."""

    @staticmethod
    def calculate_current(
        voltage: float,
        resistance: float
    ) -> float:
        """Calcula corriente mediante la Ley de Ohm: I = V / R."""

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
        """Calcula voltaje: V = I × R."""

        return current * resistance

    @staticmethod
    def calculate_power(
        voltage: float,
        current: float
    ) -> float:
        """Calcula potencia eléctrica: P = V × I."""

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

    def calculate_topology_resistance(self, topology) -> float:
        """Calcula la resistencia equivalente de una topología."""

        if not isinstance(topology, (Serie, Paralelo)):
            raise TypeError(
                "La topología debe ser una estructura Serie o Paralelo."
            )

        return topology.resistencia_equivalente()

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
                    power=component_power,
                    resistance=resistance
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
                    power=component_power,
                    resistance=resistance
                )
            )

        return SolveResult(
            total_resistance=total_resistance,
            total_current=total_current,
            total_power=total_power,
            component_results=component_results
        )

    def solve_mixed(
        self,
        voltage: float,
        resistances: list[float]
    ) -> SolveResult:
        """
        Resuelve un circuito mixto con la estructura:

        R1 ── (R2 || R3) ── R4
        """

        if len(resistances) != 4:
            raise ValueError(
                "El circuito mixto actual necesita "
                "exactamente 4 resistencias."
            )

        r1, r2, r3, r4 = resistances

        # Primero resolvemos el paralelo.
        parallel = self.parallel_resistance(
            [r2, r3]
        )

        # Después sumamos las resistencias en serie.
        total_resistance = self.series_resistance(
            [r1, parallel, r4]
        )

        # Corriente total del circuito.
        total_current = self.calculate_current(
            voltage,
            total_resistance
        )

        total_power = self.calculate_power(
            voltage,
            total_current
        )

        # Voltaje en R1 y R4.
        voltage_r1 = self.calculate_voltage(
            total_current,
            r1
        )

        voltage_r4 = self.calculate_voltage(
            total_current,
            r4
        )

        # Voltaje que llega al paralelo.
        parallel_voltage = self.calculate_voltage(
            total_current,
            parallel
        )

        # Corrientes de las ramas.
        current_r2 = self.calculate_current(
            parallel_voltage,
            r2
        )

        current_r3 = self.calculate_current(
            parallel_voltage,
            r3
        )

        # Potencias individuales.
        power_r1 = self.calculate_power(
            voltage_r1,
            total_current
        )

        power_r2 = self.calculate_power(
            parallel_voltage,
            current_r2
        )

        power_r3 = self.calculate_power(
            parallel_voltage,
            current_r3
        )

        power_r4 = self.calculate_power(
            voltage_r4,
            total_current
        )

        component_results = [
            ComponentResult(
                component_name="R1",
                voltage=voltage_r1,
                current=total_current,
                power=power_r1,
                resistance=r1
            ),
            ComponentResult(
                component_name="R2",
                voltage=parallel_voltage,
                current=current_r2,
                power=power_r2,
                resistance=r2
            ),
            ComponentResult(
                component_name="R3",
                voltage=parallel_voltage,
                current=current_r3,
                power=power_r3,
                resistance=r3
            ),
            ComponentResult(
                component_name="R4",
                voltage=voltage_r4,
                current=total_current,
                power=power_r4,
                resistance=r4
            )
        ]

        return SolveResult(
            total_resistance=total_resistance,
            total_current=total_current,
            total_power=total_power,
            component_results=component_results
        )