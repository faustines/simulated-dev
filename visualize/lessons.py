"""Teaching notes attached to each pipeline step in the visualiser.

concept : the SDLC idea the step demonstrates
learn   : what to notice and why it matters
claude  : how Claude Code supports this step
try     : a prompt you can paste into Claude Code in this repo
"""

LESSONS = {
    "requirements": {
        "concept": "Requirements engineering",
        "learn": "Every behaviour starts as a numbered requirement with Given/When/Then acceptance criteria. "
                 "The ID is the thread that ties code, tests, dashboards and incidents together; without it "
                 "you cannot answer 'is this done?' or 'what broke?'.",
        "claude": "The functional sub-agent (.claude/agents/functional.md) writes FRs in a fixed template. "
                  "CLAUDE.md tells every session the ID convention, so Claude cites FR IDs in code and tests "
                  "automatically. Plan mode is useful here: ask Claude to propose requirements before writing anything.",
        "try": "Use the functional agent to add FR-CPQ-008: partner discounts of 5% for Partner-sourced deals. "
               "Show me the acceptance criteria before you write the file.",
    },
    "merge-req": {
        "concept": "Branching and source control",
        "learn": "Each environment is a branch. Development pulls the agreed requirements with a fast-forward "
                 "merge, so code is always built against a known version of the spec.",
        "claude": "Claude runs git for you and explains each command. Ask it to show `git log --graph --oneline --all` "
                  "and walk you through how the branches relate.",
        "try": "Show me the git graph of all branches and explain what a fast-forward merge is using this repo.",
    },
    "implement": {
        "concept": "Implementation and traceability",
        "learn": "Every function that fulfils a requirement says 'Implements: FR-…'. A script reads those markers to "
                 "prove every FR has code. Untraced code is a smell: who asked for it?",
        "claude": "The dev sub-agent reads the FR, finds the owning module, and writes code plus a unit test in one "
                  "change. /code-review checks the diff for bugs; /simplify tidies it. Hooks can run the unit tests "
                  "after every edit.",
        "try": "Use the dev agent to implement FR-CPQ-008 in crm/cpq.py with a unit test, then run /code-review.",
    },
    "tests-unit": {
        "concept": "Unit testing (base of the pyramid)",
        "learn": "Unit tests check one rule in isolation and run in milliseconds, so you run them constantly. "
                 "This suite found a real bug while it was being built: the title 'Director' contains the "
                 "letters 'cto' and was scored as C-level (FR-LEAD-003).",
        "claude": "Claude writes tests named after the FR they prove, runs pytest, reads failures and fixes the "
                  "cause rather than the assertion. CLAUDE.md forbids weakening a test to get green.",
        "try": "Run the unit tests for FR-LEAD-003 only and explain what each one proves.",
    },
    "smoke": {
        "concept": "Smoke test",
        "learn": "A quick end-to-end run on synthetic data answers one question: does the build basically work? "
                 "It is cheap insurance before handing the build to QA.",
        "claude": "Claude can run the scenario and narrate each audit entry so you see exactly what the code did.",
        "try": "Run the new_business_manager_approval scenario and walk me through each audit entry.",
    },
    "gate": {
        "concept": "Quality gates",
        "learn": "A gate is a written, checkable rule for leaving an environment. It turns 'I think it's ready' into "
                 "evidence. When a gate fails the build stops; you fix the cause, you do not move the gate.",
        "claude": "The orchestrator agent checks each gate and refuses to promote when it fails. A Stop hook or a "
                  "CI job (GitHub Actions with Claude Code) can enforce the same gate on every pull request.",
        "try": "Use the orchestrator agent to run a release and stop at the first failing gate.",
    },
    "promote": {
        "concept": "Environment promotion",
        "learn": "The same build moves DEV → QA → UAT → PROD, never skipping a stage (FR-MIG-001). Each environment "
                 "has different data: synthetic, masked copies, then real migrated data.",
        "claude": "Claude performs the fast-forward merge and writes the sign-off file. Pull requests between branches "
                  "give you a review point; Claude can open them and subscribe to CI results.",
        "try": "Promote testing to qa with a fast-forward merge and write environments/qa.json from the latest test run.",
    },
    "tests-sit": {
        "concept": "System integration testing (SIT)",
        "learn": "SIT checks modules working together: a quote acceptance must create a contract, subscriptions "
                 "and assets; a termination must close the open renewal. Bugs hide at the seams.",
        "claude": "The qa sub-agent writes SIT tests that cross module boundaries and keeps them in tests/sit.",
        "try": "Use the qa agent to add a SIT test proving an expansion is included in the next renewal quote.",
    },
    "tests-e2e": {
        "concept": "End-to-end testing",
        "learn": "E2E follows one customer through their whole life: lead, deal, contract, renewal or churn. "
                 "These are slower and fewer, but they catch broken journeys.",
        "claude": "Claude can turn a scenario description in plain English into an E2E test and the scenario code.",
        "try": "Write an E2E test for: customer expands mid-term, renews with 3% uplift, then terminates for M&A.",
    },
    "regression": {
        "concept": "Regression testing",
        "learn": "Every scenario is replayed on the promoted build, including the actions that must be refused. "
                 "A refusal that suddenly succeeds is a defect, and the scenario marks it as one.",
        "claude": "Claude can rerun the full regression after any change and summarise only what changed.",
        "try": "Run all scenarios and list any step whose outcome is 'defect'.",
    },
    "masked-copy": {
        "concept": "Test data management and privacy",
        "learn": "UAT needs realistic data, but testers must not see real customers' emails or phones. "
                 "Masking (FR-MIG-003) keeps the shape and removes the personal data.",
        "claude": "Claude can review migration code for PII leaks; the /security-review command checks pending "
                  "changes for security issues.",
        "try": "Run /security-review on crm/migration.py and tell me if any PII can reach QA or UAT.",
    },
    "persona": {
        "concept": "User acceptance testing with personas",
        "learn": "UAT asks 'does this solve my business problem?' in the user's own words. Each persona has checks "
                 "they care about; the release goes ahead only when all of them accept.",
        "claude": "Simulated personas let Claude rehearse UAT before real users do. Ask Claude to role-play a persona "
                  "and challenge the build from that seat.",
        "try": "Act as Fatima (Revenue Ops) and try to break the termination fee rules. Report what you find.",
    },
    "tests-uat": {
        "concept": "Automated acceptance tests",
        "learn": "The persona checks are also pytest tests, so acceptance can be re-proved on every release, "
                 "not just once.",
        "claude": "Claude keeps tests/uat in step with simulation/uat.py and names each test after its persona.",
        "try": "Add a UAT check for Victor: the pipeline summary's expected revenue matches amount × probability.",
    },
    "cutover": {
        "concept": "Data migration and reconciliation",
        "learn": "Go-live loads legacy data. Bad rows go to an error list, never silently dropped, and the "
                 "reconciliation proves counts and ARR match the source.",
        "claude": "The production agent runs the migration, reads the reconciliation and drafts the note to data owners.",
        "try": "Use the production agent to run the migration and explain each rejected legacy row.",
    },
    "idempotent": {
        "concept": "Idempotency",
        "learn": "Migrations get re-run (retries, partial failures). Keeping the legacy id as external_id makes the "
                 "second run insert nothing.",
        "claude": "Claude can design and test idempotent jobs and explain why the second run is safe.",
        "try": "Explain how FR-MIG-004 is implemented and show the second-run report.",
    },
    "go-live": {
        "concept": "Go-live",
        "learn": "Real users start working on live data. From here, every change follows the production change path.",
        "claude": "Scheduled tasks in Claude Code can run the monitor every morning and post the result.",
        "try": "Schedule a weekday task that runs python -m production.monitor and summarises any incidents.",
    },
    "monitor-1": {
        "concept": "Production monitoring",
        "learn": "The monitor checks live data against the business rules. Run #1 found contracts inside the renewal "
                 "window with no renewal opportunity: the code was right but the daily job never ran at cutover.",
        "claude": "The production agent reads the monitor report, maps each finding to its FR and opens an incident.",
        "try": "Use the production agent to run the monitor and explain each finding with its FR.",
    },
    "hotfix": {
        "concept": "Incident management and hot fixes",
        "learn": "Reproduce with a scenario, fix on a hotfix branch, add a regression test, merge to production, then "
                 "back-merge to every earlier branch so the next release does not undo the fix.",
        "claude": "Claude can branch, fix, test and back-merge in one session, and write the incident note in "
                  "production/hotfix_log.md.",
        "try": "Walk me through INC-001 in production/hotfix_log.md and show me which commit back-merges it.",
    },
    "monitor-2": {
        "concept": "Verification",
        "learn": "A fix is not done until the monitor that found the problem says it is gone.",
        "claude": "Claude reruns the check and compares before/after reports for you.",
        "try": "Compare monitor run #1 and #2 in simulation/run.json.",
    },
}


def lesson_for(key: str) -> dict:
    if key.startswith("persona-"):
        return LESSONS["persona"]
    return LESSONS.get(key, {})
