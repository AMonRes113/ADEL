class Node:
    """Representa una conexión eléctrica entre terminales."""

    def __init__(self, name: str):
        self.name = name
        self.terminals = []

    def connect(self, terminal):
        """Conecta un terminal a este nodo."""

        if terminal not in self.terminals:
            self.terminals.append(terminal)

        terminal.node = self

    def __repr__(self):
        return (
            f"Node(name='{self.name}', "
            f"terminals={len(self.terminals)})"
        )