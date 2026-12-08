# Production runbook — Simulated CRM

Owner: **production** agent · Branch: `production`

## Cutover (UAT → PROD)
1. Confirm `environments/uat.json` decision is `GO` and the build commit matches `uat` HEAD.
2. `git checkout production && git merge --ff-only uat`
3. Freeze the legacy CRM (read-only) and take the extract (`simulation/legacy_data.py` in this simulation).
4. Run the migration as an Admin (FR-MIG-002) — **unmasked** in PROD (FR-MIG-003).
5. Check the reconciliation: `balanced` must be `true`. Send rejected rows to the data owners; they are not loaded.
6. **Run the daily job once** (`crm.run_daily_jobs()`) so migrated contracts get renewal opportunities
   and lapsed contracts are expired/auto-renewed. *(Added after INC-001.)*
7. Re-run the migration: it must insert 0 records (FR-MIG-004).
8. `python -m production.monitor` — zero incidents before opening to users.

## Daily
- Daily job: terminations first, then renewals (`CRM.run_daily_jobs`).
- `python -m production.monitor` and review `production/monitor_report.json`.

## Severity
| Severity | Example | Response |
|---|---|---|
| critical | Quote accepted without required approval; orphan records | Page on-call, hot fix same day |
| high | Renewal not created 90 days out; contract past end still Active | Hot fix within 24h |
| low | Data quality (missing CSM) | Backlog ticket to the functional agent |

## Hot-fix path
See `CLAUDE.md` §6 and `production/hotfix_log.md`.
