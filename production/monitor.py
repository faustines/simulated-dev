"""Production monitor: checks live data against business rules and migration integrity.

Run: python -m production.monitor   (builds the simulated PROD environment, applies the cutover
runbook, checks it and writes production/monitor_report.json)
"""
import json
from datetime import timedelta
from decimal import Decimal

from crm.app import CRM
from crm.cpq import APPROVAL_THRESHOLDS
from crm.contracts import ARR_STATUSES
from crm.money import ZERO
from crm.renewals import RENEWAL_WINDOW_DAYS

AUTO_LIMIT = APPROVAL_THRESHOLDS[0][0]
INCIDENT_SEVERITIES = ("critical", "high")


def _finding(fid, fr, severity, check, records):
    return {"id": fid, "fr": fr, "severity": severity, "check": check,
            "count": len(records), "records": records[:20]}


def check(crm: CRM) -> dict:
    s, today = crm.store, crm.clock.today
    findings = []

    due = [k.id for k in s.contracts.values() if k.status == "Active"
           and 0 <= (k.end - today).days <= RENEWAL_WINDOW_DAYS and not k.renewal_opportunity_id]
    if due:
        findings.append(_finding("MON-REN-001", "FR-REN-001", "high",
                                 "Active contracts within 90 days of end with no renewal opportunity", due))
    lapsed = [k.id for k in s.contracts.values() if k.status == "Active" and k.end < today]
    if lapsed:
        findings.append(_finding("MON-REN-006", "FR-REN-006", "high",
                                 "Contracts past their end date still Active (daily job not running)", lapsed))
    unapproved = [q.id for q in s.quotes.values() if q.status == "Accepted"
                  and max((l.rep_discount_pct for l in q.lines), default=Decimal(0)) > AUTO_LIMIT
                  and q.approved_by in (None, "auto")]
    if unapproved:
        findings.append(_finding("MON-CPQ-003", "FR-CPQ-003", "critical",
                                 "Accepted quotes whose discount needed approval but had none", unapproved))
    short_notice = []
    for t in s.terminations.values():
        k = s.contracts[t.contract_id]
        if t.effective_date < min(t.requested_on + timedelta(days=k.notice_days), k.end):
            short_notice.append(t.id)
    if short_notice:
        findings.append(_finding("MON-TERM-002", "FR-TERM-002", "high", "Terminations inside the notice period", short_notice))
    orphans = [o.id for o in s.opportunities.values() if o.account_id not in s.accounts]
    orphans += [x.id for x in s.subscriptions.values() if x.contract_id not in s.contracts]
    if orphans:
        findings.append(_finding("MON-MIG-002", "FR-MIG-002", "critical", "Orphan records", orphans))
    no_csm = [a.id for a in s.accounts.values() if a.external_id and not a.csm]
    if no_csm:
        findings.append(_finding("MON-DQ-001", "FR-REN-001", "low",
                                 "Migrated accounts with no CSM (renewals fall back to account owner)", no_csm))

    arr = crm.contracts.total_arr()
    pipe = crm.opportunities.pipeline_summary()
    renewals_due = sum((crm.contracts.contract_arr(k.id) for k in s.contracts.values()
                        if k.status in ARR_STATUSES and 0 <= (k.end - today).days <= RENEWAL_WINDOW_DAYS), ZERO)
    kpis = {"arr": arr, "mrr": crm.contracts.mrr(arr), "open_pipeline": pipe["open_amount"],
            "expected_pipeline": pipe["expected_total"], "win_rate_pct": pipe["win_rate_pct"],
            "arr_renewing_next_90d": renewals_due, "churned_arr": crm.terminations.churn_summary()["total"],
            "active_contracts": sum(k.status == "Active" for k in s.contracts.values()),
            "audit_entries": len(crm.audit)}
    return {"date": today.isoformat(), "env": crm.env.name,
            "kpis": {k: (str(v) if isinstance(v, Decimal) else v) for k, v in kpis.items()},
            "findings": findings,
            "incidents": [f for f in findings if f["severity"] in INCIDENT_SEVERITIES],
            "checks_run": ["MON-REN-001", "MON-REN-006", "MON-CPQ-003", "MON-TERM-002", "MON-MIG-002", "MON-DQ-001"]}


def main() -> None:
    from simulation.legacy_data import LEGACY
    from simulation.personas import user
    from simulation.pipeline import GO_LIVE
    from simulation.scenarios import setup_territories, won_deal
    from simulation.testrun import ROOT

    prod = CRM("PROD")
    prod.clock.set(GO_LIVE)
    setup_territories(prod)
    prod.migration.run(user("grace"), LEGACY)
    prod.run_daily_jobs()             # cutover runbook step 6 (added by hot fix INC-001)
    won_deal(prod, "First Light Energy", [("CRM-ENT", 120, 12), ("IMPL", 1, 0)])
    report = check(prod)
    (ROOT / "production" / "monitor_report.json").write_text(json.dumps(report, indent=2))
    print(f"{report['env']} {report['date']}: {len(report['incidents'])} incident(s), "
          f"{len(report['findings'])} finding(s)")
    for k, v in report["kpis"].items():
        print(f"  {k:<24}{v}")


if __name__ == "__main__":
    main()
