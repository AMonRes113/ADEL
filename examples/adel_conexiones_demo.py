from src.simulator.components import Resistor, Battery
from src.simulator.circuit import Circuit, Node

def mostrar_nodo(node):
    """Muestra la información de un nodo."""

    print(f"\nNodo: {node.name}")
    print(f"Terminales conectados: {len(node.terminals)}")

    for terminal in node.terminals:
        print(
            f"  - {terminal.component.name}"
            f"[{terminal.name}]"
        )


def main():
    print("\n" + "=" * 60)
    print("                         ADEL")
    print("                  DEMO DE CONEXIONES")
    print("=" * 60)

    # ==========================================
    # 1. CREAR CIRCUITO
    # ==========================================

    circuit = Circuit("Circuito de prueba")

    # ==========================================
    # 2. CREAR COMPONENTES
    # ==========================================

    battery = Battery("BAT1", 12)
    resistor = Resistor("R1", 100)

    circuit.add_component(battery)
    circuit.add_component(resistor)

    print("\nComponentes creados:")
    print(f"  - {battery}")
    print(f"  - {resistor}")

    # ==========================================
    # 3. CREAR NODOS
    # ==========================================

    node1 = Node("N1")
    node2 = Node("N2")

    circuit.add_node(node1)
    circuit.add_node(node2)

    print("\nNodos creados:")
    print(f"  - {node1}")
    print(f"  - {node2}")

    # ==========================================
    # 4. REALIZAR CONEXIONES
    # ==========================================

    print("\nRealizando conexiones...")

    # BAT1 (+) -> N1 -> R1 (A)
    node1.connect(battery.terminals[0])
    node1.connect(resistor.terminals[0])

    # R1 (B) -> N2 -> BAT1 (-)
    node2.connect(resistor.terminals[1])
    node2.connect(battery.terminals[1])

    print("  BAT1 (+) -> N1 -> R1 (A)")
    print("  R1 (B)   -> N2 -> BAT1 (-)")

    # ==========================================
    # 5. MOSTRAR NODOS
    # ==========================================

    print("\n" + "=" * 60)
    print("                    ESTADO DE LOS NODOS")
    print("=" * 60)

    mostrar_nodo(node1)
    mostrar_nodo(node2)

    # ==========================================
    # 6. VERIFICAR TERMINALES
    # ==========================================

    print("\n" + "=" * 60)
    print("                 VERIFICACIÓN DE TERMINALES")
    print("=" * 60)

    for component in circuit.components:

        print(f"\n{component.name}:")

        for terminal in component.terminals:

            node_name = (
                terminal.node.name
                if terminal.node is not None
                else "Sin conexión"
            )

            print(
                f"  Terminal {terminal.name}"
                f" -> {node_name}"
            )

    # ==========================================
    # 7. VERIFICAR CIRCUITO
    # ==========================================

    print("\n" + "=" * 60)
    print("                    VERIFICACIÓN FINAL")
    print("=" * 60)

    print(f"\nCircuito: {circuit.name}")
    print(f"Componentes: {len(circuit.components)}")
    print(f"Nodos: {len(circuit.nodes)}")

    print("\nComprobaciones:")

    print(
        f"  BAT1 (+) está en N1: "
        f"{battery.terminals[0].node is node1}"
    )

    print(
        f"  R1 (A) está en N1: "
        f"{resistor.terminals[0].node is node1}"
    )

    print(
        f"  R1 (B) está en N2: "
        f"{resistor.terminals[1].node is node2}"
    )

    print(
        f"  BAT1 (-) está en N2: "
        f"{battery.terminals[1].node is node2}"
    )

    # ==========================================
    # 8. REPRESENTACIÓN DEL CIRCUITO
    # ==========================================

    print("\n" + "=" * 60)
    print("                 REPRESENTACIÓN")
    print("=" * 60)

    print("""
    BAT1 (+)
       |
       v
      N1
       |
       v
     R1 (A)
     R1 (B)
       |
       v
      N2
       |
       v
    BAT1 (-)
    """)

    print("=" * 60)
    print("                 DEMO FINALIZADA")
    print("=" * 60)


if __name__ == "__main__":
    main()