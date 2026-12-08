"""In-memory data store standing in for the CRM database."""
from collections import defaultdict

from .audit import AuditLog
from .clock import Clock
from .errors import NotFound


class Store:
    def __init__(self, clock: Clock | None = None):
        self.clock = clock or Clock()
        self.audit = AuditLog(self.clock)
        self.leads: dict = {}
        self.accounts: dict = {}
        self.contacts: dict = {}
        self.opportunities: dict = {}
        self.quotes: dict = {}
        self.contracts: dict = {}
        self.subscriptions: dict = {}
        self.assets: dict = {}
        self.terminations: dict = {}
        self.tasks: dict = {}
        self.churn: list = []
        self._counters: dict[str, int] = defaultdict(int)

    def next_id(self, prefix: str) -> str:
        self._counters[prefix] += 1
        return f"{prefix}-{self._counters[prefix]:04d}"

    @staticmethod
    def get(table: dict, key: str, kind: str):
        try:
            return table[key]
        except KeyError:
            raise NotFound(f"{kind} {key} not found") from None

    def counts(self) -> dict[str, int]:
        return {name: len(getattr(self, name)) for name in (
            "leads", "accounts", "contacts", "opportunities", "quotes", "contracts",
            "subscriptions", "assets", "terminations", "tasks", "churn")}
