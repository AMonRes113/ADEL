from __future__ import annotations
from dataclasses import dataclass, field
from time import time
from typing import Any, Callable

@dataclass
class Event:
    type: str
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time)

class EventBus:
    def __init__(self):
        self._listeners: dict[str, list[Callable[[Event], None]]] = {}
        self.history: list[Event] = []

    def subscribe(self, event_type: str, callback: Callable[[Event], None]):
        self._listeners.setdefault(event_type, []).append(callback)

    def publish(self, event_type: str, **payload):
        event = Event(event_type, payload)
        self.history.append(event)
        self.history = self.history[-500:]
        for cb in list(self._listeners.get(event_type, [])) + list(self._listeners.get("*", [])):
            cb(event)
        return event
