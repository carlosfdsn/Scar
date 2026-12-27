"""Small thread-safe event bus for local services."""
from collections import defaultdict
from threading import RLock


class EventBus:
    def __init__(self, on_error=None):
        self.listeners=defaultdict(list)
        self.lock=RLock()
        self.on_error=on_error

    def subscribe(self,topic,handler):
        with self.lock:
            self.listeners[topic].append(handler)

    def publish(self,topic,value):
        with self.lock:
            handlers=list(self.listeners[topic])
        for handler in handlers:
            try:
                handler(value)
            except Exception as exc:
                if self.on_error:
                    self.on_error(topic,exc)
