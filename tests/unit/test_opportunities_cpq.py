from datetime import date
from decimal import Decimal

import pytest

from crm import cpq
from crm.errors import BusinessRuleError
from crm.opportunities import expected_revenue
from tests.conftest import make_opp


# ---------------------------------------------------------------- opportunities
def test_FR_OPP_001_probability_follows_stage(crm, people):
    opp = make_opp(crm, people)
    crm.opportunities.advance(people["raj"], opp.id, "Discovery")
    assert opp.probability == 20


def test_FR_OPP_002_cannot_skip_stages(crm, people):
    opp = make_opp(crm, people)
    with pytest.raises(BusinessRuleError, match="skip"):
        crm.opportunities.advance(people["raj"], opp.id, "Solution")


def test_FR_OPP_002_solution_needs_amount_and_proposal_needs_quote(crm, people):
    raj, opp = people["raj"], make_opp(crm, people)
    crm.opportunities.advance(raj, opp.id, "Discovery")
    with pytest.raises(BusinessRuleError, match="amount"):
        crm.opportunities.advance(raj, opp.id, "Solution")
    crm.opportunities.set_amount(raj, opp.id, 1000)
    crm.opportunities.advance(raj, opp.id, "Solution")
    with pytest.raises(BusinessRuleError, match="primary quote"):
        crm.opportunities.advance(raj, opp.id, "Proposal")


def test_FR_OPP_002_closed_won_only_through_quote(crm, people):
    opp = make_opp(crm, people)
    with pytest.raises(BusinessRuleError, match="quote acceptance"):
        crm.opportunities.advance(people["raj"], opp.id, "Closed Won")


def test_FR_OPP_003_close_lost_needs_valid_reason(crm, people):
    opp = make_opp(crm, people)
    with pytest.raises(BusinessRuleError):
        crm.opportunities.close_lost(people["raj"], opp.id, "Bad luck")
    crm.opportunities.close_lost(people["raj"], opp.id, "Price")
    assert (opp.stage, opp.probability, opp.loss_reason) == ("Closed Lost", 0, "Price")


def test_FR_OPP_004_expected_revenue_and_pipeline(crm, people):
    opp = make_opp(crm, people)
    crm.opportunities.set_amount(people["raj"], opp.id, "12345.67")
    assert expected_revenue(opp) == Decimal("1234.57")
    summary = crm.opportunities.pipeline_summary()
    assert summary["by_stage"]["Prospecting"]["count"] == 1 and summary["win_rate_pct"] is None


def test_FR_OPP_005_invalid_type_rejected(crm, people):
    opp = make_opp(crm, people)
    with pytest.raises(Exception, match="FR-OPP-005"):
        crm.opportunities.create(people["raj"], opp.account_id, "x", "Raj Patel", type="Upsell")


# ---------------------------------------------------------------- CPQ
def test_FR_CPQ_001_inactive_product_cannot_be_quoted(crm, people):
    q = crm.quotes.create(people["raj"], make_opp(crm, people).id)
    with pytest.raises(BusinessRuleError, match="inactive"):
        crm.quotes.add_line(people["raj"], q.id, "CRM-LEGACY", 10)


@pytest.mark.parametrize("qty,price", [(50, "600.00"), (99, "600.00"), (100, "540.00"), (499, "540.00"), (500, "480.00")])
def test_FR_CPQ_002_volume_tiers(qty, price):
    assert cpq.tier_unit_price("CRM-PRO", qty) == Decimal(price)


def test_FR_CPQ_002_tiers_do_not_apply_to_per_org_products():
    assert cpq.tier_discount("SUPPORT-PREM", 1000) == 0


@pytest.mark.parametrize("disc,role", [(0, None), (15, None), (15.01, "SalesManager"), (30, "SalesManager"),
                                       (30.5, "VPSales"), (50, "VPSales")])
def test_FR_CPQ_003_approval_thresholds(disc, role):
    assert cpq.required_approver(disc) == role


def test_FR_CPQ_003_discount_over_50_refused():
    with pytest.raises(BusinessRuleError):
        cpq.validate_discount(51)


def test_FR_CPQ_004_bundle_expands_with_bundle_discount(crm, people):
    q = crm.quotes.create(people["raj"], make_opp(crm, people).id)
    lines = crm.quotes.add_line(people["raj"], q.id, "GROWTH-BUNDLE", 100)
    assert [l.sku for l in lines] == ["CRM-PRO", "ANALYTICS"]
    assert all(l.bundle_discount_pct == 10 and l.bundle_parent == "GROWTH-BUNDLE" for l in lines)
    assert lines[0].unit_net == Decimal("486.00")      # 600 -10% tier -10% bundle


def test_FR_CPQ_005_term_pricing_and_multi_year_discount(crm, people):
    raj = people["raj"]
    q = crm.quotes.create(raj, make_opp(crm, people).id, term_months=24)
    crm.quotes.add_line(raj, q.id, "CRM-PRO", 10)
    crm.quotes.add_line(raj, q.id, "IMPL", 1)
    sub, impl = q.lines
    assert sub.unit_net == Decimal("570.00") and sub.total == Decimal("11400.00")   # 5700/yr × 2
    assert impl.total == Decimal("15000.00")


def test_FR_CPQ_005_only_12_24_36_month_terms(crm, people):
    with pytest.raises(BusinessRuleError):
        crm.quotes.create(people["raj"], make_opp(crm, people).id, term_months=18)


def test_FR_CPQ_006_analytics_requires_platform_and_fits_seats(crm, people):
    raj = people["raj"]
    q = crm.quotes.create(raj, make_opp(crm, people).id)
    crm.quotes.add_line(raj, q.id, "ANALYTICS", 10)
    with pytest.raises(BusinessRuleError, match="requires"):
        crm.quotes.submit(raj, q.id)
    crm.quotes.add_line(raj, q.id, "CRM-PRO", 5)
    with pytest.raises(BusinessRuleError, match="exceed"):
        crm.quotes.submit(raj, q.id)


def test_FR_CPQ_007_proration_example():
    assert cpq.prorate(600, date(2026, 10, 20), date(2026, 12, 31)) == Decimal("120.00")   # 73 days
