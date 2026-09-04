from src.simulator.components import Battery, Resistor
from src.simulator.solver import CircuitSolver


# ============================================================
# FUNCIONES GENERALES
# ============================================================

def pedir_numero(
    mensaje: str,
    minimo: float | None = None
) -> float:
    """Pide un número al usuario y valida su valor."""

    while True:
        try:
            valor = float(input(mensaje))

            if minimo is not None and valor < minimo:
                print(
                    f"El valor debe ser mayor o igual a {minimo}."
                )
                continue

            return valor

        except ValueError:
            print("Introduce un número válido.")


def pedir_color(
    mensaje: str,
    colores_validos: list[str]
) -> str:
    """Pide un color y valida que esté disponible."""

    while True:
        color = input(mensaje).strip().lower()

        if color in colores_validos:
            return color

        print("\nOpción no disponible.")
        print("Opciones restantes:")
        print(", ".join(colores_validos))


def mostrar_encabezado():
    print("\n" + "=" * 60)
    print("                         ADEL")
    print("                 SIMULADOR DE CIRCUITOS")
    print("=" * 60)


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
    """Solicita las cuatro bandas y crea una resistencia."""

    print(f"\n--- CÓDIGO DE COLORES DE R{numero} ---")

    print("\nColores disponibles para las primeras dos bandas:")
    print(", ".join(COLORES_DIGITOS))

    primera = pedir_color(
        "Primera banda: ",
        COLORES_DIGITOS
    )

    segunda = pedir_color(
        "Segunda banda: ",
        COLORES_DIGITOS
    )

    print("\nColores disponibles para el multiplicador:")
    print(", ".join(COLORES_MULTIPLICADOR))

    multiplicador = pedir_color(
        "Factor multiplicativo: ",
        COLORES_MULTIPLICADOR
    )

    print("\nColores disponibles para la tolerancia:")
    print(", ".join(COLORES_TOLERANCIA))

    tolerancia = pedir_color(
        "Cuarta banda (tolerancia): ",
        COLORES_TOLERANCIA
    )

    try:
        resistor = Resistor.from_color_code(
            f"R{numero}",
            primera,
            segunda,
            multiplicador,
            tolerancia
        )

    except ValueError as error:
        print(f"\nERROR: {error}")
        print("Vuelve a introducir la resistencia.")
        return crear_resistor_por_colores(numero)

    print("\nRESISTENCIA CREADA")
    print("-" * 60)

    print(
        f"  R{numero}: "
        f"{primera} - {segunda} - "
        f"{multiplicador} - {tolerancia}"
    )

    print(
        f"  Valor: {resistor.resistance:.4f} Ω"
    )

    print(
        f"  Tolerancia: ±{resistor.get_tolerance()}%"
    )

    rango = resistor.get_resistance_range()

    if rango is not None:
        print(
            f"  Rango: {rango[0]:.4f} Ω "
            f"hasta {rango[1]:.4f} Ω"
        )

    return resistor


# ============================================================
# MOSTRAR CIRCUITOS
# ============================================================

def mostrar_circuito_serie(bateria, resistencias):
    """Muestra una representación de un circuito en serie."""

    print("\nCIRCUITO")
    print("-" * 60)

    print(
        f"  (+) ──[ {resistencias[0].name} "
        f"{resistencias[0].resistance:.2f} Ω ]"
    )

    for resistor in resistencias[1:]:
        print(
            f"       ──[ {resistor.name} "
            f"{resistor.resistance:.2f} Ω ]"
        )

    print(
        f"       ──[ {bateria.name} "
        f"{bateria.voltage:.2f} V ]── (-)"
    )


def mostrar_circuito_paralelo(bateria, resistencias):
    """Muestra una representación de un circuito en paralelo."""

    print("\nCIRCUITO")
    print("-" * 60)

    print("             ┌──────────────────────────┐")

    for i, resistor in enumerate(resistencias):

        if i == 0:
            print(
                f"  (+) ───────┤ {resistor.name} "
                f"({resistor.resistance:.2f} Ω)"
            )

        else:
            print(
                f"             ├── {resistor.name} "
                f"({resistor.resistance:.2f} Ω)"
            )

    print("             └──────────────────────────┘")

    print(
        f"                       {bateria.name} "
        f"({bateria.voltage:.2f} V)"
    )

    print("  (-) ─────────────────────────────────")


# ============================================================
# RESULTADOS
# ============================================================

def mostrar_resultados(result, resistencias):
    """Muestra los resultados generales y por componente."""

    print("\nRESULTADOS")
    print("-" * 60)

    print(
        f"Resistencia total : "
        f"{result.total_resistance:.4f} Ω"
    )

    print(
        f"Corriente total   : "
        f"{result.total_current:.4f} A"
    )

    print(
        f"Potencia total    : "
        f"{result.total_power:.4f} W"
    )

    print("\nPOR COMPONENTE")
    print("-" * 60)

    for component, resistor in zip(
        result.component_results,
        resistencias
    ):

        print(f"\n{component.component_name}:")

        print(
            f"  Bandas    : "
            f"{resistor.first_band} - "
            f"{resistor.second_band} - "
            f"{resistor.multiplier} - "
            f"{resistor.tolerance}"
        )

        print(
            f"  Resistencia: "
            f"{resistor.resistance:.4f} Ω"
        )

        print(
            f"  Tolerancia : "
            f"±{resistor.get_tolerance()}%"
        )

        print(
            f"  Voltaje   : "
            f"{component.voltage:.4f} V"
        )

        print(
            f"  Corriente : "
            f"{component.current:.4f} A"
        )

        print(
            f"  Potencia  : "
            f"{component.power:.4f} W"
        )


# ============================================================
# CIRCUITO EN SERIE
# ============================================================

def resolver_serie():
    """Solicita los datos y resuelve un circuito en serie."""

    print("\n--- CIRCUITO EN SERIE ---")

    voltage = pedir_numero(
        "Voltaje de la batería [V]: ",
        0
    )

    cantidad = int(
        pedir_numero(
            "Número de resistencias: ",
            1
        )
    )

    resistencias = []

    for i in range(cantidad):
        resistor = crear_resistor_por_colores(i + 1)
        resistencias.append(resistor)

    bateria = Battery("BAT1", voltage)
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

    print("\nVERIFICACIÓN")
    print("-" * 60)

    voltage_sum = sum(
        component.voltage
        for component in result.component_results
    )

    print(
        f"Caídas de voltaje : "
        f"{voltage_sum:.4f} V"
    )

    print(
        f"Voltaje fuente    : "
        f"{bateria.voltage:.4f} V"
    )

    if abs(
        voltage_sum - bateria.voltage
    ) < 0.000001:

        print(
            "Ley de Kirchhoff de voltajes verificada."
        )

    else:

        print(
            "Los voltajes no coinciden."
        )


# ============================================================
# CIRCUITO EN PARALELO
# ============================================================

def resolver_paralelo():
    """Solicita los datos y resuelve un circuito en paralelo."""

    print("\n--- CIRCUITO EN PARALELO ---")

    voltage = pedir_numero(
        "Voltaje de la batería [V]: ",
        0
    )

    cantidad = int(
        pedir_numero(
            "Número de resistencias: ",
            1
        )
    )

    resistencias = []

    for i in range(cantidad):
        resistor = crear_resistor_por_colores(i + 1)
        resistencias.append(resistor)

    bateria = Battery("BAT1", voltage)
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

    print("\nVERIFICACIÓN")
    print("-" * 60)

    current_sum = sum(
        component.current
        for component in result.component_results
    )

    print(
        f"Corrientes de ramas : "
        f"{current_sum:.4f} A"
    )

    print(
        f"Corriente total     : "
        f"{result.total_current:.4f} A"
    )

    if abs(
        current_sum - result.total_current
    ) < 0.000001:

        print(
            "Corrientes de las ramas verificadas."
        )

    else:

        print(
            "Las corrientes no coinciden."
        )


# ============================================================
# MENÚ PRINCIPAL
# ============================================================

def main():
    """Ejecuta el menú principal de ADEL."""

    while True:

        mostrar_encabezado()

        print("\n¿Qué quieres hacer?\n")
        print("1. Circuito en serie")
        print("2. Circuito en paralelo")
        print("3. Salir")

        opcion = input("\n> ")

        if opcion == "1":

            resolver_serie()

        elif opcion == "2":

            resolver_paralelo()

        elif opcion == "3":

            print("\nCerrando ADEL...")
            break

        else:

            print("\nOpción no válida.")

        input(
            "\nPresiona ENTER para continuar..."
        )


if __name__ == "__main__":
    main()
