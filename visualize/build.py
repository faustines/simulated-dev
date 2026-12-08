"""Build visualize/index.html from simulation/run.json.

Run: python -m visualize.build          (re-runs the simulation first)
     python -m visualize.build --cached (uses the existing simulation/run.json)
"""
import json
import sys

from simulation.testrun import ROOT

from .lessons import lesson_for

LEARNING = [
    {"title": "How to use this page", "html": """
<ol>
<li>Press <b>▶ Play release</b> (or the space bar) to watch the build move from Requirements to Production. ← and → step through it.</li>
<li>Click any step. The right panel shows what happened, the requirements it touched, the tests, and the <b>audit trail</b>: every record the CRM changed, before → after.</li>
<li>Steps with scenarios (Smoke, Regression, each UAT persona, Go-live) can be opened to replay a customer's journey one action at a time. <i>Refused as designed</i> means a business rule correctly blocked the action.</li>
<li>The lifecycle strip at the top lights up the parts of the CRM (Lead … Termination) the selected step exercised.</li>
<li>Each step has an <b>SDLC concept</b>, a note on <b>how Claude Code helps</b>, and a prompt you can copy into Claude Code in this repo.</li>
</ol>"""},
    {"title": "Learn it in six sessions", "html": """
<ol>
<li><b>Read the spec.</b> Open <code>requirements/03-cpq.md</code>. Pick FR-CPQ-003 and find it in <code>crm/cpq.py</code> and in <code>tests/unit</code>. That chain is traceability.</li>
<li><b>Run the tests.</b> <code>python -m pytest -q</code>, then <code>python -m pytest -k FR_CPQ_003 -v</code>. Change 15 to 20 in <code>APPROVAL_THRESHOLDS</code> and watch which tests fail and why.</li>
<li><b>Follow one deal.</b> In this page open DEV → Smoke test and read every audit entry. Then run <code>python -m simulation.pipeline</code> yourself.</li>
<li><b>Be QA.</b> Open <code>qa/dashboard.html</code>. Delete one test, rebuild the dashboard, and watch coverage drop and the verdict flip to NO-GO.</li>
<li><b>Be a user.</b> Read <code>simulation/uat.py</code>. Ask Claude to role-play a persona and find a gap. Add the check.</li>
<li><b>Run production.</b> Read INC-001 in <code>production/hotfix_log.md</code>. Remove runbook step 6 from the pipeline and see Monitor run #2 fail.</li>
</ol>"""},
    {"title": "How Claude Code supports each SDLC stage", "html": """
<table><thead><tr><th>Stage</th><th>Claude Code feature</th><th>In this repo</th></tr></thead><tbody>
<tr><td>All</td><td><b>CLAUDE.md</b>: project memory loaded every session</td><td>Branch model, FR IDs, money rules, gates</td></tr>
<tr><td>All</td><td><b>Sub-agents</b> with their own prompt, tools and model</td><td><code>.claude/agents/</code>: orchestrator (opus), functional, dev, qa, production</td></tr>
<tr><td>Requirements</td><td><b>Plan mode</b>: Claude proposes before it edits</td><td>Ask for FR drafts and approve them first</td></tr>
<tr><td>Build</td><td><b>Edit + Bash tools</b>, <b>/code-review</b>, <b>/simplify</b></td><td>Implement an FR, run unit tests, review the diff</td></tr>
<tr><td>Test</td><td><b>Hooks</b> (e.g. run pytest after every edit), test-writing</td><td>Tests named after FRs feed the dashboard</td></tr>
<tr><td>Security</td><td><b>/security-review</b></td><td>Check migration masking for PII leaks</td></tr>
<tr><td>Promotion</td><td><b>Git + GitHub</b>: branches, PRs, CI result subscriptions</td><td>ff-merge testing → qa → uat → production</td></tr>
<tr><td>Parallel work</td><td><b>Worktrees</b> / multiple sessions</td><td>A hot fix while a feature is in QA</td></tr>
<tr><td>Operations</td><td><b>Scheduled tasks</b> and <b>MCP connectors</b></td><td>Run the monitor daily; post results to chat or docs</td></tr>
</tbody></table>"""},
    {"title": "Click through the CRM itself", "html": """
<p>Open <code>prototype/index.html</code>. It runs the project's real <code>crm/</code> Python package in your browser, so you can do by hand what the scenarios here did automatically:</p>
<ol><li>As Maya, create a lead (try the same email twice).</li><li>As Raj, qualify, convert, and build a quote with a 20% discount. Try to approve it yourself.</li>
<li>Switch to Elena to approve, then accept the quote.</li><li>Move the clock forward and press <b>Run daily jobs</b> to create the renewal.</li>
<li>As Sam, renew or terminate; as Grace, run the migration.</li></ol>
<p>The Activity panel shows each audit entry, or the requirement that refused the action.</p>"""},
    {"title": "Glossary", "html": """
<ul>
<li><b>FR</b>: functional requirement, e.g. FR-REN-001.</li>
<li><b>Unit / SIT / E2E / UAT</b>: one rule / modules together / one customer's whole life / business users accept it.</li>
<li><b>Gate</b>: a written, checkable condition to leave an environment.</li>
<li><b>Fast-forward merge</b>: moving a branch pointer forward with no new merge commit, so every environment runs the identical commit.</li>
<li><b>CPQ</b>: Configure, Price, Quote: catalog, tiers, bundles, discounts and approvals.</li>
<li><b>ARR / ACV / TCV</b>: annual recurring revenue / annual contract value / total contract value.</li>
<li><b>Idempotent</b>: running it twice has the same effect as running it once.</li>
<li><b>Back-merge</b>: merging a production hot fix into earlier branches so it is not lost.</li>
</ul>"""},
    {"title": "Break it on purpose (best way to learn)", "html": """
<ul>
<li>Set <code>RENEWAL_WINDOW_DAYS = 60</code> in <code>crm/renewals.py</code>. Which tests fail, and which persona rejects UAT?</li>
<li>Remove <code>require(actor, ...)</code> from <code>QuoteService.approve</code>. Which scenario step turns into a <i>Defect</i>?</li>
<li>Add a legacy subscription with product code <code>CRM-PRO</code> and amount <code>abc</code>. Does migration still reconcile?</li>
<li>Ask Claude: <code>use the orchestrator agent to add multi-currency quotes as release 1.1</code> and watch it delegate to each agent.</li>
</ul>"""},
]


def build(cached: bool = False) -> str:
    path = ROOT / "simulation" / "run.json"
    if not cached or not path.exists():
        from simulation.pipeline import main as run_pipeline
        run_pipeline()
    run = json.loads(path.read_text())
    for step in run["steps"]:
        step["lesson"] = lesson_for(step["key"])
    run["learning"] = LEARNING
    payload = json.dumps(run).replace("</", "<\\/")
    html = (ROOT / "visualize" / "template.html").read_text().replace("/*__DATA__*/null", payload)
    out = ROOT / "visualize" / "index.html"
    out.write_text(html)
    return str(out.relative_to(ROOT))


if __name__ == "__main__":
    print("Wrote", build(cached="--cached" in sys.argv))
