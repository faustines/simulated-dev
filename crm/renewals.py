"""Renewal opportunities, uplift, churn risk, renewal acceptance and auto-renew."""
from datetime import date, timedelta
from decimal import Decimal

from .audit import changes
from .errors import BusinessRuleError
from .models import Contract, Opportunity, Quote
from .money import money
from .security import SYSTEM_USER, User

RENEWAL_WINDOW_DAYS = 90
DEFAULT_UPLIFT = Decimal(5)
MAX_UPLIFT = Decimal(7)


def churn_risk(usage_pct: int, open_p1_tickets: int, nps: int) -> tuple[int, str]:
    """Implements: FR-REN-004 — return (score, High/Medium/Low)."""
    score = (40 if usage_pct < 50 else 0) + min(open_p1_tickets * 20, 40) + (20 if nps < 7 else 0)
    level = "High" if score >= 60 else "Medium" if score >= 30 else "Low"
    return score, level


def uplifted(amount, uplift_pct) -> Decimal:
    return money(Decimal(amount) * (Decimal(100) + Decimal(uplift_pct)) / Decimal(100))


class RenewalService:
    def __init__(self, crm):
        self.crm = crm
        self.store = crm.store

    def account_risk(self, account_id: str) -> tuple[int, str]:
        a = self.store.accounts[account_id]
        return churn_risk(a.usage_pct, a.open_p1_tickets, a.nps)

    # --- daily job ---------------------------------------------------------------
    def run_daily_job(self, today: date | None = None) -> dict:
        """Implements: FR-REN-001, FR-REN-002, FR-REN-006"""
        today = today or self.store.clock.today
        result = {"created": [], "auto_renewed": [], "expired": []}
        for contract in list(self.store.contracts.values()):
            if contract.status != "Active":
                continue
            if today > contract.end:
                if contract.auto_renew:
                    result["auto_renewed"].append(self._auto_renew(contract).id)
                else:
                    self._expire(contract)
                    result["expired"].append(contract.id)
            elif (contract.end - today).days <= RENEWAL_WINDOW_DAYS and not contract.renewal_opportunity_id:
                result["created"].append(self.create_renewal_opportunity(contract).id)
        return result

    def create_renewal_opportunity(self, contract: Contract, actor: User = SYSTEM_USER) -> Opportunity:
        """Implements: FR-REN-001, FR-REN-002"""
        if contract.renewal_opportunity_id:
            raise BusinessRuleError("contract already has a renewal opportunity", "FR-REN-002")
        account = self.store.accounts[contract.account_id]
        source_opp = self.store.opportunities.get(contract.opportunity_id) if contract.opportunity_id else None
        owner = account.csm or (source_opp.owner if source_opp else account.owner)
        arr = self.crm.contracts.contract_arr(contract.id)
        opp = self.crm.opportunities.create(
            actor, account.id, f"{account.name} - Renewal {contract.end.year + 1}", owner=owner,
            type="Renewal", amount=uplifted(arr, DEFAULT_UPLIFT), close_date=contract.end,
            source_contract_id=contract.id)
        contract.renewal_opportunity_id = opp.id
        self.store.audit.record(actor.name, "Contract", contract.id, "renewal_opportunity", {},
                                {"renewal_opportunity_id": opp.id, "arr": arr}, "FR-REN-001")
        return opp

    # --- renewal quote -------------------------------------------------------------
    def create_renewal_quote(self, actor: User, opp_id: str, uplift_pct=DEFAULT_UPLIFT) -> Quote:
        """Implements: FR-REN-003"""
        uplift_pct = Decimal(str(uplift_pct))
        if not (0 <= uplift_pct <= MAX_UPLIFT):
            raise BusinessRuleError(f"uplift must be between 0% and {MAX_UPLIFT}%", "FR-REN-003")
        opp = self.crm.opportunities.get(opp_id)
        if opp.type != "Renewal" or not opp.source_contract_id:
            raise BusinessRuleError("not a renewal opportunity", "FR-REN-003")
        quote = self.crm.quotes.create(actor, opp_id, term_months=12,
                                       auto_renew=self.store.contracts[opp.source_contract_id].auto_renew)
        quote.uplift_pct = uplift_pct
        for sub in self.crm.contracts.subscriptions_of(opp.source_contract_id):
            unit = uplifted(sub.annual_price / sub.quantity, uplift_pct)
            self.crm.quotes.add_fixed_line(actor, quote.id, sub.sku, sub.quantity, unit)
        return quote

    def complete_renewal(self, actor: User, opp: Opportunity, quote: Quote) -> Contract:
        """Implements: FR-REN-005 — new contract the day after the old one ends."""
        old = self.crm.contracts.get(opp.source_contract_id)
        new = self.crm.contracts.create_from_quote(actor, quote, old.end + timedelta(days=1), previous=old)
        for sub in self.crm.contracts.subscriptions_of(old.id):
            before, after = changes(sub, status="Renewed")
            self.store.audit.record(actor.name, "Subscription", sub.id, "renewed", before, after, "FR-REN-005")
        before, after = changes(old, status="Renewed")
        self.store.audit.record(actor.name, "Contract", old.id, "renewed", before,
                                {**after, "next_contract": new.id}, "FR-REN-005")
        return new

    # --- end of term ---------------------------------------------------------------
    def _auto_renew(self, contract: Contract) -> Contract:
        """Implements: FR-REN-006"""
        actor = SYSTEM_USER
        if not contract.renewal_opportunity_id:
            self.create_renewal_opportunity(contract, actor)
        opp = self.crm.opportunities.get(contract.renewal_opportunity_id)
        quote = self.create_renewal_quote(actor, opp.id, DEFAULT_UPLIFT)
        self.crm.quotes.submit(actor, quote.id)
        self.store.audit.record(actor.name, "Contract", contract.id, "auto_renew", {}, {"quote": quote.id},
                                "FR-REN-006")
        return self.crm.quotes.accept(actor, quote.id)

    def _expire(self, contract: Contract) -> None:
        """Implements: FR-REN-006 — no auto-renew: the contract expires and the renewal is lost."""
        actor = SYSTEM_USER
        for sub in self.crm.contracts.subscriptions_of(contract.id):
            before, after = changes(sub, status="Expired")
            self.store.audit.record(actor.name, "Subscription", sub.id, "expired", before, after, "FR-REN-006")
        before, after = changes(contract, status="Expired")
        self.store.audit.record(actor.name, "Contract", contract.id, "expired", before, after, "FR-REN-006")
        opp = self.store.opportunities.get(contract.renewal_opportunity_id or "")
        if opp and not opp.is_closed:
            self.crm.opportunities.close_lost(actor, opp.id, "Churn")
