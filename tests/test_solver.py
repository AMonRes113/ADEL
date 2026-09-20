from src.simulator.components import Resistor, Battery, DCMotor
from src.simulator.solver import CircuitSolver
from src.simulator.solver.topology import Serie, Paralelo

def test_resistor_creation():
    resistor = Resistor("R1", 100)

    assert resistor.name == "R1"
    assert resistor.resistance == 100
    assert len(resistor.terminals) == 2


def test_battery_creation():
    battery = Battery("BAT1", 12)

    assert battery.name == "BAT1"
    assert battery.voltage == 12
    assert len(battery.terminals) == 2


def test_motor_creation():
    motor = DCMotor("M1", 10)

    assert motor.name == "M1"
    assert motor.resistance == 10
    assert len(motor.terminals) == 2


def test_ohms_law_current():
    solver = CircuitSolver()

    current = solver.calculate_current(12, 100)

    assert current == 0.12


def test_ohms_law_voltage():
    solver = CircuitSolver()

    voltage = solver.calculate_voltage(0.12, 100)

    assert voltage == 12


def test_power_calculation():
    solver = CircuitSolver()

    power = solver.calculate_power(12, 0.12)

    assert power == 1.44


def test_series_resistance():
    solver = CircuitSolver()

    resistance = solver.series_resistance([100, 200, 300])

    assert resistance == 600


def test_parallel_resistance():
    solver = CircuitSolver()

    resistance = solver.parallel_resistance([100, 100])

    assert resistance == 50


def test_zero_resistance_raises_error():
    solver = CircuitSolver()

    try:
        solver.calculate_current(12, 0)
        assert False
    except ValueError:
        assert True


def test_solve_series():
    solver = CircuitSolver()

    result = solver.solve_series(
        12,
        [100, 200]
    )

    assert result.total_resistance == 300
    assert result.total_current == 0.04
    assert result.total_power == 0.48

    assert result.component_results[0].voltage == 4
    assert result.component_results[1].voltage == 8

    assert result.component_results[0].current == 0.04
    assert result.component_results[1].current == 0.04

    assert result.component_results[0].power == 0.16
    assert result.component_results[1].power == 0.32


def test_solve_parallel():
    solver = CircuitSolver()

    result = solver.solve_parallel(
        12,
        [100, 100]
    )

    assert result.total_resistance == 50
    assert result.total_current == 0.24
    assert result.total_power == 2.88

    assert result.component_results[0].voltage == 12
    assert result.component_results[1].voltage == 12

    assert result.component_results[0].current == 0.12
    assert result.component_results[1].current == 0.12

    assert result.component_results[0].power == 1.44
    assert result.component_results[1].power == 1.44

def test_calculate_topology_resistance():
    solver = CircuitSolver()

    r1 = Resistor("R1", 1000)
    r2 = Resistor("R2", 2000)
    r3 = Resistor("R3", 3000)

    circuito = Serie(
        r1,
        Paralelo(r2, r3)
    )

    resistencia = solver.calculate_topology_resistance(circuito)

    assert abs(resistencia - 2200) < 0.000001