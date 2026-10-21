from src.simulator.components import (
    Component,
    Resistor,
    Battery,
    DCMotor,
)


def mostrar_componente(component):
    """Muestra la información de un componente."""

    print("\n" + "-" * 55)
    print(f"Componente: {component.name}")
    print(f"Tipo: {component.__class__.__name__}")

    print("\nTerminales:")

    for terminal in component.terminals:
        node_name = (
            terminal.node.name
            if terminal.node is not None
            else "Sin conexión"
        )

        print(
            f"  {terminal.name} "
            f"-> Nodo: {node_name}"
        )

    print(f"\nVoltaje: {component.get_voltage()} V")
    print(f"Corriente: {component.get_current()} A")

    resistance = component.get_resistance()

    if resistance is not None:
        print(f"Resistencia: {resistance} Ω")
    else:
        print("Resistencia: No definida")


def mostrar_encabezado():
    print("\n" + "=" * 55)
    print("                         ADEL")
    print("              DEMO DE COMPONENTES")
    print("=" * 55)


def main():
    mostrar_encabezado()

    print("\nCreando componentes...")

    resistor = Resistor("R1", 100)
    battery = Battery("BAT1", 12)
    motor = DCMotor("M1", 10)

    mostrar_componente(resistor)
    mostrar_componente(battery)
    mostrar_componente(motor)

    print("\n" + "=" * 55)
    print("PRUEBA DE HERENCIA")
    print("=" * 55)

    print("\nTodos los componentes heredan de Component:")

    print(
        f"R1 -> Component: "
        f"{isinstance(resistor, Component)}"
    )

    print(
        f"BAT1 -> Component: "
        f"{isinstance(battery, Component)}"
    )

    print(
        f"M1 -> Component: "
        f"{isinstance(motor, Component)}"
    )

    print("\n" + "=" * 55)
    print("PRUEBA DE TERMINALES")
    print("=" * 55)

    print("\nR1:")

    for terminal in resistor.terminals:
        print(
            f"  Terminal {terminal.name} "
            f"| Componente: {terminal.component.name} "
            f"| Nodo: {terminal.node}"
        )

    print("\nBAT1:")

    for terminal in battery.terminals:
        print(
            f"  Terminal {terminal.name} "
            f"| Componente: {terminal.component.name} "
            f"| Nodo: {terminal.node}"
        )

    print("\nM1:")

    for terminal in motor.terminals:
        print(
            f"  Terminal {terminal.name} "
            f"| Componente: {terminal.component.name} "
            f"| Nodo: {terminal.node}"
        )

    print("\n" + "=" * 55)
    print("PRUEBA FINALIZADA")
    print("=" * 55)


if __name__ == "__main__":
    main()