"""Quotes: versions, lines, approval workflow, expiry, acceptance and the quote document."""
from datetime import date, timedelta
from decimal import Decimal

from . import cpq
from .audit import changes
from .errors import BusinessRuleError
from .models import Quote, QuoteLine
from .security import User, require

VALID_DAYS = 30
EDITABLE = ("Draft", "In Approval", "Approved", "Rejected")


class QuoteService:
    def __init__(self, crm):
        self.crm = crm
        self.store = crm.store

    def get(self, quote_id: str) -> Quote:
        return self.store.get(self.store.quotes, quote_id, "Quote")

    # --- create / edit ---------------------------------------------------------
    def create(self, actor: User, opp_id: str, term_months: int = 12, auto_renew: bool = False) -> Quote:
        """Implements: FR-QUOTE-001, FR-QUOTE-004 (expiry date)"""
        require(actor, "quote.write")
        opp = self.crm.opportunities.get(opp_id)
        if opp.is_closed:
            raise BusinessRuleError("cannot quote a closed opportunity", "FR-QUOTE-001")
        if term_months not in cpq.TERMS:
            raise BusinessRuleError(f"term must be one of {cpq.TERMS}", "FR-CPQ-005")
        existing = [q for q in self.store.quotes.values() if q.opportunity_id == opp_id]
        for q in existing:
            q.is_primary = False
        today = self.store.clock.today
        quote = Quote(self.store.next_id("Q"), opp_id, max((q.version for q in existing), default=0) + 1,
                      term_months=term_months, auto_renew=auto_renew, created_on=today,
                      expires_on=today + timedelta(days=VALID_DAYS))
        self.store.quotes[quote.id] = quote
        opp.primary_quote_id = quote.id
        self.store.audit.record(actor.name, "Quote", quote.id, "created", {},
                                {"version": quote.version, "status": "Draft", "primary": True,
                                 "opportunity": opp_id}, "FR-QUOTE-001")
        return quote

    def add_line(self, actor: User, quote_id: str, sku: str, quantity: int, discount_pct=0) -> list[QuoteLine]:
        """Implements: FR-CPQ-001, FR-CPQ-003 (max), FR-CPQ-004 (bundles)"""
        require(actor, "quote.write")
        quote = self._editable(quote_id)
        if quantity <= 0:
            raise BusinessRuleError("quantity must be positive", "FR-CPQ-001")
        parent = cpq.check_quotable(sku)
        pct = cpq.validate_discount(discount_pct)
        added = []
        for comp in cpq.expand_bundle(sku):
            p = cpq.check_quotable(comp)
            line = QuoteLine(len(quote.lines) + 1, comp, quantity, p.model, p.list_price,
                             rep_discount_pct=pct,
                             bundle_discount_pct=cpq.BUNDLE_DISCOUNT if parent.model == "bundle" else Decimal(0),
                             bundle_parent=sku if parent.model == "bundle" else None)
            quote.lines.append(line)
            added.append(line)
        self._changed(actor, quote, "line_added", {"sku": sku, "quantity": quantity, "discount_pct": pct})
        return added

    def add_fixed_line(self, actor: User, quote_id: str, sku: str, quantity: int, unit_price) -> QuoteLine:
        """Renewal lines carry a fixed (uplifted) price. Implements: FR-REN-003"""
        require(actor, "quote.write")
        quote = self._editable(quote_id)
        p = cpq.product(sku)
        line = QuoteLine(len(quote.lines) + 1, sku, quantity, p.model, Decimal(unit_price), fixed_price=True)
        quote.lines.append(line)
        self._changed(actor, quote, "line_added", {"sku": sku, "quantity": quantity, "unit": unit_price})
        return line

    def set_discount(self, actor: User, quote_id: str, line_no: int, discount_pct) -> Quote:
        """Implements: FR-CPQ-003, FR-QUOTE-003 (edit resets approval)"""
        require(actor, "quote.write")
        quote = self._editable(quote_id)
        pct = cpq.validate_discount(discount_pct)
        line = next(l for l in quote.lines if l.line_no == line_no)
        line.rep_discount_pct = pct
        self._changed(actor, quote, "discount", {"line": line_no, "discount_pct": pct})
        return quote

    def _editable(self, quote_id: str) -> Quote:
        quote = self.get(quote_id)
        if quote.status not in EDITABLE:
            raise BusinessRuleError(f"quote is {quote.status} and cannot change", "FR-QUOTE-003")
        return quote

    def _changed(self, actor: User, quote: Quote, action: str, detail: dict) -> None:
        """Reprice, reset approval, sync opportunity amount. Implements: FR-QUOTE-002, FR-QUOTE-003"""
        cpq.quote_totals(quote)
        before, after = changes(quote, status="Draft", required_approver_role=None, approved_by=None)
        self.store.audit.record(actor.name, "Quote", quote.id, action, before,
                                {**after, **detail, "net_total": quote.net_total}, "FR-QUOTE-002")
        if quote.is_primary:
            self.crm.opportunities.set_amount(actor, quote.opportunity_id, quote.net_total)

    # --- approval --------------------------------------------------------------
    def submit(self, actor: User, quote_id: str) -> Quote:
        """Implements: FR-QUOTE-003, FR-CPQ-003, FR-CPQ-006"""
        require(actor, "quote.write")
        quote = self.get(quote_id)
        if quote.status != "Draft":
            raise BusinessRuleError(f"only Draft quotes can be submitted (is {quote.status})", "FR-QUOTE-003")
        cpq.check_product_rules(quote)
        cpq.quote_totals(quote)
        max_disc = max((l.rep_discount_pct for l in quote.lines), default=Decimal(0))
        role = cpq.required_approver(max_disc)
        status = "Approved" if role is None else "In Approval"
        before, after = changes(quote, status=status, required_approver_role=role,
                                approved_by="auto" if role is None else None)
        self.store.audit.record(actor.name, "Quote", quote.id, "submitted", before,
                                {**after, "max_discount_pct": max_disc}, "FR-CPQ-003")
        return quote

    def approve(self, actor: User, quote_id: str) -> Quote:
        """Implements: FR-QUOTE-003, FR-AUD-002"""
        quote = self.get(quote_id)
        if quote.status != "In Approval":
            raise BusinessRuleError(f"quote is {quote.status}, not In Approval", "FR-QUOTE-003")
        require(actor, f"quote.approve.{quote.required_approver_role}")
        before, after = changes(quote, status="Approved", approved_by=actor.name)
        self.store.audit.record(actor.name, "Quote", quote.id, "approved", before, after, "FR-QUOTE-003")
        return quote

    def reject(self, actor: User, quote_id: str, comment: str) -> Quote:
        """Implements: FR-QUOTE-003"""
        quote = self.get(quote_id)
        if quote.status != "In Approval":
            raise BusinessRuleError(f"quote is {quote.status}, not In Approval", "FR-QUOTE-003")
        require(actor, f"quote.approve.{quote.required_approver_role}")
        before, after = changes(quote, status="Rejected", rejection_comment=comment)
        self.store.audit.record(actor.name, "Quote", quote.id, "rejected", before, after, "FR-QUOTE-003")
        return quote

    # --- acceptance ------------------------------------------------------------
    def accept(self, actor: User, quote_id: str, start: date | None = None):
        """Implements: FR-QUOTE-004, FR-QUOTE-005 — returns the new contract."""
        require(actor, "quote.accept")
        quote = self.get(quote_id)
        today = self.store.clock.today
        if quote.status == "Approved" and today > quote.expires_on:
            before, after = changes(quote, status="Expired")
            self.store.audit.record(actor.name, "Quote", quote.id, "expired", before, after, "FR-QUOTE-004")
            raise BusinessRuleError(f"quote expired on {quote.expires_on}", "FR-QUOTE-004")
        if quote.status != "Approved":
            raise BusinessRuleError(f"quote is {quote.status}; only Approved quotes can be accepted", "FR-QUOTE-005")
        if not quote.is_primary:
            raise BusinessRuleError("only the primary quote can be accepted", "FR-QUOTE-005")
        opp = self.crm.opportunities.get(quote.opportunity_id)
        before, after = changes(quote, status="Accepted")
        self.store.audit.record(actor.name, "Quote", quote.id, "accepted", before, after, "FR-QUOTE-005")
        self.crm.opportunities.mark_won(actor, opp, quote.net_total)
        if opp.type == "Renewal":
            return self.crm.renewals.complete_renewal(actor, opp, quote)
        return self.crm.contracts.create_from_quote(actor, quote, start or today)

    # --- document --------------------------------------------------------------
    def render(self, quote_id: str) -> str:
        """Implements: FR-QUOTE-006"""
        q = self.get(quote_id)
        opp = self.crm.opportunities.get(q.opportunity_id)
        acct = self.store.accounts[opp.account_id]
        out = [f"QUOTE {q.number}", f"Customer: {acct.name}", f"Term: {q.term_months} months",
               f"Valid until: {q.expires_on.isoformat()}", "",
               f"{'SKU':<14}{'Qty':>6}{'Unit list':>12}{'Disc %':>8}{'Unit net':>12}{'Total':>14}"]
        for l in q.lines:
            disc = l.rep_discount_pct
            out.append(f"{l.sku:<14}{l.quantity:>6}{l.list_price:>12}{disc:>8}{l.unit_net:>12}{l.total:>14}")
        out += ["", f"List total:     {q.list_total:>14}", f"Discount total: {q.discount_total:>14}",
                f"ACV:            {q.acv:>14}", f"One-time:       {q.one_time_total:>14}",
                f"TOTAL (TCV):    {q.net_total:>14}"]
        return "\n".join(out)
