"""Termination requests, notice period, early termination fee, churn and retention."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from .audit import changes
from .errors import BusinessRuleError
from .models import ChurnRecord, Task, Termination
from .money import ZERO, money
from .security import SYSTEM_USER, User, require

REASONS = ("Budget", "Competitor", "Product Gaps", "M&A", "Other")
ETF_PCT = Decimal(50)
RETENTION_ARR_THRESHOLD = Decimal(50000)


def effective_date(request_on: date, requested: date, notice_days: int, contract_end: date) -> date:
    """Implements: FR-TERM-002"""
    return min(max(requested, request_on + timedelta(days=notice_days)), contract_end)


class TerminationService:
    def __init__(self, crm):
        self.crm = crm
        self.store = crm.store

    def get(self, termination_id: str) -> Termination:
        return self.store.get(self.store.terminations, termination_id, "Termination")

    def quote_fee(self, contract_id: str, effective: date) -> tuple[Decimal, Decimal, Decimal]:
        """Implements: FR-TERM-003 — return (remaining value, fee, credit)."""
        contract = self.crm.contracts.get(contract_id)
        days = (contract.end - effective).days
        if days <= 0:
            return ZERO, ZERO, ZERO
        remaining = money(sum((s.annual_price for s in self.crm.contracts.subscriptions_of(contract_id)), ZERO)
                          * days / Decimal(365))
        fee = money(remaining * ETF_PCT / 100)
        return remaining, fee, remaining - fee

    def request(self, actor: User, contract_id: str, reason: str, requested_date: date) -> Termination:
        """Implements: FR-TERM-001, FR-TERM-002, FR-TERM-003, FR-TERM-006"""
        require(actor, "termination.write")
        contract = self.crm.contracts.get(contract_id)
        if contract.status != "Active":
            raise BusinessRuleError(f"contract is {contract.status}", "FR-TERM-001")
        if reason not in REASONS:
            raise BusinessRuleError(f"reason must be one of {REASONS}", "FR-TERM-001")
        today = self.store.clock.today
        eff = effective_date(today, requested_date, contract.notice_days, contract.end)
        remaining, fee, credit = self.quote_fee(contract_id, eff)
        t = Termination(self.store.next_id("T"), contract_id, reason, today, requested_date, eff,
                        actor.name, remaining_value=remaining, fee=fee, credit=credit)
        self.store.terminations[t.id] = t
        self.store.audit.record(actor.name, "Termination", t.id, "requested", {},
                                {"status": "Pending", "reason": reason, "requested_date": requested_date,
                                 "effective_date": eff, "fee": fee, "credit": credit}, "FR-TERM-001")
        before, after = changes(contract, status="Pending Termination")
        self.store.audit.record(actor.name, "Contract", contract.id, "pending_termination", before, after,
                                "FR-TERM-001")
        arr = self.crm.contracts.account_arr(contract.account_id)
        if arr >= RETENTION_ARR_THRESHOLD:
            account = self.store.accounts[contract.account_id]
            task = Task(self.store.next_id("TK"), account.id, account.csm or account.owner,
                        f"Retention save: {account.name} (ARR {arr})", t.id)
            self.store.tasks[task.id] = task
            self.store.audit.record(actor.name, "Task", task.id, "created", {},
                                    {"subject": task.subject, "owner": task.owner}, "FR-TERM-006")
        return t

    def withdraw(self, actor: User, termination_id: str, note: str = "Saved by CSM") -> Termination:
        """Implements: FR-TERM-006"""
        require(actor, "termination.write")
        t = self.get(termination_id)
        if t.status != "Pending":
            raise BusinessRuleError(f"termination is {t.status}", "FR-TERM-006")
        if self.store.clock.today >= t.effective_date:
            raise BusinessRuleError("termination already effective", "FR-TERM-006")
        before, after = changes(t, status="Withdrawn")
        self.store.audit.record(actor.name, "Termination", t.id, "withdrawn", before, {**after, "note": note},
                                "FR-TERM-006")
        contract = self.crm.contracts.get(t.contract_id)
        before, after = changes(contract, status="Active")
        self.store.audit.record(actor.name, "Contract", contract.id, "reinstated", before, after, "FR-TERM-006")
        for task in self.store.tasks.values():
            if task.related_id == t.id:
                task.status = "Done"
        return t

    def run_daily_job(self, today: date | None = None) -> list[str]:
        """Implements: FR-TERM-004, FR-TERM-005"""
        today = today or self.store.clock.today
        done = []
        for t in list(self.store.terminations.values()):
            if t.status == "Pending" and today >= t.effective_date:
                self._complete(t)
                done.append(t.id)
        return done

    def _complete(self, t: Termination) -> None:
        actor = SYSTEM_USER
        contract = self.crm.contracts.get(t.contract_id)
        arr = self.crm.contracts.contract_arr(contract.id)
        for sub in self.crm.contracts.subscriptions_of(contract.id):
            before, after = changes(sub, status="Cancelled", end=min(sub.end, t.effective_date))
            self.store.audit.record(actor.name, "Subscription", sub.id, "cancelled", before, after, "FR-TERM-004")
        before, after = changes(contract, status="Terminated")
        self.store.audit.record(actor.name, "Contract", contract.id, "terminated", before, after, "FR-TERM-004")
        opp = self.store.opportunities.get(contract.renewal_opportunity_id or "")
        if opp and not opp.is_closed:
            self.crm.opportunities.close_lost(actor, opp.id, "Churn")
        before, after = changes(t, status="Completed")
        self.store.audit.record(actor.name, "Termination", t.id, "completed", before, after, "FR-TERM-004")
        rec = ChurnRecord(contract.account_id, contract.id, arr, t.reason, t.effective_date)
        self.store.churn.append(rec)
        self.store.audit.record(actor.name, "Churn", contract.id, "churned", {},
                                {"arr": arr, "reason": t.reason}, "FR-TERM-005")

    def churn_summary(self) -> dict:
        """Implements: FR-TERM-005"""
        by_reason = defaultdict(lambda: ZERO)
        for c in self.store.churn:
            by_reason[c.reason] += c.arr
        return {"total": sum(by_reason.values(), ZERO), "by_reason": dict(by_reason)}
