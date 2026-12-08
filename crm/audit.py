"""Append-only audit trail.

Implements: FR-AUD-001
"""
from dataclasses import dataclass, field
from datetime import date
from typing import Any


@dataclass(frozen=True)
class AuditEntry:
    seq: int
    on: date
    actor: str
    entity: str
    entity_id: str
    action: str
    before: dict = field(default_factory=dict)
    after: dict = field(default_factory=dict)
    fr: str | None = None

    def as_dict(self) -> dict:
        return {
            "seq": self.seq, "on": self.on.isoformat(), "actor": self.actor,
            "entity": self.entity, "entity_id": self.entity_id, "action": self.action,
            "before": _plain(self.before), "after": _plain(self.after), "fr": self.fr,
        }


def _plain(d: dict) -> dict:
    return {k: (str(v) if not isinstance(v, (int, bool, type(None))) else v) for k, v in d.items()}


class AuditLog:
    """Implements: FR-AUD-001 — entries can be added and read, never changed or removed."""

    def __init__(self, clock):
        self._clock = clock
        self._entries: list[AuditEntry] = []

    def record(self, actor: str, entity: str, entity_id: str, action: str,
               before: dict | None = None, after: dict | None = None,
               fr: str | None = None) -> AuditEntry:
        entry = AuditEntry(len(self._entries) + 1, self._clock.today, actor, entity,
                           entity_id, action, dict(before or {}), dict(after or {}), fr)
        self._entries.append(entry)
        return entry

    @property
    def entries(self) -> tuple[AuditEntry, ...]:
        return tuple(self._entries)

    def __len__(self) -> int:
        return len(self._entries)

    def filter(self, entity_id: str | None = None, fr: str | None = None,
               since_seq: int = 0) -> list[AuditEntry]:
        return [e for e in self._entries
                if e.seq > since_seq
                and (entity_id is None or e.entity_id == entity_id)
                and (fr is None or e.fr == fr)]


def changes(obj: Any, **new_values) -> tuple[dict, dict]:
    """Apply ``new_values`` to ``obj`` and return (before, after) of the fields that changed."""
    before, after = {}, {}
    for k, v in new_values.items():
        old = getattr(obj, k)
        if old != v:
            before[k], after[k] = old, v
            setattr(obj, k, v)
    return before, after
