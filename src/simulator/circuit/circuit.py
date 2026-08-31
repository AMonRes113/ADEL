class Circuit:
    """Representa un circuito electrónico."""

    def __init__(self, name: str ):
        self.name = name
        self.components = []
        self.nodes = []

    def add_component(self, component):
        if component not in self.components:
            self.components.append(component)

    def add_node (self, node):
        if node not in self.nodes:
            self.nodes.append(node)

    def __repr__(self):
        return(
             f"Circuit(name='{self.name}', "
            f"components={len(self.components)}, "
            f"nodes={len(self.nodes)})"
        )