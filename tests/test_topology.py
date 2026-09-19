
from src.simulator.components import Resistor
from src.simulator.solver.topology import Serie, Paralelo


def test_serie_con_resistencias():
    r1 = Resistor("R1", 1000)
    r2 = Resistor("R2", 2000)

    circuito = Serie(r1, r2)

    assert circuito.elementos == [r1, r2]
    assert circuito.elementos[0].resistance == 1000
    assert circuito.elementos[1].resistance == 2000


def test_paralelo_con_resistencias():
    r1 = Resistor("R1", 1000)
    r2 = Resistor("R2", 2000)

    circuito = Paralelo(r1, r2)

    assert circuito.elementos == [r1, r2]
    assert circuito.elementos[0].resistance == 1000
    assert circuito.elementos[1].resistance == 2000


def test_circuito_mixto_anidado():
    r1 = Resistor("R1", 1000)
    r2 = Resistor("R2", 2000)
    r3 = Resistor("R3", 3000)
    r4 = Resistor("R4", 4000)
    r5 = Resistor("R5", 5000)

    circuito = Serie(
        r1,
        Paralelo(
            r2,
            Serie(r3, r4)
        ),
        r5
    )

    assert circuito.elementos[0] is r1
    assert isinstance(circuito.elementos[1], Paralelo)
    assert isinstance(circuito.elementos[1].elementos[1], Serie)
    assert circuito.elementos[2] is r5

def test_resistencia_equivalente_serie():
    r1 = Resistor("R1", 1000)
    r2 = Resistor("R2", 2000)

    circuito = Serie(r1, r2)

    assert circuito.resistencia_equivalente() == 3000


def test_resistencia_equivalente_paralelo():
    r1 = Resistor("R1", 1000)
    r2 = Resistor("R2", 2000)

    circuito = Paralelo(r1, r2)

    assert circuito.resistencia_equivalente() == 666.6666666666666


def test_resistencia_equivalente_anidada():
    r1 = Resistor("R1", 1000)
    r2 = Resistor("R2", 2000)
    r3 = Resistor("R3", 3000)
    r4 = Resistor("R4", 4000)
    r5 = Resistor("R5", 5000)

    circuito = Serie(
        r1,
        Paralelo(
            r2,
            Serie(r3, r4)
        ),
        r5
    )

    resistencia = circuito.resistencia_equivalente()

    assert abs(resistencia - 7555.555555555556) < 0.000001