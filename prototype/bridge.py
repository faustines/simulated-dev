"""Bridge between the clickable prototype (prototype/index.html) and the real ``crm`` package.

The page runs this file in the browser with Pyodide. Every button calls ``act(name, args, persona)``,
which calls the same service methods the tests use, so the prototype enforces exactly the rules
in ``requirements/``. Errors come back with the FR that refused the action.
"""
import json
from dataclasses import asdict, is_dataclass
from datetime import date, timedelta
from decimal import Decimal

from crm import cpq
from crm.app import CRM
from crm.errors import CRMError
from crm.opportunities import LOSS_REASONS, STAGES, expected_revenue
from crm.leads import DISQUALIFY_REASONS, REGIONS, SOURCES
from crm.renewals import churn_risk
from crm.terminations import REASONS as TERM_REASONS
from simulation import scenarios as S
from simulation.legacy_data import LEGACY
from simulation.personas import PERSONAS, user

START = date(2026, 1, 5)
_crm: CRM | None = None


def _plain(o):
    if is_dataclass(o):
        return {k: _plain(v) for k, v in asdict(o).items()}
    if isinstance(o, dict):
        return {str(k): _plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [_plain(v) for v in o]
    if isinstance(o, (Decimal, date)):
        return str(o)
    return o


def reset(scenario: str = "") -> str:
    """Fresh CRM. With a scenario name, replay that scenario into it first."""
    global _crm
    _crm = CRM("DEV")
    _crm.clock.set(START)
    S.setup_territories(_crm)
    if scenario:
        S.SCENARIOS[scenario](_crm, S.Recorder(_crm))
    return state()


def _d(v):
    return date.fromisoformat(v) if isinstance(v, str) and v else v


def _actions(crm: CRM, who) -> dict:
    L, O, Q, K, R, T = crm.leads, crm.opportunities, crm.quotes, crm.contracts, crm.renewals, crm.terminations
    return {
        "create_lead": lambda a: L.create(who, **{**a, "employees": int(a.get("employees") or 0),
                                                 "has_budget": bool(a.get("has_budget"))}),
        "lead_status": lambda a: L.set_status(who, a["id"], a["status"], a.get("reason") or None),
        "convert": lambda a: L.convert(who, a["id"]),
        "set_amount": lambda a: O.set_amount(who, a["id"], a["amount"]),
        "advance": lambda a: O.advance(who, a["id"], a["stage"]),
        "close_lost": lambda a: O.close_lost(who, a["id"], a["reason"]),
        "create_quote": lambda a: Q.create(who, a["opp"], int(a.get("term") or 12), bool(a.get("auto_renew"))),
        "add_line": lambda a: Q.add_line(who, a["quote"], a["sku"], int(a["qty"]), a.get("discount") or 0),
        "set_discount": lambda a: Q.set_discount(who, a["quote"], int(a["line"]), a["discount"]),
        "submit": lambda a: Q.submit(who, a["quote"]),
        "approve": lambda a: Q.approve(who, a["quote"]),
        "reject": lambda a: Q.reject(who, a["quote"], a.get("comment") or "Rejected"),
        "accept": lambda a: Q.accept(who, a["quote"], _d(a.get("start")) or None),
        "expansion": lambda a: K.add_expansion(who, a["contract"], a["sku"], int(a["qty"]), _d(a.get("start")) or None),
        "renewal_quote": lambda a: R.create_renewal_quote(who, a["opp"], a.get("uplift") or 5),
        "terminate": lambda a: T.request(who, a["contract"], a["reason"], _d(a["date"])),
        "withdraw": lambda a: T.withdraw(who, a["id"], a.get("note") or "Saved by CSM"),
        "advance_clock": lambda a: crm.clock.advance(int(a["days"])),
        "daily_jobs": lambda a: crm.run_daily_jobs(),
        "migrate": lambda a: crm.migration.run(who, LEGACY, mask_pii=bool(a.get("mask"))),
        "set_health": lambda a: _set_health(crm, a),
    }


def _set_health(crm, a):
    acc = crm.store.accounts[a["account"]]
    acc.usage_pct, acc.open_p1_tickets, acc.nps = int(a["usage"]), int(a["p1"]), int(a["nps"])
    return acc


def act(name: str, args_json: str, persona: str) -> str:
    """Run one action as a persona. Returns JSON: ok, result, error, fr, state."""
    if _crm is None:
        reset()
    args = json.loads(args_json or "{}")
    before = len(_crm.audit)
    try:
        result = _actions(_crm, user(persona))[name](args)
        out = {"ok": True, "result": _plain(result)}
    except CRMError as exc:
        out = {"ok": False, "error": str(exc), "fr": exc.fr, "kind": type(exc).__name__}
    except (KeyError, ValueError, StopIteration, TypeError) as exc:
        out = {"ok": False, "error": f"Invalid input: {exc}", "fr": None, "kind": type(exc).__name__}
    out["changes"] = [e.as_dict() for e in _crm.audit.filter(since_seq=before)]
    out["state"] = json.loads(state())
    return json.dumps(out)


def render_quote(quote_id: str) -> str:
    return _crm.quotes.render(quote_id)


def state() -> str:
    c, s = _crm, _crm.store
    today = c.clock.today
    opps = []
    for o in s.opportunities.values():
        d = _plain(o)
        d["expected"] = str(expected_revenue(o))
        opps.append(d)
    accounts = []
    for a in s.accounts.values():
        d = _plain(a)
        d["arr"] = str(c.contracts.account_arr(a.id))
        d["risk"] = list(churn_risk(a.usage_pct, a.open_p1_tickets, a.nps))
        accounts.append(d)
    contracts = []
    for k in s.contracts.values():
        d = _plain(k)
        d["arr"] = str(c.contracts.contract_arr(k.id))
        d["days_left"] = (k.end - today).days
        contracts.append(d)
    pipe = c.opportunities.pipeline_summary()
    arr = c.contracts.total_arr()
    return json.dumps({
        "today": str(today),
        "leads": [_plain(x) for x in s.leads.values()],
        "accounts": accounts, "contacts": [_plain(x) for x in s.contacts.values()],
        "opportunities": opps, "quotes": [_plain(x) | {"number": x.number} for x in s.quotes.values()],
        "contracts": contracts, "subscriptions": [_plain(x) for x in s.subscriptions.values()],
        "assets": [_plain(x) for x in s.assets.values()],
        "terminations": [_plain(x) for x in s.terminations.values()],
        "tasks": [_plain(x) for x in s.tasks.values()], "churn": [_plain(x) for x in s.churn],
        "audit": [e.as_dict() for e in s.audit.entries[-300:]], "audit_total": len(s.audit),
        "kpis": {"arr": str(arr), "mrr": str(c.contracts.mrr(arr)), "open_pipeline": str(pipe["open_amount"]),
                 "expected": str(pipe["expected_total"]), "win_rate": pipe["win_rate_pct"], "won": pipe["won"],
                 "lost": pipe["lost"], "churned": str(c.terminations.churn_summary()["total"])},
    })


def meta() -> str:
    """Static reference data for the page: catalog, lists, personas, scenarios."""
    return json.dumps({
        "catalog": [_plain(p) for p in cpq.CATALOG.values()],
        "stages": list(STAGES), "loss_reasons": list(LOSS_REASONS), "sources": list(SOURCES),
        "regions": list(REGIONS), "disqualify_reasons": list(DISQUALIFY_REASONS),
        "term_reasons": list(TERM_REASONS), "terms": list(cpq.TERMS),
        "thresholds": [[str(a), b] for a, b in cpq.APPROVAL_THRESHOLDS],
        "personas": {k: {"name": p.name, "role": p.role, "title": p.title, "goal": p.goal} for k, p in PERSONAS.items()},
        "scenarios": {k: (f.__doc__ or "").strip() for k, f in S.SCENARIOS.items()},
    })
