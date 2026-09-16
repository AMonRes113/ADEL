from __future__ import annotations
import threading

class CacheLRU:
    def __init__(self, max_size=512):
        self.max_size = max(16, int(max_size))
        self.data = {}
        self.lock = threading.Lock()

    def get(self, key):
        with self.lock:
            if key not in self.data:
                return None
            value = self.data.pop(key)
            self.data[key] = value
            return value

    def set(self, key, value):
        with self.lock:
            self.data.pop(key, None)
            self.data[key] = value
            while len(self.data) > self.max_size:
                self.data.pop(next(iter(self.data)))

