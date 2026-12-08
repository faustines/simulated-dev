# CLAUDE.md — Simulated CRM SDLC

This repository is a **teaching sandbox**. It simulates building a CRM that covers the full
revenue lifecycle and moving it through a real-world SDLC:

```
Lead ──► Opportunity ──► Quote (CPQ) ──► Contract / Subscription ──► Renewal ──► Termination
```

Everything is plain Python 3.11+ (standard library only for the app; `pytest` for tests).
No external services, no databases: an in-memory store stands in for the CRM so every
step can be re-run, inspected and visualised.

---

## 1. Branch model (environments)

Each branch is one stage of the pipeline. Work moves **left to right only** and
nothing is committed directly to a later branch except a production hot fix (see §6).

| Branch         | Owner agent   | Holds                                                     | Gate to advance                         |
|----------------|---------------|-----------------------------------------------------------|-----------------------------------------|
| `requirements` | functional    | `requirements/` functional requirements (FR-*)            | Every FR has ID, acceptance criteria    |
| `development`  | dev           | `crm/`, `simulation/` Python code meeting the FRs         | Unit tests pass, every FR mapped to code|
| `testing`      | qa            | `tests/` (unit, SIT, E2E, UAT), `qa/` dashboard           | All suites green, coverage of every FR  |
| `qa`           | qa            | Promoted build, QA sign-off in `environments/qa.json`     | SIT + E2E green on promoted build       |
| `uat`          | qa (personas) | Promoted build, UAT sign-off in `environments/uat.json`   | Every persona scenario accepted         |
| `production`   | production    | Live build, `production/` monitoring, migration, hot fixes| Monitoring clean, migration reconciled  |
| `visualize`    | orchestrator  | `visualize/` interactive pipeline diagram + learning path | Diagram rebuilt from the latest run     |

Promote with a fast-forward merge of the previous branch (`git merge --ff-only`), then add
the sign-off file for the new environment. Never skip a stage.

## 2. Repository layout

```
requirements/      FR documents, one file per lifecycle area + traceability matrix
crm/               The CRM application (domain model + services)
simulation/        Personas, scenarios and the environment-promotion simulator
tests/unit|sit|e2e|uat   Test pyramid; tests are tagged with the FR IDs they prove
qa/                QA dashboard generator + generated dashboard.html
production/        Live-data monitor, migration reconciliation, hot-fix log, runbook
environments/      Per-environment config + sign-off records
visualize/         Interactive diagram builder + LEARNING_PATH.md
prototype/         Clickable CRM prototype: runs crm/ in the browser (Pyodide) via bridge.py
.claude/agents/    Sub-agent definitions (orchestrator, functional, dev, qa, production)
```

## 3. Commands

```bash
python -m pytest                          # all suites
python -m pytest tests/unit -q            # one level of the pyramid
python -m pytest -k FR_CPQ_003            # tests that prove one requirement
python -m simulation.pipeline             # run the dev→qa→uat→prod simulation, writes simulation/run.json
python -m qa.build_dashboard              # runs tests, writes qa/dashboard.html
python -m production.monitor              # scans simulated live data, writes production/monitor_report.json
python -m visualize.build                 # writes visualize/index.html from the latest run
python -m prototype.build                 # writes prototype/index.html (embeds crm/ for the browser)
```

## 4. Conventions

- **Requirement IDs** look like `FR-<AREA>-<NNN>` (areas: LEAD, OPP, CPQ, QUOTE, CON, REN, TERM, AUD, MIG).
  Code that implements a requirement cites it in its docstring: `Implements: FR-CPQ-003`.
  Tests cite it in their name: `test_FR_CPQ_003_discount_over_15_needs_manager_approval`.
- Money is `decimal.Decimal`, rounded half-up to 2 places through `crm.money.money()`. Never `float`.
- Dates are `datetime.date`; the simulation uses a fixed clock (`crm.clock`) so runs are repeatable.
- Every state change writes an entry to the audit log (`crm.audit`), because the visualiser and the
  production monitor both read it.
- Keep the app dependency-free. Tests may use `pytest` only.
- A change to behaviour starts with a change to a requirement. If you are changing code and no
  FR covers it, stop and ask the functional agent (or the user) first.

## 5. Agents

Sub-agents live in `.claude/agents/`. The **orchestrator** drives the others; you can also call
any of them directly ("use the qa agent to …").

| Agent          | Model  | Role                                                              |
|----------------|--------|-------------------------------------------------------------------|
| orchestrator   | opus   | Plans a release, delegates, enforces stage gates, promotes branches |
| functional     | sonnet | Writes and versions FRs on `requirements`                          |
| dev            | sonnet | Implements FRs in Python on `development`                          |
| qa             | sonnet | Unit / SIT / E2E / UAT (personas), dashboard on `testing`          |
| production     | sonnet | Monitors live data, runs migration reconciliation, ships hot fixes |

## 6. Hot-fix path

1. Production agent reproduces the issue with a simulated scenario and logs it in `production/hotfix_log.md`.
2. Branch `hotfix/<ID>` from `production`, fix, add a regression test.
3. Merge to `production`, then **back-merge** the hot fix into `uat`, `qa`, `testing`, `development`
   so later releases do not regress it. The functional agent updates the FR if behaviour changed.

## 7. Definition of done for a release

- Traceability matrix (`requirements/traceability.md`) has code + test for every FR.
- `python -m pytest` green, `qa/dashboard.html` regenerated.
- `simulation/run.json` regenerated, `visualize/index.html` and `prototype/index.html` rebuilt.
- Sign-off files in `environments/` updated with date, approver persona and test counts.
