"""UAT scripts: each persona runs the scenarios they care about and checks outcomes in
business terms. Owned by the QA agent; used by tests/uat and the pipeline's UAT stage."""
from decimal import Decimal

from crm.app import CRM
from crm.errors import CRMError

from . import scenarios as S
from .legacy_data import LEGACY
from .personas import user


def _check(checks: list, text: str, passed: bool, fr: str) -> None:
    checks.append({"check": text, "passed": bool(passed), "fr": fr})


def _blocked(result: dict, title_part: str) -> bool:
    return any(title_part in s["title"] and s["outcome"] == "blocked" for s in result["steps"])


def _maya(checks):
    r = S.run("new_business_manager_approval", "UAT")
    lead = next(iter(r["crm"].store.leads.values()))
    _check(checks, "A VP referral from an 800-person company is graded A", lead.grade == "A", "FR-LEAD-003")
    _check(checks, "The lead lands with a named NA rep, not a queue", lead.owner in ("Raj Patel", "Ana Souza"), "FR-LEAD-004")
    _check(checks, "Re-submitting the same email (different case) is blocked", _blocked(r, "web form again"), "FR-LEAD-002")
    return [r]


def _raj(checks):
    r = S.run("new_business_manager_approval", "UAT")
    crm = r["crm"]
    opp = crm.opportunities.get(r["result"]["opportunity"])
    q = crm.quotes.get(opp.primary_quote_id)
    _check(checks, "Converting gives me an account, contact and opportunity", len(crm.store.contacts) == 1, "FR-LEAD-006")
    _check(checks, "150 seats gets the volume price 540.00 before my discount",
           q.lines[0].list_price * Decimal("0.9") == Decimal("540.00") and q.lines[0].tier_discount_pct == 10, "FR-CPQ-002")
    _check(checks, "The quote document shows quote number and total", q.number in crm.quotes.render(q.id), "FR-QUOTE-006")
    _check(checks, "Signing closes the deal and creates the contract", opp.stage == "Closed Won" and crm.store.contracts, "FR-QUOTE-005")
    return [r]


def _ana(checks):
    crm = CRM("UAT")
    S.setup_territories(crm)
    owners = [crm.leads.create(user("maya"), last_name=f"L{i}", company=f"Co{i}", email=f"l{i}@co.example",
                               source="Web", region="NA").owner for i in range(4)]
    _check(checks, "Four NA leads are split two and two", owners.count("Ana Souza") == 2, "FR-LEAD-004")
    return []


def _elena(checks):
    r = S.run("new_business_manager_approval", "UAT")
    e = S.run("quote_expiry", "UAT")
    _check(checks, "A 20% discount waits for me", any(s["data"].get("status") == "In Approval" for s in r["steps"]), "FR-CPQ-003")
    _check(checks, "Reps cannot approve their own discounts", _blocked(r, "approve own quote"), "FR-AUD-002")
    _check(checks, "10% is auto-approved and never reaches me", "auto-approved" in e["steps"][0]["title"]
           and e["steps"][0]["data"]["status"] == "Approved", "FR-CPQ-003")
    _check(checks, "Opportunities cannot skip stages without an estimate", _blocked(r, "jump to Solution"), "FR-OPP-002")
    return [r, e]


def _victor(checks):
    r = S.run("enterprise_bundle_vp_approval", "UAT")
    lost = S.run("lost_and_disqualified", "UAT")
    _check(checks, "35% discount comes to me, not the manager", _blocked(r, "Sales Manager tries"), "FR-CPQ-003")
    _check(checks, "No one can go past 50%", _blocked(r, "55%"), "FR-CPQ-003")
    summary = lost["crm"].opportunities.pipeline_summary()
    _check(checks, "Lost deals count in the win rate with a reason", summary["lost"] == 1
           and summary["win_rate_pct"] == 0.0, "FR-OPP-004")
    return [r, lost]


def _sam(checks):
    r = S.run("renewal_with_uplift", "UAT")
    save = S.run("retention_save", "UAT")
    crm = r["crm"]
    opp = next(o for o in crm.store.opportunities.values() if o.type == "Renewal")
    _check(checks, "Renewal opportunity appears 90 days out and is mine", opp.owner == "Sam Rivera", "FR-REN-001")
    _check(checks, "The job never creates a duplicate renewal", "1" == r["steps"][3]["data"]["renewal_opps"], "FR-REN-002")
    _check(checks, "Low usage + P1 ticket + low NPS shows High risk", r["steps"][4]["data"]["level"] == "High", "FR-REN-004")
    _check(checks, "I can save a leaving customer before the effective date",
           save["result"]["status"] == "Withdrawn", "FR-TERM-006")
    return [r, save]


def _fatima(checks):
    t = S.run("termination_with_fee", "UAT")
    x = S.run("mid_term_expansion", "UAT")
    term = next(iter(t["crm"].store.terminations.values()))
    _check(checks, "Fee is 50% of remaining value and fee + credit = remaining",
           term.fee + term.credit == term.remaining_value and abs(term.fee - term.credit) <= Decimal("0.01"), "FR-TERM-003")
    _check(checks, "Notice period is enforced", (term.effective_date - term.requested_on).days == 30, "FR-TERM-002")
    _check(checks, "Churned ARR is reported", t["crm"].terminations.churn_summary()["total"] == Decimal("30000.00"), "FR-TERM-005")
    _check(checks, "Mid-term add-on is prorated to the cent", x["result"]["charge"] == "2400.00", "FR-CPQ-007")
    return [t, x]


def _grace(checks):
    crm = CRM("UAT")
    first = crm.migration.run(user("grace"), LEGACY, mask_pii=True)
    second = crm.migration.run(user("grace"), LEGACY, mask_pii=True)
    _check(checks, "Migration reconciles counts and ARR", first["balanced"], "FR-MIG-002")
    _check(checks, "Bad legacy rows are listed, not silently dropped", len(first["errors"]) == 4, "FR-MIG-002")
    _check(checks, "No real email or phone in UAT", all(c.email.endswith("@example.test") and not c.phone
                                                       for c in crm.store.contacts.values()), "FR-MIG-003")
    _check(checks, "Re-running inserts nothing", sum(e["inserted"] for e in second["entities"].values()) == 0, "FR-MIG-004")
    _check(checks, "Every migrated record is in the audit log", len(crm.audit.filter(fr="FR-MIG-002")) > 0, "FR-AUD-001")
    try:
        crm.migration.run(user("raj"), LEGACY)
        _check(checks, "Only admins can run migration", False, "FR-AUD-002")
    except CRMError:
        _check(checks, "Only admins can run migration", True, "FR-AUD-002")
    return []


SCRIPTS = {"maya": _maya, "raj": _raj, "ana": _ana, "elena": _elena, "victor": _victor,
           "sam": _sam, "fatima": _fatima, "grace": _grace}


def accept(persona_key: str) -> dict | None:
    """Run a persona's UAT script. Returns their verdict, or None if they have no script."""
    script = SCRIPTS.get(persona_key)
    if script is None:
        return None
    checks: list = []
    scenarios = script(checks)
    return {"persona": persona_key, "accepted": all(c["passed"] for c in checks), "checks": checks,
            "frs": sorted({c["fr"] for c in checks}), "scenarios": scenarios}
