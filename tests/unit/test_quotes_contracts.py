from datetime import date
from decimal import Decimal

import pytest

from crm.errors import BusinessRuleError, PermissionDenied
from tests.conftest import make_opp


def _quote(crm, people, lines=(("CRM-PRO", 10, 0),), term=12):
    raj = people["raj"]
    opp = make_opp(crm, people)
    q = crm.quotes.create(raj, opp.id, term_months=term)
    for sku, qty, d in lines:
        crm.quotes.add_line(raj, q.id, sku, qty, d)
    return opp, q


def test_FR_QUOTE_001_versions_and_primary(crm, people):
    opp, q1 = _quote(crm, people)
    q2 = crm.quotes.create(people["raj"], opp.id)
    assert (q1.version, q2.version) == (1, 2)
    assert not q1.is_primary and q2.is_primary and opp.primary_quote_id == q2.id


def test_FR_QUOTE_001_closed_opportunity_cannot_be_quoted(crm, people):
    opp = make_opp(crm, people)
    crm.opportunities.close_lost(people["raj"], opp.id, "Timing")
    with pytest.raises(BusinessRuleError):
        crm.quotes.create(people["raj"], opp.id)


def test_FR_QUOTE_002_totals_and_opportunity_amount(crm, people):
    opp, q = _quote(crm, people, [("CRM-PRO", 10, 10), ("IMPL", 1, 0)])
    assert q.list_total == Decimal("21000.00")
    assert q.acv == Decimal("5400.00") and q.one_time_total == Decimal("15000.00")
    assert q.net_total == Decimal("20400.00") and q.discount_total == Decimal("600.00")
    assert opp.amount == q.net_total


def test_FR_QUOTE_003_manager_tier_and_rep_cannot_approve(crm, people):
    _, q = _quote(crm, people, [("CRM-PRO", 10, 20)])
    crm.quotes.submit(people["raj"], q.id)
    assert (q.status, q.required_approver_role) == ("In Approval", "SalesManager")
    with pytest.raises(PermissionDenied):
        crm.quotes.approve(people["raj"], q.id)
    crm.quotes.approve(people["elena"], q.id)
    assert q.status == "Approved" and q.approved_by == "Elena Rossi"


def test_FR_QUOTE_003_reject_and_edit_resets_to_draft(crm, people):
    _, q = _quote(crm, people, [("CRM-PRO", 10, 40)])
    crm.quotes.submit(people["raj"], q.id)
    crm.quotes.reject(people["victor"], q.id, "Too deep")
    assert q.status == "Rejected"
    crm.quotes.set_discount(people["raj"], q.id, 1, 10)
    assert q.status == "Draft"


def test_FR_QUOTE_004_expired_quote_cannot_be_accepted(crm, people):
    _, q = _quote(crm, people)
    crm.quotes.submit(people["raj"], q.id)
    assert q.expires_on == date(2026, 2, 4)
    crm.clock.set(date(2026, 2, 5))
    with pytest.raises(BusinessRuleError, match="expired"):
        crm.quotes.accept(people["raj"], q.id)
    assert q.status == "Expired"


def test_FR_QUOTE_005_accept_requires_approved_primary(crm, people):
    opp, q = _quote(crm, people)
    with pytest.raises(BusinessRuleError, match="Approved"):
        crm.quotes.accept(people["raj"], q.id)
    crm.quotes.submit(people["raj"], q.id)
    contract = crm.quotes.accept(people["raj"], q.id, date(2026, 2, 1))
    assert q.status == "Accepted" and opp.stage == "Closed Won" and opp.amount == q.net_total
    assert contract.quote_id == q.id


def test_FR_QUOTE_006_document_contains_key_fields(crm, people):
    _, q = _quote(crm, people, [("CRM-PRO", 10, 5)])
    doc = crm.quotes.render(q.id)
    for text in (q.number, "Acme Corp", "CRM-PRO", "Term: 12 months", str(q.net_total), "2026-02-04"):
        assert text in doc


def _contract(crm, people, lines=(("CRM-PRO", 10, 0), ("IMPL", 1, 0)), start=date(2026, 2, 1), term=12):
    _, q = _quote(crm, people, lines, term)
    crm.quotes.submit(people["raj"], q.id)
    return crm.quotes.accept(people["raj"], q.id, start), q


def test_FR_CON_001_contract_dates_and_value(crm, people):
    k, q = _contract(crm, people)
    assert (k.start, k.end, k.status, k.notice_days) == (date(2026, 2, 1), date(2027, 1, 31), "Active", 30)
    assert k.total_value == q.net_total


def test_FR_CON_002_subscriptions_and_assets(crm, people):
    k, _ = _contract(crm, people)
    subs = crm.contracts.subscriptions_of(k.id)
    assert [(s.sku, s.quantity, s.annual_price, s.end) for s in subs] == [("CRM-PRO", 10, Decimal("6000.00"), k.end)]
    assert [a.sku for a in crm.store.assets.values()] == ["IMPL"]


def test_FR_CON_003_arr_and_mrr(crm, people):
    k, _ = _contract(crm, people)
    assert crm.contracts.account_arr(k.account_id, date(2026, 6, 1)) == Decimal("6000.00")
    assert crm.contracts.account_arr(k.account_id, date(2026, 1, 15)) == 0      # before start
    assert crm.contracts.mrr(Decimal("6000.00")) == Decimal("500.00")


def test_FR_CON_004_expansion_is_prorated_and_co_termed(crm, people):
    k, _ = _contract(crm, people)
    sub, charge = crm.contracts.add_expansion(people["sam"], k.id, "CRM-PRO", 5, date(2026, 11, 20))
    assert sub.end == k.end and sub.annual_price == Decimal("3000.00")
    assert charge == Decimal("600.00")       # 73 days of 3000
    with pytest.raises(BusinessRuleError):
        crm.contracts.add_expansion(people["sam"], k.id, "CRM-PRO", 5, date(2027, 3, 1))
