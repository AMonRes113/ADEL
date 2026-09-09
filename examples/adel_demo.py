from src.simulator.components import Resistor, Battery
from src.simulator.solver import CircuitSolver


# ============================================================
# FUNCIONES GENERALES
# ============================================================

def pedir_numero(mensaje: str, minimo: float = 0) -> float:
    """Solicita un número válido al usuario."""

    while True:
        try:
            valor = float(input(mensaje))

            if valor < minimo:
                print(
                    f"\nEl valor debe ser mayor o igual a {minimo}."
                )
                continue

            return valor

        except ValueError:
            print("\nIntroduce un número válido.")


def pedir_color(
    mensaje: str,
    opciones: list[str],
    mostrar_opciones: bool = True
) -> str:
    """Solicita un color válido mostrando las opciones disponibles."""

    if mostrar_opciones:
        print("Opciones disponibles:")

        for opcion in opciones:
            print(f"  - {opcion}")

    while True:
        color = input(mensaje).strip().lower()

        if color in opciones:
            return color

        print("\nOpción no disponible.")
        print("Opciones disponibles:")

        for opcion in opciones:
            print(f"  - {opcion}")


# ============================================================
# CÓDIGO DE COLORES
# ============================================================

COLORES_DIGITOS = [
    "negro",
    "marron",
    "rojo",
    "naranja",
    "amarillo",
    "verde",
    "azul",
    "violeta",
    "gris",
    "blanco"
]


# La primera banda no puede ser negra
COLORES_PRIMERA_BANDA = [
    "marron",
    "rojo",
    "naranja",
    "amarillo",
    "verde",
    "azul",
    "violeta",
    "gris",
    "blanco"
]


COLORES_MULTIPLICADOR = [
    "negro",
    "marron",
    "rojo",
    "naranja",
    "amarillo",
    "verde",
    "azul",
    "violeta",
    "gris",
    "blanco",
    "dorado",
    "plateado"
]


COLORES_TOLERANCIA = [
    "dorado",
    "plateado",
    "sin color"
]


def crear_resistor_por_colores(numero: int) -> Resistor:
    """Crea una resistencia utilizando código de colores."""

    print(f"\n--- R{numero} ---")
    print("Introduce el código de colores de la resistencia.")

    print("\nPrimera banda")
    primera = pedir_color(
        "> ",
        COLORES_PRIMERA_BANDA
    )

    print("\nSegunda banda")
    segunda = pedir_color(
        "> ",
        COLORES_DIGITOS
    )

    print("\nMultiplicador")
    multiplicador = pedir_color(
        "> ",
        COLORES_MULTIPLICADOR
    )

    print("\nTolerancia")
    tolerancia = pedir_color(
        "> ",
        COLORES_TOLERANCIA
    )

    try:
        resistor = Resistor.from_color_code(
            name=f"R{numero}",
            first_band=primera,
            second_band=segunda,
            multiplier=multiplicador,
            tolerance=tolerancia
        )

    except ValueError as error:
        print(f"\nERROR: {error}")
        raise

    print("\nRESISTENCIA CREADA")
    print("-" * 60)
    print(
        f"  R{numero}: "
        f"{resistor.get_resistance():.4f} Ω"
    )
    print(
        f"  Tolerancia: "
        f"±{resistor.get_tolerance()}%"
    )

    rango = resistor.get_resistance_range()

    if rango is not None:
        print(
            f"  Rango: "
            f"{rango[0]:.4f} Ω "
            f"a "
            f"{rango[1]:.4f} Ω"
        )

    return resistor


def crear_resistor(numero: int) -> Resistor:
    """
    Permite introducir una resistencia por colores
    o directamente en ohmios.
    """

    print(f"\n--- R{numero} ---")
    print("\n¿Cómo quieres introducir esta resistencia?\n")
    print("1. Código de colores")
    print("2. Introducir valor en ohmios")

    while True:
        opcion = input("\n> ").strip()

        if opcion == "1":
            return crear_resistor_por_colores(numero)

        elif opcion == "2":
            resistance = pedir_numero(
                f"Valor de R{numero} [Ω]: ",
                0.000001
            )

            resistor = Resistor(
                name=f"R{numero}",
                resistance=resistance
            )

            print("\nRESISTENCIA CREADA")
            print("-" * 60)
            print(
                f"  R{numero}: "
                f"{resistance:.4f} Ω"
            )
            print(
                "  Tolerancia: "
                "No especificada"
            )

            return resistor

        else:
            print("\nOpción no válida.")
            print("Selecciona 1 o 2.")


# ============================================================
# MOSTRAR CIRCUITOS
# ============================================================

def mostrar_circuito_serie(bateria, resistencias):
    """Muestra visualmente un circuito en serie."""

    print("\nCIRCUITO EN SERIE")
    print("-" * 60)

    circuito = (
        f"  (+) ──"
    )

    for resistor in resistencias:
        circuito += (
            f"[ {resistor.name} "
            f"{resistor.resistance:.2f} Ω ]──"
        )

    circuito += (
        f"[ {bateria.name} "
        f"{bateria.voltage:.2f} V ]──(-)"
    )

    print(circuito)


def mostrar_circuito_paralelo(bateria, resistencias):
    """Muestra visualmente un circuito en paralelo."""

    print("\nCIRCUITO EN PARALELO")
    print("-" * 60)

    print(
        f"  (+) ──┬──[ {resistencias[0].name} "
        f"{resistencias[0].resistance:.2f} Ω ]──┬──"
    )

    for resistor in resistencias[1:]:
        print(
            f"        ├──[ {resistor.name} "
            f"{resistor.resistance:.2f} Ω ]──┤"
        )

    print(
        f"  (-) ──┴──[ {bateria.name} "
        f"{bateria.voltage:.2f} V ]────┴──"
    )


def mostrar_circuito_mixto(bateria, resistencias):
    """
    Muestra visualmente:

    R1 ── (R2 || R3) ── R4
    """

    print("\nCIRCUITO MIXTO")
    print("-" * 60)

    r1, r2, r3, r4 = resistencias

    print(
        f"  (+) ──[ {r1.name} "
        f"{r1.resistance:.2f} Ω ]──┬──"
        f"[ {r2.name} "
        f"{r2.resistance:.2f} Ω ]──┬──"
    )

    print(
        f"                         │"
    )

    print(
        f"                         └──"
        f"[ {r3.name} "
        f"{r3.resistance:.2f} Ω ]──┘"
    )

    print(
        f"                                  ──"
        f"[ {r4.name} "
        f"{r4.resistance:.2f} Ω ]──"
    )

    print(
        f"                                  "
        f"[ {bateria.name} "
        f"{bateria.voltage:.2f} V ]──(-)"
    )


# ============================================================
# MOSTRAR RESULTADOS
# ============================================================

def mostrar_resultados(result, resistencias):
    """Muestra los resultados eléctricos."""

    print("\nRESULTADOS")
    print("-" * 60)

    print(
        f"  Resistencia total : "
        f"{result.total_resistance:.6f} Ω"
    )

    print(
        f"  Corriente total   : "
        f"{result.total_current:.6f} A"
    )

    print(
        f"  Potencia total    : "
        f"{result.total_power:.6f} W"
    )

    print("\nRESULTADOS POR COMPONENTE")
    print("-" * 60)

    for resistor, component_result in zip(
        resistencias,
        result.component_results
    ):
        print(f"\n  {resistor.name}")

        print(
            f"    Resistencia : "
            f"{component_result.resistance:.6f} Ω"
        )

        print(
            f"    Voltaje     : "
            f"{component_result.voltage:.6f} V"
        )

        print(
            f"    Corriente   : "
            f"{component_result.current:.6f} A"
        )

        print(
            f"    Potencia    : "
            f"{component_result.power:.6f} W"
        )

        if resistor.tolerance is not None:
            print(
                f"    Bandas      : "
                f"{resistor.first_band} - "
                f"{resistor.second_band} - "
                f"{resistor.multiplier} - "
                f"{resistor.tolerance}"
            )
        else:
            print(
                "    Bandas      : "
                "No especificadas"
            )

        if resistor.get_tolerance() is not None:
            print(
                f"    Tolerancia  : "
                f"±{resistor.get_tolerance()}%"
            )
        else:
            print(
                "    Tolerancia  : "
                "No especificada"
            )


# ============================================================
# CIRCUITO EN SERIE
# ============================================================

def resolver_serie():
    """Crea y resuelve un circuito en serie."""

    print("\n--- CIRCUITO EN SERIE ---")

    voltage = pedir_numero(
        "\nVoltaje de la batería [V]: ",
        0
    )

    cantidad = int(
        pedir_numero(
            "Cantidad de resistencias: ",
            1
        )
    )

    resistencias = []

    for i in range(cantidad):
        resistor = crear_resistor(i + 1)
        resistencias.append(resistor)

    bateria = Battery(
        "BAT1",
        voltage
    )

    solver = CircuitSolver()

    try:
        result = solver.solve_series(
            bateria.get_voltage(),
            [
                resistor.get_resistance()
                for resistor in resistencias
            ]
        )

    except ValueError as error:
        print(f"\nERROR: {error}")
        return

    mostrar_circuito_serie(
        bateria,
        resistencias
    )

    mostrar_resultados(
        result,
        resistencias
    )


# ============================================================
# CIRCUITO EN PARALELO
# ============================================================

def resolver_paralelo():
    """Crea y resuelve un circuito en paralelo."""

    print("\n--- CIRCUITO EN PARALELO ---")

    voltage = pedir_numero(
        "\nVoltaje de la batería [V]: ",
        0
    )

    cantidad = int(
        pedir_numero(
            "Cantidad de resistencias: ",
            1
        )
    )

    resistencias = []

    for i in range(cantidad):
        resistor = crear_resistor(i + 1)
        resistencias.append(resistor)

    bateria = Battery(
        "BAT1",
        voltage
    )

    solver = CircuitSolver()

    try:
        result = solver.solve_parallel(
            bateria.get_voltage(),
            [
                resistor.get_resistance()
                for resistor in resistencias
            ]
        )

    except ValueError as error:
        print(f"\nERROR: {error}")
        return

    mostrar_circuito_paralelo(
        bateria,
        resistencias
    )

    mostrar_resultados(
        result,
        resistencias
    )


# ============================================================
# CIRCUITO MIXTO
# ============================================================

def resolver_mixto():
    """
    Resuelve un circuito:

    R1 ── (R2 || R3) ── R4
    """

    print("\n--- CIRCUITO MIXTO ---")

    print("\nEstructura:")
    print("R1 ── (R2 || R3) ── R4")

    voltage = pedir_numero(
        "\nVoltaje de la batería [V]: ",
        0
    )

    resistencias = []

    for i in range(4):
        resistor = crear_resistor(i + 1)
        resistencias.append(resistor)

    bateria = Battery(
        "BAT1",
        voltage
    )

    solver = CircuitSolver()

    try:
        result = solver.solve_mixed(
            bateria.get_voltage(),
            [
                resistor.get_resistance()
                for resistor in resistencias
            ]
        )

    except ValueError as error:
        print(f"\nERROR: {error}")
        return

    mostrar_circuito_mixto(
        bateria,
        resistencias
    )

    mostrar_resultados(
        result,
        resistencias
    )

    # --------------------------------------------------------
    # VERIFICACIONES DE KIRCHHOFF
    # --------------------------------------------------------

    print("\nVERIFICACIÓN")
    print("-" * 60)

    r1_result = result.component_results[0]
    r2_result = result.component_results[1]
    r3_result = result.component_results[2]
    r4_result = result.component_results[3]

    # Corrientes en el paralelo
    corriente_paralelo = (
        r2_result.current +
        r3_result.current
    )

    print(
        f"Corriente total       : "
        f"{result.total_current:.6f} A"
    )

    print(
        f"Corriente R2 + R3     : "
        f"{corriente_paralelo:.6f} A"
    )

    if abs(
        corriente_paralelo -
        result.total_current
    ) < 0.000001:

        print(
            "Ley de Kirchhoff de "
            "corrientes verificada."
        )

    else:

        print(
            "Las corrientes no coinciden."
        )

    # Voltajes del recorrido
    voltage_sum = (
        r1_result.voltage +
        r2_result.voltage +
        r4_result.voltage
    )

    print(
        f"\nVoltajes del recorrido: "
        f"{voltage_sum:.6f} V"
    )

    print(
        f"Voltaje de la fuente  : "
        f"{bateria.voltage:.6f} V"
    )

    if abs(
        voltage_sum -
        bateria.voltage
    ) < 0.000001:

        print(
            "Ley de Kirchhoff de "
            "voltajes verificada."
        )

    else:

        print(
            "Los voltajes no coinciden."
        )


# ============================================================
# MENÚ PRINCIPAL
# ============================================================

def main():
    """Ejecuta la demo principal de ADEL."""

    print("=" * 60)
    print("                 ADEL")
    print("       SIMULADOR DE CIRCUITOS")
    print("=" * 60)

    while True:

        print("\nMENÚ PRINCIPAL")
        print("-" * 60)

        print("1. Circuito en serie")
        print("2. Circuito en paralelo")
        print("3. Circuito mixto")
        print("4. Salir")

        opcion = input("\nSelecciona una opción: ").strip()

        if opcion == "1":

            resolver_serie()

        elif opcion == "2":

            resolver_paralelo()

        elif opcion == "3":

            resolver_mixto()

        elif opcion == "4":

            print("\nCerrando ADEL...")
            break

        else:

            print("\nOpción no válida.")


# ============================================================
# EJECUCIÓN
# ============================================================

if __name__ == "__main__":
    main()