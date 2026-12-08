# Hot-fix log

| ID | Date | Severity | FR | Status |
|----|------|----------|----|--------|
| INC-001 | 2026-03-02 | high | FR-REN-001, FR-REN-006 | Fixed |

## INC-001 — Migrated contracts had no renewal opportunities

**Symptom.** First production monitor run after cutover reported `MON-REN-001`: two Active contracts
(legacy CT-1002 and CT-1004) end within 90 days and have no renewal opportunity. Renewals team would
have missed 61,000.00 of ARR.

**Reproduce.** `simulation/pipeline.py` PROD stage, step "Monitor run #1" (migrate legacy data, do not
run the daily job, run the monitor).

**Root cause.** The renewal opportunity is created by the daily job (FR-REN-001). The cutover runbook
migrated contracts but never ran or scheduled the job, so contracts already inside the 90-day window
were never picked up. The code was correct; the release process was not.

**Fix.** `hotfix/INC-001`:
- Runbook step 6: run `crm.run_daily_jobs()` immediately after migration.
- Regression test `tests/e2e/test_lifecycle.py::test_FR_REN_001_cutover_runs_daily_job`.
- Back-merged to `uat`, `qa`, `testing`, `development`.

**Verification.** Monitor run #2: 0 incidents.

**Lesson.** A requirement can be fully implemented and tested and still fail in production if the
operational step that triggers it is missing. Add cutover steps to the definition of done.
