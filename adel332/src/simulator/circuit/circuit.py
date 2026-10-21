class Circuit:
    """Representa un circuito electrónico."""

    def __init__(self, name: str):
        self.name = name
        self.components = []
        self.nodes = []

    def add_component(self, component):
        """Agrega un componente al circuito."""

        if component not in self.components:
            self.components.append(component)

    def add_node(self, node):
        """Agrega un nodo al circuito."""

        if node not in self.nodes:
            self.nodes.append(node)

    def get_component(self, name: str):
        """Busca un componente por nombre."""

        for component in self.components:
            if component.name == name:
                return component

        return None

    def get_node(self, name: str):
        """Busca un nodo por nombre."""

        for node in self.nodes:
            if node.name == name:
                return node

        return None

    def __repr__(self):
        return (
            f"Circuit(name='{self.name}', "
            f"components={len(self.components)}, "
            f"nodes={len(self.nodes)})"
        )