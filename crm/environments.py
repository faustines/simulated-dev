"""Environment configuration and promotion rules.

Implements: FR-MIG-001
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class EnvConfig:
    name: str
    branch: str
    data_source: str
    mask_pii: bool
    gate: str
    approvers: tuple[str, ...]


ORDER = ("DEV", "QA", "UAT", "PROD")

ENVIRONMENTS = {
    "DEV": EnvConfig("DEV", "development", "synthetic seed", False,
                     "unit tests green; every FR in scope cited in code", ("dev",)),
    "QA": EnvConfig("QA", "qa", "synthetic seed + scenarios (masked)", True,
                    "unit + SIT + E2E green; 100% FR coverage", ("qa",)),
    "UAT": EnvConfig("UAT", "uat", "masked copy of legacy data + persona scenarios", True,
                     "every persona accepts their scenario", ("qa", "business personas")),
    "PROD": EnvConfig("PROD", "production", "legacy data migrated", False,
                      "migration reconciled; monitor clean", ("production", "orchestrator")),
}


def can_promote(source: str, target: str, source_gate_passed: bool) -> tuple[bool, str]:
    """Implements: FR-MIG-001 — only to the next environment, only when the gate passed."""
    if source not in ORDER or target not in ORDER:
        return False, "unknown environment"
    if ORDER.index(target) != ORDER.index(source) + 1:
        return False, f"{target} is not the next environment after {source}"
    if not source_gate_passed:
        return False, f"{source} gate has not passed: {ENVIRONMENTS[source].gate}"
    return True, "ok"
