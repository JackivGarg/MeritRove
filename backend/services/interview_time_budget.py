"""Server-owned phase budgets; persist elapsed durations, not monotonic timestamps."""
from __future__ import annotations
import time
from dataclasses import dataclass, field

CLOSING_TEXT = "That brings us to the end of our interview. Thank you for your time. Your feedback will highlight the evidence we gathered and what to practise next."


@dataclass
class TimeBudget:
    verbal_seconds: float = 0
    coding_seconds: float = 0
    phase: str = "idle"
    limit_seconds: float = 900
    _at: float = field(default_factory=time.monotonic)
    clock: object = field(default=time.monotonic, repr=False)

    def __post_init__(self):
        self._at = self.clock()

    def switch(self, phase: str):
        self.tick()
        self.phase = phase

    def tick(self):
        now = self.clock()
        elapsed = max(0, now - self._at)
        if self.phase == "verbal": self.verbal_seconds += elapsed
        elif self.phase == "coding": self.coding_seconds += elapsed
        self._at = now

    def remaining(self, phase: str | None = None) -> float:
        self.tick()
        return max(0, self.limit_seconds - (self.coding_seconds if (phase or self.phase) == "coding" else self.verbal_seconds))

    def snapshot(self):
        self.tick()
        return {"version": 2, "verbal_seconds": round(self.verbal_seconds, 3),
            "coding_seconds": round(self.coding_seconds, 3), "phase": self.phase, "limit_seconds": self.limit_seconds}

    @classmethod
    def restore(cls, value: dict | None):
        value = value or {}
        return cls(verbal_seconds=max(0, float(value.get("verbal_seconds") or 0)),
            coding_seconds=max(0, float(value.get("coding_seconds") or 0)))
