import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from crm.app import CRM  # noqa: E402
from simulation.personas import user  # noqa: E402
from simulation.scenarios import setup_territories  # noqa: E402


@pytest.fixture
def crm():
    c = CRM("DEV")
    c.clock.set(date(2026, 1, 5))
    setup_territories(c)
    return c


@pytest.fixture
def people():
    return {k: user(k) for k in ("maya", "raj", "ana", "elena", "victor", "sam", "fatima", "grace")}


def make_opp(crm, people, company="Acme Corp", email="buyer@acme.example"):
    raj = people["raj"]
    lead = crm.leads.create(raj, last_name="Buyer", company=company, email=email, source="Web", region="NA")
    crm.leads.set_status(raj, lead.id, "Working")
    crm.leads.set_status(raj, lead.id, "Qualified")
    return crm.leads.convert(raj, lead.id)[2]
