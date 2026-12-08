import pytest

from crm.errors import BusinessRuleError, ValidationError
from crm.leads import score_lead


def _lead(crm, actor, **kw):
    base = dict(last_name="Doe", company="Acme", email="jd@acme.example", source="Web", region="NA")
    base.update(kw)
    return crm.leads.create(actor, **base)


def test_FR_LEAD_001_valid_lead_is_saved_as_new(crm, people):
    lead = _lead(crm, people["maya"])
    assert lead.status == "New" and lead.id in crm.store.leads


@pytest.mark.parametrize("field", ["last_name", "company", "email"])
def test_FR_LEAD_001_missing_required_field_is_rejected(crm, people, field):
    with pytest.raises(ValidationError, match=field):
        _lead(crm, people["maya"], **{field: ""})


def test_FR_LEAD_001_unknown_source_is_rejected(crm, people):
    with pytest.raises(ValidationError, match="source"):
        _lead(crm, people["maya"], source="Billboard")


def test_FR_LEAD_002_duplicate_open_lead_is_case_insensitive(crm, people):
    _lead(crm, people["maya"], email="a@x.com")
    with pytest.raises(BusinessRuleError, match="FR-LEAD-002"):
        _lead(crm, people["maya"], email="A@X.com")


def test_FR_LEAD_002_disqualified_lead_can_re_engage(crm, people):
    first = _lead(crm, people["maya"], email="a@x.com")
    crm.leads.set_status(people["raj"], first.id, "Disqualified", "Bad Timing")
    assert _lead(crm, people["maya"], email="a@x.com").status == "New"


def test_FR_LEAD_003_scoring_examples_from_requirement():
    assert score_lead("Referral", 1500, True, "VP Sales") == (100, "A")
    assert score_lead("Web", 20, False, "Analyst") == (20, "D")
    assert score_lead("Event", 250, False, "Director IT") == (50, "B")


def test_FR_LEAD_003_rescored_when_scoring_fields_change(crm, people):
    lead = _lead(crm, people["maya"])
    crm.leads.update(people["maya"], lead.id, has_budget=True, employees=1200)
    assert lead.score == 15 + 30 + 20 and lead.grade == "B"


def test_FR_LEAD_004_round_robin_within_region(crm, people):
    owners = [_lead(crm, people["maya"], email=f"p{i}@x.example").owner for i in range(3)]
    assert owners == ["Raj Patel", "Ana Souza", "Raj Patel"]


def test_FR_LEAD_004_region_without_reps_goes_to_unassigned(crm, people):
    assert _lead(crm, people["maya"], region="APAC").owner == "Unassigned"


def test_FR_LEAD_005_cannot_qualify_a_new_lead_directly(crm, people):
    lead = _lead(crm, people["maya"])
    with pytest.raises(BusinessRuleError, match="FR-LEAD-005"):
        crm.leads.set_status(people["raj"], lead.id, "Qualified")


def test_FR_LEAD_005_disqualify_requires_reason(crm, people):
    lead = _lead(crm, people["maya"])
    with pytest.raises(BusinessRuleError):
        crm.leads.set_status(people["raj"], lead.id, "Disqualified")


def test_FR_LEAD_006_conversion_creates_account_contact_opportunity(crm, people):
    raj = people["raj"]
    lead = _lead(crm, raj, company="Acme Corp")
    crm.leads.set_status(raj, lead.id, "Working")
    crm.leads.set_status(raj, lead.id, "Qualified")
    account, contact, opp = crm.leads.convert(raj, lead.id)
    assert lead.status == "Converted"
    assert (lead.converted_account_id, lead.converted_contact_id, lead.converted_opportunity_id) == (
        account.id, contact.id, opp.id)
    assert opp.stage == "Prospecting" and opp.type == "New Business" and opp.owner == lead.owner


def test_FR_LEAD_006_matches_existing_account_case_insensitively(crm, people):
    raj = people["raj"]
    ids = []
    for company, email in (("Acme Corp", "a@acme.example"), ("ACME corp", "b@acme.example")):
        lead = _lead(crm, raj, company=company, email=email)
        crm.leads.set_status(raj, lead.id, "Working")
        crm.leads.set_status(raj, lead.id, "Qualified")
        ids.append(crm.leads.convert(raj, lead.id)[0].id)
    assert ids[0] == ids[1] and len(crm.store.accounts) == 1


def test_FR_LEAD_006_only_qualified_leads_convert(crm, people):
    lead = _lead(crm, people["raj"])
    with pytest.raises(BusinessRuleError, match="FR-LEAD-006"):
        crm.leads.convert(people["raj"], lead.id)
