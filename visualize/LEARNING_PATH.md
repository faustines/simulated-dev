# Learning path: the SDLC and Claude Code, using this CRM

Open `visualize/index.html` in a browser alongside this guide. Each module points at a step in the
diagram, the files behind it, and a prompt to try in Claude Code.

## Module 1: Requirements and traceability (Requirements column)
- **Read:** `requirements/README.md`, then `requirements/03-cpq.md`.
- **Follow one thread:** FR-CPQ-003 → `crm/cpq.py` (`required_approver`) → `tests/unit/test_opportunities_cpq.py`
  (`test_FR_CPQ_003_*`) → `requirements/traceability.md` → the QA dashboard row.
- **Why it matters:** an ID that appears in spec, code, tests and incidents lets you answer "is it done?"
  and "what broke?" in seconds.
- **Claude Code:** `CLAUDE.md` teaches every session the conventions. The `functional` sub-agent writes FRs.
  Use plan mode (Shift+Tab) to review a draft before anything is written.
- **Try:** `Use the functional agent to draft FR-CPQ-008 (partner discount). Don't write files yet.`

## Module 2: Build and unit test (Development column)
- **Run:** `python -m pytest tests/unit -q`, then `python -m pytest -k FR_LEAD_003 -v`.
- **Real bug caught during the build:** the title "Director" contains the letters "cto" and was scored
  as C-level. A unit test written from the requirement's example caught it before commit; see the
  whole-word comment in `score_lead` (`crm/leads.py`) and the message of commit `0790ff2`.
- **Claude Code:** the `dev` sub-agent; `/code-review` on the diff; `/simplify` for cleanup; a
  PostToolUse **hook** can run unit tests after every edit (ask Claude to set one up with `/update-config`).
- **Try:** `Use the dev agent to implement FR-CPQ-008 with a unit test, then run /code-review.`

## Module 3: The test pyramid (QA column)
| Level | Folder | Count | Question it answers |
|---|---|---|---|
| Unit | `tests/unit` | 71 | Is each rule right? |
| SIT | `tests/sit` | 10 | Do modules work together? |
| E2E | `tests/e2e` | 14 | Does a customer's whole journey work? |
| UAT | `tests/uat` | 9 | Would the business accept it? |
- **Run:** `python -m qa.build_dashboard`, open `qa/dashboard.html`.
- **Experiment:** delete one test, rebuild, watch coverage drop and the verdict turn NO-GO.
- **Claude Code:** the `qa` sub-agent writes tests named after FRs and never weakens an assertion.

## Module 4: UAT with personas (UAT column)
- **Read:** `simulation/personas.py` and `simulation/uat.py`; each persona has business-language checks.
- **Data:** UAT runs on a **masked** copy of legacy data (FR-MIG-003). Open "Load masked copy" in the diagram.
- **Claude Code:** ask Claude to role-play a persona and try to break the build from their seat.
- **Try:** `Act as Sam (CSM). Find a renewal situation the current rules handle badly.`

## Module 5: Cutover, monitoring and hot fixes (Production column)
- **Read:** `production/runbook.md`, `production/hotfix_log.md` (INC-001).
- **Key lesson:** the code was correct and fully tested, but the release *process* missed a step (the daily
  job at cutover). Monitoring found it; a hot fix and a regression test closed it.
- **Hot-fix flow:** `hotfix/INC-001` from `production` → fix + test → merge to `production` → back-merge to
  `uat`, `qa`, `testing`, `development`.
- **Claude Code:** the `production` sub-agent; **scheduled tasks** to run `python -m production.monitor`
  daily; **MCP connectors** to post results where your team works.

## Module 6: Orchestration (whole diagram)
- **Read:** `.claude/agents/orchestrator.md`. It runs on `opus` and delegates to the other four agents.
- **Try:** `Use the orchestrator agent to deliver release 1.1: multi-currency quotes (USD, EUR, GBP).`
  Watch it go requirements → dev → qa → promote, stopping at any failing gate.

## Map: SDLC stage → Claude Code feature
| SDLC stage | Claude Code feature |
|---|---|
| Project rules | `CLAUDE.md` |
| Specialist roles | Sub-agents in `.claude/agents/*.md` (model, tools, prompt) |
| Design before build | Plan mode |
| Code review | `/code-review`, `/simplify` |
| Security | `/security-review` |
| Automatic checks | Hooks in `.claude/settings.json` |
| Branches and PRs | Git + GitHub (`gh`), PR activity subscriptions for CI results |
| Parallel streams | Git worktrees, multiple sessions |
| Operations | Scheduled tasks, MCP connectors |

## Module 7: Click through what the Python built (`prototype/index.html`)
- The prototype runs the real `crm/` package in your browser with Pyodide, through `prototype/bridge.py`.
  Every button calls the same service methods the tests call, so every refusal is a real rule with its FR ID.
- Follow the **Guided path** on its Home page. Switch personas in "Acting as" to feel the role rules
  (FR-AUD-002), and use the clock buttons + **Run daily jobs** to reach renewals and terminations.
- Open the **Audit log** afterwards: it is the same log the visualiser replays.
- **Try:** `Use the dev agent to change the renewal window to 60 days, rebuild the prototype, and show me what changes.`

## Suggested order
0. Click through the prototype's Guided path (20 minutes): this is the CRM the rest of the course builds.
1. Press ▶ Play in the diagram once, end to end (5 minutes).
2. Modules 1–2 with the code open (1 hour).
3. Module 3: break and fix a test (30 minutes).
4. Modules 4–5: read INC-001 and replay it in the diagram (30 minutes).
5. Module 6: run a small release with the orchestrator (1 hour).
