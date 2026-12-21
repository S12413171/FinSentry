"""Small expiring in-memory clarification state; stores structured entities only."""

import threading
import time
import uuid
from dataclasses import dataclass, field
from decimal import Decimal


@dataclass
class ConversationState:
    intent: str
    amount_inr: Decimal | None = None
    rate_percent: Decimal | None = None
    tenure_months: int | None = None
    compounding_frequency: int = 4
    updated_at: float = field(default_factory=time.monotonic)


class SessionStore:
    def __init__(self, ttl_seconds: int = 900, clock=time.monotonic) -> None:
        self.ttl_seconds = ttl_seconds
        self.clock = clock
        self._states: dict[str, ConversationState] = {}
        self._lock = threading.RLock()

    def get(self, session_id: str | None) -> tuple[str, ConversationState | None]:
        now = self.clock()
        with self._lock:
            self._expire(now)
            if session_id is None:
                return str(uuid.uuid4()), None
            state = self._states.get(session_id)
            if state:
                state.updated_at = now
            return session_id, state

    def put(self, session_id: str, state: ConversationState) -> None:
        with self._lock:
            state.updated_at = self.clock()
            self._states[session_id] = state

    def clear(self, session_id: str) -> None:
        with self._lock:
            self._states.pop(session_id, None)

    def _expire(self, now: float) -> None:
        expired = [key for key, value in self._states.items() if now - value.updated_at > self.ttl_seconds]
        for key in expired:
            del self._states[key]
