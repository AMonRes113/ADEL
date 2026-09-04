from src.simulator.components import Battery, Resistor
from src.simulator.solver import CircuitSolver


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


def mostrar_encabezado():
    print("\n" + "=" * 55)
    print("                         ADEL")
    print("                 SIMULADOR DE CIRCUITOS")
    print("=" * 55)


def mostrar_circuito_serie(bateria, resistencias):
    """Muestra una representación de un circuito en serie."""

    print("\nCIRCUITO")
    print("-" * 55)

    print(
        f"  (+) ──[ {resistencias[0].name} "
        f"{resistencias[0].resistance} Ω ]"
    )

    for resistor in resistencias[1:]:
        print(
            f"       ──[ {resistor.name} "
            f"{resistor.resistance} Ω ]"
        )

    print(
        f"       ──[ {bateria.name} "
        f"{bateria.voltage} V ]── (-)"
    )


def mostrar_circuito_paralelo(bateria, resistencias):
    """Muestra una representación de un circuito en paralelo."""

    print("\nCIRCUITO")
    print("-" * 55)

    print("             ┌──────────────────────────┐")

    for i, resistor in enumerate(resistencias):
        if i == 0:
            print(
                f"  (+) ───────┤ {resistor.name} "
                f"({resistor.resistance} Ω)"
            )
        else:
            print(
                f"             ├── {resistor.name} "
                f"({resistor.resistance} Ω)"
            )

    print("             └──────────────────────────┘")
    print(
        f"                       {bateria.name} "
        f"({bateria.voltage} V)"
    )
    print("  (-) ─────────────────────────────────")


def mostrar_resultados(result):
    """Muestra los resultados generales y por componente."""

    print("\nRESULTADOS")
    print("-" * 55)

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
    print("-" * 55)

    for component in result.component_results:
        print(f"\n{component.component_name}:")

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
        resistance = pedir_numero(
            f"Resistencia R{i + 1} [Ω]: ",
            0
        )

        resistencias.append(
            Resistor(
                f"R{i + 1}",
                resistance
            )
        )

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

    mostrar_resultados(result)

    print("\nVERIFICACIÓN")
    print("-" * 55)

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
        resistance = pedir_numero(
            f"Resistencia R{i + 1} [Ω]: ",
            0.000001
        )

        resistencias.append(
            Resistor(
                f"R{i + 1}",
                resistance
            )
        )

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

    mostrar_resultados(result)

    print("\nVERIFICACIÓN")
    print("-" * 55)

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

        input("\nPresiona ENTER para continuar...")


if __name__ == "__main__":
    main()
