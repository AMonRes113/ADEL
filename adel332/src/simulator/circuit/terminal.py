class Terminal:
    """Representa un punto de conexión de un componente."""

    def __init__(self, component, name: str):
        self.component = component
        self.name = name
        self.node = None

    def __repr__(self):
        return (
            f"Terminal(component='{self.component.name}', "
            f"name='{self.name}')"
        )
    