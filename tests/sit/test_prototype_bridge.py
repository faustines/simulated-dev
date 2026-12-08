"""SIT: the clickable prototype's bridge drives the real services and reports refusals with their FR."""
import json

from prototype import bridge


def _act(name, args, who):
    return json.loads(bridge.act(name, json.dumps(args), who))


def test_FR_AUD_002_prototype_enforces_roles_and_reports_fr():
    bridge.reset()
    lead = _act("create_lead", {"last_name": "Ng", "company": "Kite Co", "email": "ng@kite.example",
                                "source": "Referral", "region": "NA", "employees": 300, "has_budget": True}, "maya")
    assert lead["ok"] and lead["changes"][0]["fr"] == "FR-LEAD-001"
    lid = lead["result"]["id"]
    _act("lead_status", {"id": lid, "status": "Working"}, "raj")
    _act("lead_status", {"id": lid, "status": "Qualified"}, "raj")
    acct, contact, opp = _act("convert", {"id": lid}, "raj")["result"]
    q = _act("create_quote", {"opp": opp["id"], "term": 12}, "raj")["result"]
    _act("add_line", {"quote": q["id"], "sku": "CRM-PRO", "qty": 120, "discount": 25}, "raj")
    assert _act("submit", {"quote": q["id"]}, "raj")["result"]["status"] == "In Approval"
    refused = _act("approve", {"quote": q["id"]}, "raj")
    assert not refused["ok"] and refused["fr"] == "FR-AUD-002" and refused["changes"] == []
    assert _act("approve", {"quote": q["id"]}, "elena")["ok"]
    k = _act("accept", {"quote": q["id"], "start": "2026-02-01"}, "raj")
    assert k["ok"] and k["state"]["contracts"][0]["status"] == "Active"


def test_FR_REN_001_prototype_clock_and_daily_job():
    state = json.loads(bridge.reset("renewal_with_uplift"))
    assert any(o["type"] == "Renewal" for o in state["opportunities"])
    meta = json.loads(bridge.meta())
    assert "CRM-PRO" in [p["sku"] for p in meta["catalog"]] and "raj" in meta["personas"]
