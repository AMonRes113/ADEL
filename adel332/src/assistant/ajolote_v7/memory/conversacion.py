from __future__ import annotations

class Conversacion:
    """NUEVO EN V5.1.

    MemoriaTrabajo (arriba) es un log de texto libre pensado para
    resúmenes; no basta para armar una conversación de tipo chat
    porque en V5.0 solo guardaba lo que decía el usuario, nunca lo
    que respondía Ajolote. Esta clase guarda el historial real,
    con rol, listo para mandarlo tal cual a la API de chat de un
    modelo local.
    """

    def __init__(self, max_turns: int = 6):
        self.max_turns = max_turns
        self.turnos: List[Dict[str, str]] = []

    def agregar_usuario(self, texto: str):
        self.turnos.append({"role": "user", "content": texto})
        self._recortar()

    def agregar_asistente(self, texto: str):
        self.turnos.append({"role": "assistant", "content": texto})
        self._recortar()

    def _recortar(self):
        # Se conservan los últimos N turnos (usuario+asistente cuentan
        # cada uno como un turno) para no inflar el prompt sin límite.
        self.turnos = self.turnos[-(self.max_turns * 2):]

    def mensajes(self) -> List[Dict[str, str]]:
        return list(self.turnos)

    def limpiar(self):
        self.turnos = []

