"""Simulate one release moving REQ → DEV → QA → UAT → PROD and write simulation/run.json.

Every step records what happened (tests, data, audit entries, gate decisions) so the
visualiser can replay it. Run with ``python -m simulation.pipeline``.
"""
import json
import subprocess
from datetime import date
from pathlib import Path

from crm.app import CRM
from crm.environments import ENVIRONMENTS, can_promote

from . import scenarios as S
from .legacy_data import LEGACY
from .personas import PERSONAS, user
from .testrun import ROOT, all_requirements, implemented_requirements, run_level

GO_LIVE = date(2026, 3, 2)
MAX_AUDIT = 30
MAX_SCENARIO_AUDIT = 200   # walkthroughs rebuild record state from the full trail


def _git_head() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True).stdout.strip() or "n/a"
    except OSError:
        return "n/a"


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (int, float, bool, type(None), str)):
        return o
    return str(o)


class Run:
    def __init__(self):
        self.steps: list[dict] = []
        self.gates: dict[str, bool] = {}

    def add(self, env: str, key: str, title: str, agent: str, status: str, summary: str,
            frs=(), details=None, audit=(), scenarios=(), git: str = "", tests=None) -> dict:
        step = {"id": f"{env.lower()}-{len([s for s in self.steps if s['env'] == env]) + 1:02d}",
                "env": env, "key": key, "title": title, "agent": agent, "status": status,
                "summary": summary, "frs": sorted(set(frs)), "details": _jsonable(details or {}),
                "audit": _jsonable([a.as_dict() if hasattr(a, "as_dict") else a for a in audit][:MAX_AUDIT]),
                "scenarios": _jsonable(list(scenarios)), "git": git, "tests": _jsonable(tests)}
        self.steps.append(step)
        return step


def _test_step(run: Run, env: str, level: str, agent: str) -> dict:
    r = run_level(level)
    if not r["available"]:
        return run.add(env, f"tests-{level}", f"{level.upper()} tests", agent, "pending",
                       f"No tests in tests/{level} yet: QA adds them on the testing branch.",
                       git=f"python -m pytest tests/{level}")
    status = "pass" if r["failed"] == 0 else "fail"
    frs = sorted({fr for t in r["tests"] for fr in t["frs"]})
    return run.add(env, f"tests-{level}", f"{level.upper()} tests: {r['passed']}/{r['total']} passed", agent,
                   status, f"{r['passed']} passed, {r['failed']} failed, {r['skipped']} skipped; "
                   f"proves {len(frs)} requirements.", frs=frs, tests=r,
                   git=f"python -m pytest tests/{level} -q")


def _scenario_payload(result: dict) -> dict:
    for s in result["steps"]:
        s["audit"] = s["audit"][:MAX_SCENARIO_AUDIT]
    return {k: v for k, v in result.items() if k != "crm"}


def _promote(run: Run, src: str, dst: str, src_branch: str) -> bool:
    ok, why = can_promote(src, dst, run.gates.get(src, False))
    dst_branch = ENVIRONMENTS[dst].branch
    run.add(dst, "promote", f"Promote {src} → {dst}", "orchestrator", "pass" if ok else "fail",
            f"Fast-forward {src_branch} into {dst_branch}." if ok else f"Blocked: {why}",
            frs=["FR-MIG-001"], details={"from": src, "to": dst, "rule": why, "commit": _git_head(),
                                         "data_source": ENVIRONMENTS[dst].data_source,
                                         "mask_pii": ENVIRONMENTS[dst].mask_pii},
            git=f"git checkout {dst_branch} && git merge --ff-only {src_branch}")
    return ok


def build_run() -> dict:
    run = Run()
    reqs = all_requirements()
    impl = implemented_requirements()

    # ---------------------------------------------------------------- REQ
    by_area: dict[str, int] = {}
    for fr in reqs:
        area = fr.split("-")[1]
        by_area[area] = by_area.get(area, 0) + 1
    run.add("REQ", "requirements", f"Baseline {len(reqs)} functional requirements", "functional", "pass",
            "Functional agent writes FRs with Given/When/Then acceptance criteria, one file per lifecycle area.",
            frs=list(reqs), details={"by_area": by_area, "files": sorted(p.name for p in (ROOT / "requirements").glob("*.md"))},
            git="git checkout requirements && git commit -m 'req: baseline v1.0'")
    run.gates["REQ"] = bool(reqs)

    # ---------------------------------------------------------------- DEV
    run.add("DEV", "merge-req", "Pull requirements into development", "dev", "pass",
            "Dev starts from the agreed requirements, never from memory.",
            git="git checkout development && git merge --ff-only requirements")
    missing = sorted(set(reqs) - set(impl))
    run.add("DEV", "implement", f"Implement {len(set(reqs) & set(impl))}/{len(reqs)} FRs in crm/", "dev",
            "pass" if not missing else "warn",
            "Each function that fulfils a requirement cites it in its docstring (Implements: FR-…).",
            frs=list(impl), details={"modules": {fr: impl[fr] for fr in sorted(impl)}, "not_cited": missing},
            git="git commit -m 'feat: implement baseline FRs'")
    unit = _test_step(run, "DEV", "unit", "dev")
    smoke = S.run("new_business_manager_approval", "DEV")
    run.add("DEV", "smoke", "Smoke test: one deal end to end on synthetic data", "dev",
            "pass" if smoke["passed"] else "fail", smoke["doc"],
            frs=[f for s in smoke["steps"] for f in s["frs"]], scenarios=[_scenario_payload(smoke)],
            git="python -m simulation.scenarios")
    run.gates["DEV"] = unit["status"] == "pass" and not missing and smoke["passed"]
    run.add("DEV", "gate", "DEV gate", "orchestrator", "pass" if run.gates["DEV"] else "fail",
            ENVIRONMENTS["DEV"].gate, details={"unit": unit["status"], "uncited_frs": missing})

    # ---------------------------------------------------------------- QA
    _promote(run, "DEV", "QA", "testing")
    sit = _test_step(run, "QA", "sit", "qa")
    e2e = _test_step(run, "QA", "e2e", "qa")
    results = [S.run(name, "QA") for name in S.SCENARIOS]
    run.add("QA", "regression", f"Scenario regression: {sum(r['passed'] for r in results)}/{len(results)} passed",
            "qa", "pass" if all(r["passed"] for r in results) else "fail",
            "Every lifecycle scenario replayed on the promoted build, including the refusals a rule must make.",
            frs=[f for r in results for s in r["steps"] for f in s["frs"]],
            scenarios=[_scenario_payload(r) for r in results])
    tested = {fr for lvl in (unit, sit, e2e) for t in ((lvl.get("tests") or {}).get("tests") or []) for fr in t["frs"]}
    coverage = round(len(tested & set(reqs)) / len(reqs) * 100, 1) if reqs else 0
    run.gates["QA"] = all(s["status"] == "pass" for s in (sit, e2e)) and all(r["passed"] for r in results)
    run.add("QA", "gate", f"QA sign-off (FR coverage {coverage}%)", "qa", "pass" if run.gates["QA"] else "fail",
            ENVIRONMENTS["QA"].gate, details={"coverage_pct": coverage,
                                              "untested": sorted(set(reqs) - tested)},
            git="python -m qa.build_dashboard && git add environments/qa.json")

    # ---------------------------------------------------------------- UAT
    if _promote(run, "QA", "UAT", "qa"):
        uat_crm = CRM("UAT", )
        uat_crm.clock.set(GO_LIVE)
        report = uat_crm.migration.run(user("grace"), LEGACY, mask_pii=True)
        sample = [{"id": c.id, "email": c.email, "phone": c.phone} for c in list(uat_crm.store.contacts.values())[:3]]
        run.add("UAT", "masked-copy", "Load masked copy of legacy data", "production",
                "pass" if report["balanced"] else "fail",
                "UAT gets realistic data shapes without real personal data.",
                frs=["FR-MIG-002", "FR-MIG-003"], details={"reconciliation": report, "masked_sample": sample},
                audit=uat_crm.audit.filter(fr="FR-MIG-003"))
        try:
            from . import uat as uat_scripts
        except ImportError:
            uat_scripts = None
        if uat_scripts is None:
            run.add("UAT", "personas", "Persona acceptance", "qa", "pending",
                    "UAT scripts arrive with the testing branch (simulation/uat.py).")
            run.gates["UAT"] = False
        else:
            verdicts = []
            for key, persona in PERSONAS.items():
                v = uat_scripts.accept(key)
                if v is None:
                    continue
                verdicts.append(v["accepted"])
                run.add("UAT", f"persona-{key}", f"{persona.name} ({persona.title}): "
                        f"{'accepted' if v['accepted'] else 'REJECTED'}", "qa",
                        "pass" if v["accepted"] else "fail", persona.goal, frs=v["frs"],
                        details={"checks": v["checks"], "role": persona.role},
                        scenarios=[_scenario_payload(r) for r in v["scenarios"]])
            uat_tests = _test_step(run, "UAT", "uat", "qa")
            run.gates["UAT"] = all(verdicts) and uat_tests["status"] == "pass"
        run.add("UAT", "gate", "UAT sign-off", "qa", "pass" if run.gates["UAT"] else "fail",
                ENVIRONMENTS["UAT"].gate, git="git add environments/uat.json")

    # ---------------------------------------------------------------- PROD
    if _promote(run, "UAT", "PROD", "uat"):
        prod = CRM("PROD")
        prod.clock.set(GO_LIVE)
        S.setup_territories(prod)
        report = prod.migration.run(user("grace"), LEGACY, mask_pii=False)
        run.add("PROD", "cutover", f"Cutover: migrate legacy data ({'reconciled' if report['balanced'] else 'NOT reconciled'})",
                "production", "pass" if report["balanced"] else "fail",
                f"{len(report['errors'])} legacy rows rejected to the error list for data owners to fix.",
                frs=["FR-MIG-002"], details={"reconciliation": report},
                audit=prod.audit.filter(fr="FR-MIG-002"))
        again = prod.migration.run(user("grace"), LEGACY)
        inserted = sum(e["inserted"] for e in again["entities"].values())
        run.add("PROD", "idempotent", "Re-run migration: idempotency check", "production",
                "pass" if inserted == 0 else "fail",
                f"Second run inserted {inserted} records; everything else was skipped by external id.",
                frs=["FR-MIG-004"], details={"second_run": again["entities"]})
        rec = S.Recorder(prod)
        S.won_deal(prod, "First Light Energy", [("CRM-ENT", 120, 12), ("IMPL", 1, 0)])
        rec.step("First deal closed in production", "Raj Patel", ["FR-QUOTE-005", "FR-CON-001"])
        run.add("PROD", "go-live", "Go-live: first deals booked", "production", "pass",
                "Real users start working; the monitor watches the live data.",
                scenarios=[{"name": "go_live", "doc": "First new-business deal on live data", "steps": rec.steps,
                            "passed": True, "env": "PROD", "result": {}}])
        try:
            from production import monitor
        except ImportError:
            monitor = None
        if monitor is None:
            run.add("PROD", "monitor", "Production monitor", "production", "pending",
                    "The monitor arrives with the production branch.")
            run.gates["PROD"] = report["balanced"]
        else:
            first = monitor.check(prod)
            run.add("PROD", "monitor-1", f"Monitor run #1: {len(first['findings'])} finding(s)", "production",
                    "fail" if first["incidents"] else "pass",
                    "Live checks against business rules and migration integrity.",
                    frs=[f["fr"] for f in first["findings"]], details=first)
            if first["incidents"]:
                before = len(prod.audit)
                jobs = prod.run_daily_jobs()
                run.add("PROD", "hotfix", "Hot fix INC-001: schedule the daily renewal/termination job",
                        "production", "pass",
                        "Migrated contracts never got renewal opportunities because the daily job was not "
                        "scheduled at cutover. Fix: add the job to the cutover runbook, run it, add a regression test.",
                        frs=["FR-REN-001", "FR-REN-006"], details={"job_result": jobs, "incident": "INC-001",
                        "regression_test": "tests/e2e/test_lifecycle.py::test_FR_REN_001_cutover_runs_daily_job"},
                        audit=prod.audit.filter(since_seq=before),
                        git="git checkout -b hotfix/INC-001 production && … && git checkout production && "
                            "git merge hotfix/INC-001 && git checkout development && git merge production")
            second = monitor.check(prod)
            run.add("PROD", "monitor-2", f"Monitor run #2: {len(second['incidents'])} incident(s)", "production",
                    "pass" if not second["incidents"] else "fail", "Re-check after the hot fix.", details=second)
            run.gates["PROD"] = report["balanced"] and not second["incidents"]
        run.add("PROD", "gate", "Production steady state", "orchestrator",
                "pass" if run.gates["PROD"] else "fail", ENVIRONMENTS["PROD"].gate)

    return {"generated_for": GO_LIVE.isoformat(), "commit": _git_head(),
            "environments": {k: {"branch": v.branch, "data": v.data_source, "mask_pii": v.mask_pii, "gate": v.gate}
                             for k, v in ENVIRONMENTS.items()},
            "gates": run.gates, "requirements": reqs, "steps": run.steps,
            "personas": {p.name: {"key": k, "title": p.title, "role": p.role, "goal": p.goal}
                         for k, p in PERSONAS.items()}}


def main() -> None:
    data = build_run()
    out = ROOT / "simulation" / "run.json"
    out.write_text(json.dumps(data, indent=1))
    for s in data["steps"]:
        print(f"{s['env']:<5} {s['status']:<8} {s['title']}")
    print(f"\nGates: {data['gates']}\nWrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
