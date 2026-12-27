"""Browser Web Push delivery for persistent todo reminders."""
from __future__ import annotations

import base64
import json
import threading
from pathlib import Path

from app.config import DATA_DIR


class PushService:
    def __init__(self, store, state, data_dir: Path | None = None, settings=None):
        self.store = store
        self.state = state
        self.settings = settings
        self.data_dir = data_dir or DATA_DIR
        self.key_path = self.data_dir / "web-push-private.pem"
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._private_key = None
        self._key_lock = threading.Lock()

    def _load_key(self):
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec

        self.data_dir.mkdir(parents=True, exist_ok=True)
        if self.key_path.exists():
            return serialization.load_pem_private_key(self.key_path.read_bytes(), password=None)
        key = ec.generate_private_key(ec.SECP256R1())
        self.key_path.write_bytes(key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ))
        return key

    def _get_key(self):
        with self._key_lock:
            if self._private_key is None:
                self._private_key = self._load_key()
            return self._private_key

    @property
    def public_key(self) -> str:
        from cryptography.hazmat.primitives import serialization

        raw = self._get_key().public_key().public_bytes(
            serialization.Encoding.X962,
            serialization.PublicFormat.UncompressedPoint,
        )
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    def subscribe(self, subscription: dict):
        endpoint = str(subscription.get("endpoint", ""))
        if not endpoint.startswith("https://"):
            raise ValueError("Invalid push subscription")
        self.store.save_subscription(endpoint, json.dumps(subscription))

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="scar-reminders", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)

    def _loop(self):
        while not self._stop.wait(10):
            self.deliver_due()

    def notify(self, text, todo_id=None):
        self.state.event("timer", text)
        payload = json.dumps({"title":"Scar · Lembrete","body":text,"todo_id":todo_id})
        for raw in self.store.subscriptions():
            try:
                self._get_key()
                from pywebpush import webpush
                webpush(subscription_info=json.loads(raw),data=payload,
                        vapid_private_key=str(self.key_path),
                        vapid_claims={"sub":"mailto:scar@localhost"},timeout=10)
            except Exception:
                # The local event remains available if the push service is offline.
                continue

    def deliver_due(self):
        if self.settings is not None and self.settings.alerts_paused:
            return
        for reminder in self.store.due_reminders():
            self.notify(reminder["text"],reminder["todo_id"])
            self.store.mark_notified(reminder["id"])
