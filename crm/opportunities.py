"""Opportunity stages, gates, loss reasons and pipeline reporting."""
from collections import OrderedDict
from decimal import Decimal

from .audit import changes
from .errors import BusinessRuleError, ValidationError
from .models import Opportunity
from .money import ZERO, money
from .security import User, require

STAGES = OrderedDict([
    ("Prospecting", 10), ("Discovery", 20), ("Solution", 40), ("Proposal", 60),
    ("Negotiation", 80), ("Closed Won", 100), ("Closed Lost", 0),
])
OPEN_STAGES = list(STAGES)[:5]
LOSS_REASONS = ("Price", "Competitor", "No Decision", "Timing", "Product Fit", "Churn")
TYPES = ("New Business", "Renewal", "Expansion")


def expected_revenue(opp: Opportunity) -> Decimal:
    """Implements: FR-OPP-004"""
    return money(opp.amount * opp.probability / Decimal(100))


class OpportunityService:
    def __init__(self, crm):
        self.crm = crm
        self.store = crm.store

    def create(self, actor: User, account_id: str, name: str, owner: str,
               type: str = "New Business", amount=ZERO, close_date=None,
               source_contract_id: str | None = None) -> Opportunity:
        """Implements: FR-OPP-001, FR-OPP-005"""
        require(actor, "opportunity.write")
        self.store.get(self.store.accounts, account_id, "Account")
        if type not in TYPES:
            raise ValidationError(f"type must be one of {TYPES}", "FR-OPP-005")
        opp = Opportunity(self.store.next_id("O"), account_id, name, owner, type,
                          amount=money(amount), close_date=close_date,
                          source_contract_id=source_contract_id, created_on=self.store.clock.today)
        self.store.opportunities[opp.id] = opp
        self.store.audit.record(actor.name, "Opportunity", opp.id, "created", {},
                                {"stage": opp.stage, "type": type, "amount": opp.amount}, "FR-OPP-001")
        return opp

    def get(self, opp_id: str) -> Opportunity:
        return self.store.get(self.store.opportunities, opp_id, "Opportunity")

    def set_amount(self, actor: User, opp_id: str, amount) -> Opportunity:
        require(actor, "opportunity.write")
        opp = self.get(opp_id)
        before, after = changes(opp, amount=money(amount))
        if after:
            self.store.audit.record(actor.name, "Opportunity", opp.id, "amount", before, after, "FR-OPP-004")
        return opp

    def advance(self, actor: User, opp_id: str, stage: str) -> Opportunity:
        """Implements: FR-OPP-001, FR-OPP-002 — move forward exactly one open stage."""
        require(actor, "opportunity.write")
        opp = self.get(opp_id)
        if opp.is_closed:
            raise BusinessRuleError("opportunity is closed", "FR-OPP-002")
        if stage == "Closed Won":
            raise BusinessRuleError("Closed Won only through quote acceptance", "FR-OPP-002")
        if stage == "Closed Lost":
            raise BusinessRuleError("use close_lost() with a reason", "FR-OPP-003")
        if stage not in OPEN_STAGES:
            raise ValidationError(f"unknown stage {stage}", "FR-OPP-001")
        if OPEN_STAGES.index(stage) != OPEN_STAGES.index(opp.stage) + 1:
            raise BusinessRuleError(f"cannot skip from {opp.stage} to {stage}", "FR-OPP-002")
        if stage == "Solution" and opp.amount <= 0:
            raise BusinessRuleError("an amount estimate is required for Solution", "FR-OPP-002")
        quote = self.store.quotes.get(opp.primary_quote_id) if opp.primary_quote_id else None
        if stage == "Proposal" and quote is None:
            raise BusinessRuleError("a primary quote is required for Proposal", "FR-OPP-002")
        if stage == "Negotiation" and (quote is None or quote.status != "Approved"):
            raise BusinessRuleError("the primary quote must be Approved for Negotiation", "FR-OPP-002")
        return self._set_stage(actor, opp, stage, "FR-OPP-002")

    def close_lost(self, actor: User, opp_id: str, reason: str) -> Opportunity:
        """Implements: FR-OPP-003"""
        require(actor, "opportunity.write")
        opp = self.get(opp_id)
        if opp.is_closed:
            raise BusinessRuleError("opportunity is closed", "FR-OPP-002")
        if reason not in LOSS_REASONS:
            raise BusinessRuleError(f"loss reason must be one of {LOSS_REASONS}", "FR-OPP-003")
        opp.loss_reason = reason
        return self._set_stage(actor, opp, "Closed Lost", "FR-OPP-003", loss_reason=reason)

    def mark_won(self, actor: User, opp: Opportunity, amount) -> Opportunity:
        """Called by quote acceptance only. Implements: FR-QUOTE-005"""
        opp.amount = money(amount)
        return self._set_stage(actor, opp, "Closed Won", "FR-QUOTE-005", amount=opp.amount)

    def _set_stage(self, actor, opp, stage, fr, **extra) -> Opportunity:
        before = {"stage": opp.stage, "probability": opp.probability}
        opp.stage, opp.probability = stage, STAGES[stage]
        self.store.audit.record(actor.name, "Opportunity", opp.id, "stage", before,
                                {"stage": stage, "probability": opp.probability, **extra}, fr)
        return opp

    def pipeline_summary(self) -> dict:
        """Implements: FR-OPP-004"""
        by_stage = {s: {"count": 0, "amount": ZERO, "expected": ZERO} for s in OPEN_STAGES}
        won = lost = 0
        for o in self.store.opportunities.values():
            if o.stage == "Closed Won":
                won += 1
            elif o.stage == "Closed Lost":
                lost += 1
            else:
                row = by_stage[o.stage]
                row["count"] += 1
                row["amount"] += o.amount
                row["expected"] += expected_revenue(o)
        win_rate = round(won / (won + lost) * 100, 1) if won + lost else None
        return {"by_stage": by_stage, "won": won, "lost": lost, "win_rate_pct": win_rate,
                "open_amount": sum((r["amount"] for r in by_stage.values()), ZERO),
                "expected_total": sum((r["expected"] for r in by_stage.values()), ZERO)}
