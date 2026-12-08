"""System integration tests: modules working together across boundaries."""
from datetime import date, timedelta
from decimal import Decimal

import pytest

from crm.errors import BusinessRuleError
from simulation.scenarios import won_deal
from tests.conftest import make_opp


def test_FR_QUOTE_002_quote_edits_flow_into_opportunity_amount(crm, people):
    raj = people["raj"]
    opp = make_opp(crm, people)
    q = crm.quotes.create(raj, opp.id)
    crm.quotes.add_line(raj, q.id, "CRM-PRO", 10)
    crm.quotes.set_discount(raj, q.id, 1, 10)
    assert opp.amount == q.net_total == Decimal("5400.00")


def test_FR_OPP_002_negotiation_requires_approved_primary_quote(crm, people):
    raj = people["raj"]
    opp = make_opp(crm, people)
    crm.opportunities.advance(raj, opp.id, "Discovery")
    q = crm.quotes.create(raj, opp.id)
    crm.quotes.add_line(raj, q.id, "CRM-PRO", 10, 25)
    crm.opportunities.advance(raj, opp.id, "Solution")
    crm.opportunities.advance(raj, opp.id, "Proposal")
    crm.quotes.submit(raj, q.id)
    with pytest.raises(BusinessRuleError, match="Approved"):
        crm.opportunities.advance(raj, opp.id, "Negotiation")
    crm.quotes.approve(people["elena"], q.id)
    crm.opportunities.advance(raj, opp.id, "Negotiation")
    assert opp.probability == 80


def test_FR_CON_001_quote_acceptance_creates_contract_subscriptions_assets(crm, people):
    _, opp, q, k = won_deal(crm, "Acme", [("GROWTH-BUNDLE", 100, 0), ("SUPPORT-PREM", 1, 0), ("IMPL", 1, 0)], term=24)
    subs = crm.contracts.subscriptions_of(k.id)
    assert {s.sku for s in subs} == {"CRM-PRO", "ANALYTICS", "SUPPORT-PREM"}
    assert len(crm.store.assets) == 1 and k.total_value == q.net_total
    assert crm.contracts.contract_arr(k.id) == q.acv


def test_FR_REN_003_renewal_quote_mirrors_active_subscriptions_after_expansion(crm, people):
    _, _, _, k = won_deal(crm, "Acme", [("CRM-PRO", 100, 0)])
    crm.contracts.add_expansion(people["sam"], k.id, "ANALYTICS", 20, k.start + timedelta(days=100))
    opp = crm.renewals.create_renewal_opportunity(k)
    q = crm.renewals.create_renewal_quote(people["sam"], opp.id)
    assert sorted(l.sku for l in q.lines) == ["ANALYTICS", "CRM-PRO"]
    assert q.acv == (crm.contracts.contract_arr(k.id) * Decimal("1.05")).quantize(Decimal("0.01"))


def test_FR_TERM_004_termination_closes_open_renewal_as_churn(crm, people):
    _, _, _, k = won_deal(crm, "Acme", [("CRM-PRO", 10, 0)])
    crm.clock.set(k.end - timedelta(days=80))
    crm.run_daily_jobs()
    renewal = crm.opportunities.get(k.renewal_opportunity_id)
    t = crm.terminations.request(people["fatima"], k.id, "M&A", crm.clock.today)
    crm.clock.set(t.effective_date)
    crm.run_daily_jobs()
    assert renewal.stage == "Closed Lost" and renewal.loss_reason == "Churn"


def test_FR_REN_006_terminated_contract_is_not_auto_renewed(crm, people):
    _, _, _, k = won_deal(crm, "Acme", [("CRM-PRO", 10, 0)], auto_renew=True)
    crm.clock.set(k.end - timedelta(days=10))
    crm.terminations.request(people["sam"], k.id, "Budget", crm.clock.today)
    crm.clock.set(k.end + timedelta(days=1))
    crm.run_daily_jobs()
    assert k.status == "Terminated" and len(crm.store.contracts) == 1


def test_FR_MIG_002_migrated_contracts_feed_renewal_job(crm, people):
    from simulation.legacy_data import LEGACY
    crm.migration.run(people["grace"], LEGACY)
    crm.clock.set(date(2026, 3, 2))
    created = crm.renewals.run_daily_job()["created"]
    assert len(created) == 2        # CT-1002 and CT-1004 end within 90 days


def test_FR_AUD_001_audit_filters_by_entity(crm, people):
    _, opp, _, _ = won_deal(crm, "Acme", [("CRM-PRO", 10, 0)])
    entries = crm.audit.filter(entity_id=opp.id)
    assert [e.action for e in entries][0] == "created" and entries[-1].after["stage"] == "Closed Won"
