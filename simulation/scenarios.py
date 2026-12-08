"""Business scenarios that drive the CRM through its lifecycle.

Each scenario takes a fresh ``CRM`` and a ``Recorder``; every step it records keeps the audit
entries written during that step, so the visualiser can show exactly what changed.
"""
from datetime import date, timedelta
from decimal import Decimal

from crm.app import CRM
from crm.errors import CRMError
from crm.security import SYSTEM_USER

from .personas import user


class Recorder:
    def __init__(self, crm: CRM):
        self.crm = crm
        self.steps: list[dict] = []
        self._seq = len(crm.audit)

    def step(self, title: str, actor: str, frs: list[str], note: str = "", **data) -> dict:
        entries = self.crm.audit.filter(since_seq=self._seq)
        self._seq = len(self.crm.audit)
        s = {"n": len(self.steps) + 1, "on": self.crm.clock.today.isoformat(), "title": title,
             "actor": actor, "frs": frs, "note": note,
             "data": {k: str(v) for k, v in data.items()},
             "audit": [e.as_dict() for e in entries], "outcome": "ok"}
        self.steps.append(s)
        return s

    def blocked(self, title: str, actor: str, frs: list[str], fn) -> dict:
        """Run ``fn`` expecting a business rule to refuse it; record the refusal."""
        try:
            fn()
        except CRMError as exc:
            s = self.step(title, actor, frs, f"Refused as designed: {exc}")
            s["outcome"] = "blocked"
            return s
        s = self.step(title, actor, frs, "EXPECTED A REFUSAL BUT THE ACTION SUCCEEDED")
        s["outcome"] = "defect"
        return s


def setup_territories(crm: CRM) -> None:
    crm.leads.set_territory("NA", ["Raj Patel", "Ana Souza"])
    crm.leads.set_territory("EMEA", ["Raj Patel"])


def won_deal(crm: CRM, company: str, lines: list[tuple], term: int = 12, auto_renew: bool = False,
             region: str = "NA", email: str | None = None):
    """Fast path used by later-lifecycle scenarios: returns (account, opportunity, quote, contract)."""
    raj, elena, victor = user("raj"), user("elena"), user("victor")
    lead = crm.leads.create(raj, first_name="Pat", last_name="Buyer", company=company,
                            email=email or f"buyer@{company.split()[0].lower()}.example",
                            source="Referral", region=region, employees=500, has_budget=True,
                            title="VP Operations")
    crm.leads.set_status(raj, lead.id, "Working")
    crm.leads.set_status(raj, lead.id, "Qualified")
    account, _, opp = crm.leads.convert(raj, lead.id)
    q = crm.quotes.create(raj, opp.id, term_months=term, auto_renew=auto_renew)
    for sku, qty, disc in lines:
        crm.quotes.add_line(raj, q.id, sku, qty, disc)
    crm.quotes.submit(raj, q.id)
    if q.status == "In Approval":
        crm.quotes.approve(victor if q.required_approver_role == "VPSales" else elena, q.id)
    contract = crm.quotes.accept(raj, q.id, crm.clock.today)
    return account, opp, q, contract


# ---------------------------------------------------------------------------------------
def new_business_manager_approval(crm: CRM, rec: Recorder) -> dict:
    """Lead → Opportunity → CPQ quote at 20% → manager approval → Closed Won → contract."""
    setup_territories(crm)
    maya, raj, elena = user("maya"), user("raj"), user("elena")
    lead = crm.leads.create(maya, first_name="Jordan", last_name="Lee", company="Northwind Health",
                            email="jordan.lee@northwind.example", source="Referral", region="NA",
                            title="VP Revenue Operations", employees=800, has_budget=True)
    rec.step("Marketing captures a referral lead", maya.name, ["FR-LEAD-001", "FR-LEAD-003", "FR-LEAD-004"],
             f"Scored {lead.score} (grade {lead.grade}); routed round-robin to {lead.owner}.",
             score=lead.score, grade=lead.grade, owner=lead.owner)
    rec.blocked("Same person submits the web form again", maya.name, ["FR-LEAD-002"],
                lambda: crm.leads.create(maya, last_name="Lee", company="Northwind", email="JORDAN.LEE@northwind.example",
                                         source="Web", region="NA"))
    crm.leads.set_status(raj, lead.id, "Working")
    crm.leads.set_status(raj, lead.id, "Qualified")
    rec.step("Rep works and qualifies the lead", raj.name, ["FR-LEAD-005"], "New → Working → Qualified")
    account, contact, opp = crm.leads.convert(raj, lead.id)
    rec.step("Lead converted", raj.name, ["FR-LEAD-006", "FR-OPP-005"],
             f"Created account {account.id}, contact {contact.id}, opportunity {opp.id} (Prospecting).",
             account=account.id, opportunity=opp.id)
    crm.opportunities.advance(raj, opp.id, "Discovery")
    rec.blocked("Rep tries to jump to Solution with no amount", raj.name, ["FR-OPP-002"],
                lambda: crm.opportunities.advance(raj, opp.id, "Solution"))
    crm.opportunities.set_amount(raj, opp.id, 90000)
    crm.opportunities.advance(raj, opp.id, "Solution")
    rec.step("Discovery done, estimate entered, moved to Solution", raj.name, ["FR-OPP-001", "FR-OPP-002"],
             "Probability 40%.", probability=opp.probability)
    q = crm.quotes.create(raj, opp.id, term_months=12)
    crm.quotes.add_line(raj, q.id, "CRM-PRO", 150, 20)
    crm.quotes.add_line(raj, q.id, "IMPL", 1, 0)
    rec.step("Rep builds the quote in CPQ", raj.name, ["FR-QUOTE-001", "FR-CPQ-002", "FR-QUOTE-002"],
             "150 seats hits the 100+ tier (540.00); rep adds a 20% discount.",
             unit_net=q.lines[0].unit_net, acv=q.acv, tcv=q.net_total)
    crm.quotes.submit(raj, q.id)
    rec.step("Quote submitted for approval", raj.name, ["FR-QUOTE-003", "FR-CPQ-003"],
             f"20% > 15% so it needs {q.required_approver_role}.", status=q.status)
    rec.blocked("Rep tries to approve own quote", raj.name, ["FR-AUD-002"], lambda: crm.quotes.approve(raj, q.id))
    crm.quotes.approve(elena, q.id)
    rec.step("Sales Manager approves", elena.name, ["FR-QUOTE-003"], status=q.status)
    crm.opportunities.advance(raj, opp.id, "Proposal")
    crm.opportunities.advance(raj, opp.id, "Negotiation")
    rec.step("Proposal sent, negotiation", raj.name, ["FR-OPP-002"], "Gate: approved primary quote.",
             document=crm.quotes.render(q.id).splitlines()[0])
    contract = crm.quotes.accept(raj, q.id, date(2026, 2, 1))
    subs = crm.contracts.subscriptions_of(contract.id)
    rec.step("Customer signs → Closed Won → contract", raj.name,
             ["FR-QUOTE-005", "FR-CON-001", "FR-CON-002", "FR-CON-003"],
             f"Contract {contract.id} {contract.start}…{contract.end}; {len(subs)} subscription(s), "
             f"implementation booked as an asset.",
             arr=crm.contracts.account_arr(account.id, date(2026, 2, 1)), opp_stage=opp.stage)
    return {"opportunity": opp.id, "contract": contract.id, "tcv": str(q.net_total)}


def enterprise_bundle_vp_approval(crm: CRM, rec: Recorder) -> dict:
    """36-month Growth Bundle at 35% → VP approval; bundle, tier and multi-year pricing."""
    setup_territories(crm)
    raj, elena, victor = user("raj"), user("elena"), user("victor")
    lead = crm.leads.create(raj, first_name="Mo", last_name="Haddad", company="Atlas Freight",
                            email="mo@atlasfreight.example", source="Partner", region="NA",
                            employees=4000, has_budget=True, title="Chief Revenue Officer")
    crm.leads.set_status(raj, lead.id, "Working")
    crm.leads.set_status(raj, lead.id, "Qualified")
    account, _, opp = crm.leads.convert(raj, lead.id)
    rec.step("Enterprise lead qualified and converted", raj.name, ["FR-LEAD-003", "FR-LEAD-006"],
             f"Score {lead.score} grade {lead.grade}.")
    q = crm.quotes.create(raj, opp.id, term_months=36)
    crm.quotes.add_line(raj, q.id, "GROWTH-BUNDLE", 600, 35)
    crm.quotes.add_line(raj, q.id, "SUPPORT-PREM", 1, 0)
    rec.step("Bundle quote, 600 seats, 36 months, 35% discount", raj.name,
             ["FR-CPQ-004", "FR-CPQ-002", "FR-CPQ-005"],
             "Bundle expands to CRM-PRO + ANALYTICS; 500+ tier (20%), bundle 10%, multi-year 5%, rep 35%.",
             lines=[(l.sku, str(l.unit_net)) for l in q.lines], tcv=q.net_total, acv=q.acv)
    rec.blocked("Rep tries 55% discount", raj.name, ["FR-CPQ-003"], lambda: crm.quotes.set_discount(raj, q.id, 1, 55))
    crm.quotes.submit(raj, q.id)
    rec.step("Submitted: routed to VP Sales", raj.name, ["FR-CPQ-003"], status=q.status,
             approver=q.required_approver_role)
    rec.blocked("Sales Manager tries to approve a VP-tier quote", elena.name, ["FR-AUD-002"],
                lambda: crm.quotes.approve(elena, q.id))
    crm.quotes.approve(victor, q.id)
    contract = crm.quotes.accept(raj, q.id)
    rec.step("VP approves; customer signs", victor.name, ["FR-QUOTE-003", "FR-QUOTE-005", "FR-CON-001"],
             f"Contract {contract.id} ends {contract.end}.", total_value=contract.total_value)
    return {"contract": contract.id, "tcv": str(q.net_total)}


def lost_and_disqualified(crm: CRM, rec: Recorder) -> dict:
    """A disqualified lead and an opportunity lost to a competitor."""
    setup_territories(crm)
    maya, raj = user("maya"), user("raj")
    spam = crm.leads.create(maya, last_name="Test", company="asdf", email="x@asdf.example", source="Web", region="NA")
    rec.blocked("Disqualify without a reason", raj.name, ["FR-LEAD-005"],
                lambda: crm.leads.set_status(raj, spam.id, "Disqualified"))
    crm.leads.set_status(raj, spam.id, "Disqualified", "Spam")
    rec.step("Junk lead disqualified as Spam", raj.name, ["FR-LEAD-005"], f"Score was {spam.score} ({spam.grade}).")
    lead = crm.leads.create(maya, first_name="Kim", last_name="Ng", company="Pioneer Labs", email="kim@pioneer.example",
                            source="Event", region="NA", employees=120, title="Director of Sales")
    crm.leads.set_status(raj, lead.id, "Working")
    crm.leads.set_status(raj, lead.id, "Qualified")
    _, _, opp = crm.leads.convert(raj, lead.id)
    crm.opportunities.advance(raj, opp.id, "Discovery")
    rec.blocked("Close lost with no reason", raj.name, ["FR-OPP-003"], lambda: crm.opportunities.close_lost(raj, opp.id, ""))
    crm.opportunities.close_lost(raj, opp.id, "Competitor")
    rec.step("Opportunity lost to a competitor", raj.name, ["FR-OPP-003", "FR-OPP-004"],
             win_rate=crm.opportunities.pipeline_summary()["win_rate_pct"])
    return {"opportunity": opp.id}


def quote_expiry(crm: CRM, rec: Recorder) -> dict:
    """An approved quote expires after 30 days and a new version is issued."""
    setup_territories(crm)
    raj = user("raj")
    lead = crm.leads.create(raj, last_name="Chen", company="Riverbend Bank", email="chen@riverbend.example",
                            source="Outbound", region="NA", employees=300)
    crm.leads.set_status(raj, lead.id, "Working")
    crm.leads.set_status(raj, lead.id, "Qualified")
    _, _, opp = crm.leads.convert(raj, lead.id)
    q1 = crm.quotes.create(raj, opp.id)
    crm.quotes.add_line(raj, q1.id, "CRM-PRO", 60, 10)
    crm.quotes.submit(raj, q1.id)
    rec.step("Quote v1 auto-approved (10% ≤ 15%)", raj.name, ["FR-CPQ-003", "FR-QUOTE-004"],
             f"Expires {q1.expires_on}.", status=q1.status)
    crm.clock.advance(31)
    rec.blocked("Customer tries to sign 31 days later", raj.name, ["FR-QUOTE-004"],
                lambda: crm.quotes.accept(raj, q1.id))
    q2 = crm.quotes.create(raj, opp.id)
    crm.quotes.add_line(raj, q2.id, "CRM-PRO", 60, 10)
    crm.quotes.submit(raj, q2.id)
    contract = crm.quotes.accept(raj, q2.id)
    rec.step("Quote v2 issued and signed", raj.name, ["FR-QUOTE-001", "FR-QUOTE-005"],
             f"v1 is {q1.status} and no longer primary.", contract=contract.id)
    return {"contract": contract.id}


def mid_term_expansion(crm: CRM, rec: Recorder) -> dict:
    """Customer adds Analytics seats mid-term; charge is prorated, co-termed."""
    setup_territories(crm)
    sam = user("sam")
    account, _, _, contract = won_deal(crm, "Harbor Dental", [("CRM-PRO", 80, 5)])
    rec.step("Existing customer on CRM-PRO × 80", "Raj Patel", ["FR-CON-001"],
             arr=crm.contracts.account_arr(account.id))
    crm.clock.set(contract.end - timedelta(days=72))   # 73 days remaining, inclusive
    sub, charge = crm.contracts.add_expansion(sam, contract.id, "ANALYTICS", 50)
    rec.step("CSM adds 50 Analytics seats with 73 days left", sam.name, ["FR-CON-004", "FR-CPQ-007"],
             f"Annual {sub.annual_price}, prorated charge {charge}, co-terms to {sub.end}.",
             charge=charge, arr=crm.contracts.account_arr(account.id))
    return {"charge": str(charge)}


def renewal_with_uplift(crm: CRM, rec: Recorder) -> dict:
    """90 days out: renewal opp, churn risk, 5% uplift quote, renewal signed."""
    setup_territories(crm)
    sam, fatima = user("sam"), user("fatima")
    account, _, _, contract = won_deal(crm, "Maple Insurance", [("CRM-ENT", 100, 10), ("SUPPORT-PREM", 1, 0)])
    account.csm = sam.name
    account.usage_pct, account.open_p1_tickets, account.nps = 45, 1, 6
    rec.step("Customer live on a 12-month contract", "Raj Patel", ["FR-CON-001"],
             f"Ends {contract.end}.", arr=crm.contracts.contract_arr(contract.id))
    crm.clock.set(contract.end - timedelta(days=100))
    r = crm.run_daily_jobs()
    rec.step("Daily job at 100 days out: nothing yet", "system-job", ["FR-REN-001"], created=r["renewals"]["created"])
    crm.clock.set(contract.end - timedelta(days=90))
    r = crm.run_daily_jobs()
    opp = crm.opportunities.get(contract.renewal_opportunity_id)
    rec.step("Daily job at 90 days: renewal opportunity created", "system-job", ["FR-REN-001", "FR-OPP-005"],
             f"Owner {opp.owner}; amount = ARR × 1.05.", amount=opp.amount)
    crm.run_daily_jobs()
    rec.step("Job runs again: no duplicate", "system-job", ["FR-REN-002"],
             renewal_opps=sum(1 for o in crm.store.opportunities.values() if o.type == "Renewal"))
    score, level = crm.renewals.account_risk(account.id)
    rec.step("Churn risk scored", sam.name, ["FR-REN-004"], "Usage 45%, 1 P1 ticket, NPS 6.",
             score=score, level=level)
    rec.blocked("CSM tries a 10% uplift", sam.name, ["FR-REN-003"],
                lambda: crm.renewals.create_renewal_quote(sam, opp.id, 10))
    q = crm.renewals.create_renewal_quote(sam, opp.id, 5)
    crm.quotes.submit(sam, q.id)
    rec.step("Renewal quote at 5% uplift", sam.name, ["FR-REN-003"], acv=q.acv, status=q.status)
    new = crm.quotes.accept(fatima, q.id)
    rec.step("Renewal signed: new contract starts the next day", fatima.name, ["FR-REN-005"],
             f"Old {contract.id} is {contract.status}; new {new.id} {new.start}…{new.end}.",
             new_arr=crm.contracts.contract_arr(new.id))
    return {"old": contract.id, "new": new.id}


def auto_renew_and_expiry(crm: CRM, rec: Recorder) -> dict:
    """One evergreen contract auto-renews; one without auto-renew expires and churns."""
    setup_territories(crm)
    _, _, _, evergreen = won_deal(crm, "Summit Schools", [("CRM-PRO", 40, 0)], auto_renew=True)
    _, _, _, fixed = won_deal(crm, "Delta Clinics", [("CRM-PRO", 30, 0)], auto_renew=False)
    rec.step("Two customers: one auto-renew, one not", "Raj Patel", ["FR-CON-001"],
             evergreen=evergreen.id, fixed=fixed.id)
    crm.clock.set(evergreen.end + timedelta(days=1))
    r = crm.run_daily_jobs()
    rec.step("Day after end date: job runs", "system-job", ["FR-REN-006", "FR-REN-005", "FR-OPP-003"],
             f"{evergreen.id} → {evergreen.status}; {fixed.id} → {fixed.status}.", **r["renewals"])
    return r["renewals"]


def termination_with_fee(crm: CRM, rec: Recorder) -> dict:
    """Customer cancels early: notice period, early termination fee, churn."""
    setup_territories(crm)
    sam, fatima = user("sam"), user("fatima")
    account, _, _, contract = won_deal(crm, "Copper Mills", [("CRM-PRO", 50, 0)])
    crm.clock.advance(60)
    rec.blocked("Sales rep tries to terminate", "Raj Patel", ["FR-AUD-002"],
                lambda: crm.terminations.request(user("raj"), contract.id, "Budget", crm.clock.today))
    t = crm.terminations.request(sam, contract.id, "Budget", crm.clock.today + timedelta(days=10))
    rec.step("CSM records a termination request", sam.name, ["FR-TERM-001", "FR-TERM-002", "FR-TERM-003"],
             f"Asked for +10 days; notice pushes it to {t.effective_date}. Fee {t.fee}, credit {t.credit}.",
             remaining=t.remaining_value, fee=t.fee, credit=t.credit)
    crm.clock.set(t.effective_date)
    crm.run_daily_jobs()
    rec.step("Effective date: contract terminated, churn recorded", "system-job",
             ["FR-TERM-004", "FR-TERM-005"], f"Contract {contract.status}.",
             churn=crm.terminations.churn_summary()["total"])
    return {"termination": t.id}


def retention_save(crm: CRM, rec: Recorder) -> dict:
    """High-ARR customer asks to leave; CSM gets a task and saves the account."""
    setup_territories(crm)
    sam = user("sam")
    account, _, _, contract = won_deal(crm, "Orion Aerospace", [("CRM-ENT", 60, 0)])
    account.csm = sam.name
    crm.clock.advance(30)
    t = crm.terminations.request(sam, contract.id, "Competitor", crm.clock.today)
    task = next(iter(crm.store.tasks.values()))
    rec.step("Termination requested on a 72k ARR account", sam.name, ["FR-TERM-001", "FR-TERM-006"],
             f"Retention task for {task.owner}: {task.subject}")
    crm.clock.advance(10)
    crm.terminations.withdraw(sam, t.id, "Offered training credits")
    rec.step("CSM saves the customer", sam.name, ["FR-TERM-006"],
             f"Termination {t.status}; contract {contract.status}.")
    return {"termination": t.id, "status": t.status}


SCENARIOS = {
    "new_business_manager_approval": new_business_manager_approval,
    "enterprise_bundle_vp_approval": enterprise_bundle_vp_approval,
    "lost_and_disqualified": lost_and_disqualified,
    "quote_expiry": quote_expiry,
    "mid_term_expansion": mid_term_expansion,
    "renewal_with_uplift": renewal_with_uplift,
    "auto_renew_and_expiry": auto_renew_and_expiry,
    "termination_with_fee": termination_with_fee,
    "retention_save": retention_save,
}


def run(name: str, env: str = "DEV") -> dict:
    crm = CRM(env)
    rec = Recorder(crm)
    result = SCENARIOS[name](crm, rec)
    return {"name": name, "doc": SCENARIOS[name].__doc__.strip(), "env": env, "result": result,
            "steps": rec.steps, "crm": crm,
            "passed": all(s["outcome"] != "defect" for s in rec.steps)}
