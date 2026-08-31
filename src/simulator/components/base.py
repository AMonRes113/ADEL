class Component:
    """Clase base para todos los componentes electrónicos de ADEL."""

    def __init__(self, name: str, terminal_count: int):
        self.name = name
        self.terminal_count = terminal_count

    def __repr__(self):
        return f"{self.__class__.__name__}(name='{self.name}')"