"""Lead capture, de-duplication, scoring, routing, qualification and conversion."""
import itertools
import re

from .audit import changes
from .errors import BusinessRuleError, ValidationError
from .models import Account, Contact, Lead
from .security import User, require

SOURCES = ("Web", "Event", "Referral", "Partner", "Outbound")
REGIONS = ("NA", "EMEA", "APAC")
DISQUALIFY_REASONS = ("No Budget", "No Authority", "No Need", "Bad Timing", "Competitor", "Spam")
SOURCE_POINTS = {"Referral": 30, "Partner": 25, "Event": 20, "Web": 15, "Outbound": 10}
TRANSITIONS = {
    "New": {"Working", "Disqualified"},
    "Working": {"Qualified", "Disqualified"},
    "Qualified": set(),
    "Disqualified": set(),
    "Converted": set(),
}
SCORING_FIELDS = {"source", "employees", "has_budget", "title"}


def score_lead(source: str, employees: int, has_budget: bool, title: str) -> tuple[int, str]:
    """Implements: FR-LEAD-003 — return (score 0-100, grade A-D)."""
    score = SOURCE_POINTS.get(source, 0)
    score += 30 if employees >= 1000 else 20 if employees >= 200 else 10 if employees >= 50 else 5
    score += 20 if has_budget else 0
    words = set(re.findall(r"[a-z]+", title.lower()))   # whole words: "director" must not match "cto"
    if words & {"chief", "ceo", "cfo", "cto", "vp"}:
        score += 20
    elif words & {"director", "head"}:
        score += 10
    score = min(score, 100)
    grade = "A" if score >= 70 else "B" if score >= 50 else "C" if score >= 30 else "D"
    return score, grade


class LeadService:
    def __init__(self, crm):
        self.crm = crm
        self.store = crm.store
        self.territories: dict[str, list[str]] = {r: [] for r in REGIONS}
        self._rr: dict[str, itertools.cycle] = {}

    # --- routing -------------------------------------------------------------
    def set_territory(self, region: str, reps: list[str]) -> None:
        self.territories[region] = list(reps)
        self._rr[region] = itertools.cycle(reps) if reps else None

    def _route(self, region: str) -> str:
        """Implements: FR-LEAD-004 — round robin within the region, else Unassigned."""
        rr = self._rr.get(region)
        return next(rr) if rr else "Unassigned"

    # --- capture -------------------------------------------------------------
    def create(self, actor: User, *, first_name: str = "", last_name: str, company: str,
               email: str, source: str, region: str, title: str = "", employees: int = 0,
               has_budget: bool = False, phone: str = "") -> Lead:
        """Implements: FR-LEAD-001, FR-LEAD-002, FR-LEAD-003, FR-LEAD-004"""
        require(actor, "lead.write")
        for name, value in (("last_name", last_name), ("company", company), ("email", email)):
            if not str(value).strip():
                raise ValidationError(f"{name} is required", "FR-LEAD-001")
        local, _, domain = email.partition("@")
        if not local or "." not in domain:
            raise ValidationError(f"invalid email {email!r}", "FR-LEAD-001")
        if source not in SOURCES:
            raise ValidationError(f"source must be one of {SOURCES}", "FR-LEAD-001")
        if region not in REGIONS:
            raise ValidationError(f"region must be one of {REGIONS}", "FR-LEAD-001")
        self._check_duplicate(email)

        score, grade = score_lead(source, employees, has_budget, title)
        lead = Lead(self.store.next_id("L"), first_name, last_name, company, email, source, region,
                    title, employees, has_budget, phone, score=score, grade=grade,
                    owner=self._route(region), created_on=self.store.clock.today)
        self.store.leads[lead.id] = lead
        self.store.audit.record(actor.name, "Lead", lead.id, "created", {},
                                {"status": "New", "score": score, "grade": grade, "owner": lead.owner},
                                "FR-LEAD-001")
        return lead

    def _check_duplicate(self, email: str) -> None:
        """Implements: FR-LEAD-002"""
        e = email.lower()
        for lead in self.store.leads.values():
            if lead.email.lower() == e and lead.status not in ("Converted", "Disqualified"):
                raise BusinessRuleError(f"duplicate of open lead {lead.id}", "FR-LEAD-002")
        for c in self.store.contacts.values():
            if c.email.lower() == e:
                raise BusinessRuleError(f"duplicate of contact {c.id}", "FR-LEAD-002")

    def update(self, actor: User, lead_id: str, **fields) -> Lead:
        """Implements: FR-LEAD-003 — rescore when scoring fields change."""
        require(actor, "lead.write")
        lead = self.store.get(self.store.leads, lead_id, "Lead")
        before, after = changes(lead, **fields)
        if SCORING_FIELDS & after.keys():
            score, grade = score_lead(lead.source, lead.employees, lead.has_budget, lead.title)
            b2, a2 = changes(lead, score=score, grade=grade)
            before.update(b2), after.update(a2)
        if after:
            self.store.audit.record(actor.name, "Lead", lead.id, "updated", before, after, "FR-LEAD-003")
        return lead

    # --- qualification ---------------------------------------------------------
    def set_status(self, actor: User, lead_id: str, status: str, reason: str | None = None) -> Lead:
        """Implements: FR-LEAD-005"""
        require(actor, "lead.write")
        lead = self.store.get(self.store.leads, lead_id, "Lead")
        if status not in TRANSITIONS.get(lead.status, set()):
            raise BusinessRuleError(f"cannot move lead from {lead.status} to {status}", "FR-LEAD-005")
        if status == "Disqualified" and reason not in DISQUALIFY_REASONS:
            raise BusinessRuleError(f"disqualify reason must be one of {DISQUALIFY_REASONS}", "FR-LEAD-005")
        before, after = changes(lead, status=status,
                                disqualify_reason=reason if status == "Disqualified" else None)
        self.store.audit.record(actor.name, "Lead", lead.id, "status", before, after, "FR-LEAD-005")
        return lead

    # --- conversion ------------------------------------------------------------
    def convert(self, actor: User, lead_id: str, opportunity_name: str | None = None):
        """Implements: FR-LEAD-006 — returns (account, contact, opportunity)."""
        require(actor, "lead.write")
        lead = self.store.get(self.store.leads, lead_id, "Lead")
        if lead.status != "Qualified":
            raise BusinessRuleError(f"lead is {lead.status}; only Qualified leads convert", "FR-LEAD-006")
        account = self.find_account(lead.company)
        if account is None:
            account = Account(self.store.next_id("A"), lead.company, lead.region, lead.owner)
            self.store.accounts[account.id] = account
            self.store.audit.record(actor.name, "Account", account.id, "created", {},
                                    {"name": account.name}, "FR-LEAD-006")
        contact = Contact(self.store.next_id("C"), account.id, lead.first_name, lead.last_name,
                          lead.email, lead.phone)
        self.store.contacts[contact.id] = contact
        self.store.audit.record(actor.name, "Contact", contact.id, "created", {},
                                {"account_id": account.id, "email": contact.email}, "FR-LEAD-006")
        opp = self.crm.opportunities.create(
            actor, account.id, opportunity_name or f"{lead.company} - New Business",
            owner=lead.owner, type="New Business")
        before, after = changes(lead, status="Converted", converted_account_id=account.id,
                                converted_contact_id=contact.id, converted_opportunity_id=opp.id)
        self.store.audit.record(actor.name, "Lead", lead.id, "converted", before, after, "FR-LEAD-006")
        return account, contact, opp

    def find_account(self, name: str) -> Account | None:
        n = name.strip().lower()
        return next((a for a in self.store.accounts.values() if a.name.strip().lower() == n), None)
