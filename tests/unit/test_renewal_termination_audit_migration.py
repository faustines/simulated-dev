from dataclasses import FrozenInstanceError
from datetime import date, timedelta
from decimal import Decimal

import pytest

from crm.environments import can_promote
from crm.errors import BusinessRuleError, PermissionDenied
from crm.renewals import churn_risk
from crm.terminations import effective_date
from simulation.legacy_data import LEGACY
from simulation.scenarios import won_deal


def test_FR_REN_001_renewal_opportunity_created_90_days_before_end(crm):
    acct, _, _, k = won_deal(crm, "Acme", [("CRM-PRO", 10, 0)])
    crm.clock.set(k.end - timedelta(days=91))
    assert crm.renewals.run_daily_job()["created"] == []
    crm.clock.set(k.end - timedelta(days=90))
    [opp_id] = crm.renewals.run_daily_job()["created"]
    opp = crm.opportunities.get(opp_id)
    assert opp.type == "Renewal" and opp.close_date == k.end and opp.amount == Decimal("6300.00")


def test_FR_REN_002_only_one_renewal_per_contract(crm):
    _, _, _, k = won_deal(crm, "Acme", [("CRM-PRO", 10, 0)])
    crm.clock.set(k.end - timedelta(days=30))
    crm.renewals.run_daily_job()
    crm.renewals.run_daily_job()
    assert sum(o.type == "Renewal" for o in crm.store.opportunities.values()) == 1


def test_FR_REN_003_uplift_range_and_lines(crm, people):
    _, _, _, k = won_deal(crm, "Acme", [("CRM-PRO", 10, 0)])
    opp = crm.renewals.create_renewal_opportunity(k)
    with pytest.raises(BusinessRuleError):
        crm.renewals.create_renewal_quote(people["sam"], opp.id, 8)
    q = crm.renewals.create_renewal_quote(people["sam"], opp.id, 7)
    assert [(l.sku, l.quantity, l.unit_net) for l in q.lines] == [("CRM-PRO", 10, Decimal("642.00"))]
    assert q.term_months == 12


def test_FR_REN_004_churn_risk_example():
    assert churn_risk(40, 1, 5) == (80, "High")
    assert churn_risk(90, 2, 9) == (40, "Medium")
    assert churn_risk(90, 0, 8) == (0, "Low")


def test_FR_REN_005_renewal_creates_next_contract(crm, people):
    _, _, _, k = won_deal(crm, "Acme", [("CRM-PRO", 10, 0)])
    opp = crm.renewals.create_renewal_opportunity(k)
    q = crm.renewals.create_renewal_quote(people["sam"], opp.id)
    crm.quotes.submit(people["sam"], q.id)
    new = crm.quotes.accept(people["fatima"], q.id)
    assert new.start == k.end + timedelta(days=1) and k.status == "Renewed" and opp.stage == "Closed Won"


def test_FR_REN_006_auto_renew_vs_expire(crm):
    _, _, _, auto = won_deal(crm, "Auto Co", [("CRM-PRO", 10, 0)], auto_renew=True)
    _, _, _, fixed = won_deal(crm, "Fixed Co", [("CRM-PRO", 10, 0)])
    crm.clock.set(auto.end + timedelta(days=1))
    crm.renewals.run_daily_job()
    assert auto.status == "Renewed" and fixed.status == "Expired"


def test_FR_TERM_001_request_needs_reason_and_role(crm, people):
    _, _, _, k = won_deal(crm, "Acme", [("CRM-PRO", 10, 0)])
    with pytest.raises(PermissionDenied):
        crm.terminations.request(people["raj"], k.id, "Budget", crm.clock.today)
    with pytest.raises(BusinessRuleError):
        crm.terminations.request(people["sam"], k.id, "Bored", crm.clock.today)
    t = crm.terminations.request(people["sam"], k.id, "Budget", crm.clock.today)
    assert t.status == "Pending" and k.status == "Pending Termination"


def test_FR_TERM_002_notice_period_example():
    assert effective_date(date(2026, 3, 1), date(2026, 3, 10), 30, date(2026, 12, 31)) == date(2026, 3, 31)
    assert effective_date(date(2026, 3, 1), date(2027, 3, 1), 30, date(2026, 12, 31)) == date(2026, 12, 31)


def test_FR_TERM_003_fee_and_credit(crm, people):
    _, _, _, k = won_deal(crm, "Acme", [("CRM-PRO", 10, 0)])     # 6000/yr
    remaining, fee, credit = crm.terminations.quote_fee(k.id, k.end - timedelta(days=73))
    assert (remaining, fee, credit) == (Decimal("1200.00"), Decimal("600.00"), Decimal("600.00"))
    assert crm.terminations.quote_fee(k.id, k.end) == (0, 0, 0)


def test_FR_TERM_004_and_005_termination_completes_and_records_churn(crm, people):
    _, _, _, k = won_deal(crm, "Acme", [("CRM-PRO", 10, 0)])
    t = crm.terminations.request(people["sam"], k.id, "Competitor", crm.clock.today)
    crm.clock.set(t.effective_date)
    crm.terminations.run_daily_job()
    assert k.status == "Terminated" and t.status == "Completed"
    assert all(s.status == "Cancelled" for s in crm.store.subscriptions.values())
    assert crm.terminations.churn_summary() == {"total": Decimal("6000.00"), "by_reason": {"Competitor": Decimal("6000.00")}}


def test_FR_TERM_006_retention_task_and_withdraw(crm, people):
    _, _, _, k = won_deal(crm, "Big Co", [("CRM-ENT", 50, 0)])       # 60k ARR
    t = crm.terminations.request(people["sam"], k.id, "Budget", crm.clock.today)
    assert len(crm.store.tasks) == 1
    crm.terminations.withdraw(people["sam"], t.id)
    assert t.status == "Withdrawn" and k.status == "Active"
    with pytest.raises(BusinessRuleError):
        crm.terminations.withdraw(people["sam"], t.id)


def test_FR_AUD_001_every_change_is_audited_and_immutable(crm):
    won_deal(crm, "Acme", [("CRM-PRO", 10, 0)])
    entities = {e.entity for e in crm.audit.entries}
    assert {"Lead", "Account", "Contact", "Opportunity", "Quote", "Contract", "Subscription"} <= entities
    with pytest.raises(FrozenInstanceError):
        crm.audit.entries[0].action = "tampered"
    assert crm.audit.filter(fr="FR-LEAD-006")


def test_FR_AUD_002_marketing_cannot_quote(crm, people):
    _, opp, _, _ = won_deal(crm, "Acme", [("CRM-PRO", 10, 0)])
    with pytest.raises(PermissionDenied):
        crm.quotes.create(people["maya"], opp.id)


def test_FR_MIG_001_promotion_only_to_next_env_after_gate():
    assert can_promote("DEV", "QA", True)[0]
    assert not can_promote("DEV", "UAT", True)[0]
    assert not can_promote("QA", "UAT", False)[0]


def test_FR_MIG_002_migration_reconciles_and_rejects_bad_rows(crm, people):
    r = crm.migration.run(people["grace"], LEGACY)
    assert r["balanced"]
    assert {e["row"] for e in r["errors"]} == {"CO-3006", "CT-1006", "SB-2008", "SB-2009"}
    assert any(s.sku == "CRM-PRO" and s.external_id == "SB-2002" for s in crm.store.subscriptions.values())


def test_FR_MIG_003_masking_outside_production(crm, people):
    crm.migration.run(people["grace"], LEGACY, mask_pii=True)
    assert all(c.email.endswith("@example.test") and c.phone == "" for c in crm.store.contacts.values())


def test_FR_MIG_004_second_run_inserts_nothing(crm, people):
    crm.migration.run(people["grace"], LEGACY)
    again = crm.migration.run(people["grace"], LEGACY)
    assert sum(e["inserted"] for e in again["entities"].values()) == 0 and again["balanced"]
