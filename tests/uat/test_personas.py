"""UAT: every persona must accept their business scenarios."""
import pytest

from simulation.personas import PERSONAS
from simulation.uat import SCRIPTS, accept

FR_FOR = {"maya": "FR_LEAD_003", "raj": "FR_LEAD_006", "ana": "FR_LEAD_004", "elena": "FR_CPQ_003",
          "victor": "FR_OPP_004", "sam": "FR_REN_001", "fatima": "FR_TERM_003", "grace": "FR_MIG_002"}


@pytest.mark.parametrize("key", [pytest.param(k, id=f"{FR_FOR[k]}_{k}") for k in SCRIPTS])
def test_persona_accepts(key):
    verdict = accept(key)
    failed = [c["check"] for c in verdict["checks"] if not c["passed"]]
    assert verdict["accepted"], f"{PERSONAS[key].name} rejected: {failed}"


def test_every_persona_has_a_uat_script():
    assert set(PERSONAS) == set(SCRIPTS)
