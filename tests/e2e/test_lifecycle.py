"""End-to-end: one customer's whole life, driven through the scenarios."""
from datetime import date
from decimal import Decimal

import pytest

from simulation import scenarios as S
from simulation.legacy_data import LEGACY
from simulation.personas import user
from crm.app import CRM


@pytest.mark.parametrize("name", list(S.SCENARIOS))
def test_FR_AUD_001_every_scenario_runs_without_defects(name):
    r = S.run(name)
    assert r["passed"], [s for s in r["steps"] if s["outcome"] == "defect"]
    assert len(r["crm"].audit) > 0


def test_FR_LEAD_001_to_FR_CON_003_lead_to_contract():
    r = S.run("new_business_manager_approval")
    crm = r["crm"]
    lead = next(iter(crm.store.leads.values()))
    assert lead.status == "Converted"
    assert crm.opportunities.get(r["result"]["opportunity"]).stage == "Closed Won"
    assert crm.contracts.total_arr(date(2026, 3, 1)) == Decimal("64800.00")


def test_FR_REN_005_contract_to_renewal():
    r = S.run("renewal_with_uplift")
    crm = r["crm"]
    old, new = crm.contracts.get(r["result"]["old"]), crm.contracts.get(r["result"]["new"])
    assert old.status == "Renewed" and new.previous_contract_id == old.id
    assert crm.contracts.contract_arr(new.id) == Decimal("107310.00")


def test_FR_TERM_005_contract_to_termination_and_churn():
    r = S.run("termination_with_fee")
    crm = r["crm"]
    assert crm.terminations.churn_summary()["by_reason"] == {"Budget": Decimal("30000.00")}
    assert crm.contracts.total_arr() == 0


def test_FR_REN_006_auto_renew_and_expiry():
    r = S.run("auto_renew_and_expiry")
    assert len(r["result"]["auto_renewed"]) == 1 and len(r["result"]["expired"]) == 1


def test_FR_REN_001_cutover_runs_daily_job():
    """Regression for INC-001: the cutover runbook must run the daily job after migration."""
    prod = CRM("PROD")
    prod.clock.set(date(2026, 3, 2))
    prod.migration.run(user("grace"), LEGACY)
    prod.run_daily_jobs()
    soon = [k for k in prod.store.contracts.values()
            if k.status == "Active" and (k.end - prod.clock.today).days <= 90]
    assert soon and all(k.renewal_opportunity_id for k in soon)
