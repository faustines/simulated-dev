# simulated-dev

A simulated CRM development project in Python that walks one release through a full SDLC:
**requirements → development → testing/QA → UAT → production**, covering the revenue lifecycle
**Lead → Opportunity → Quote (CPQ) → Contract → Renewal → Termination**.

Start with [`CLAUDE.md`](CLAUDE.md) (rules and branch model), then open
[`visualize/index.html`](visualize/index.html) and follow [`visualize/LEARNING_PATH.md`](visualize/LEARNING_PATH.md).

| Branch | What it adds |
|---|---|
| `requirements` | `CLAUDE.md`, agents, 46 functional requirements |
| `development` | `crm/` Python app, `simulation/`, unit tests |
| `testing` | SIT / E2E / UAT tests, QA dashboard, traceability |
| `qa` | QA sign-off (`environments/qa.json`) |
| `uat` | Persona sign-off (`environments/uat.json`) |
| `production` | Monitor, runbook, INC-001 hot fix, `environments/prod.json` |
| `visualize` | Interactive pipeline diagram, learning path and clickable CRM prototype (`prototype/`) |

```bash
python -m pytest -q                 # 104 tests
python -m simulation.pipeline       # replay the release
python -m qa.build_dashboard        # qa/dashboard.html
python -m production.monitor        # production/monitor_report.json
python -m visualize.build           # visualize/index.html
python -m prototype.build           # prototype/index.html (open in a browser; needs internet for Pyodide)
```
