"""Users, roles and the permission matrix.

Implements: FR-AUD-002
"""
from dataclasses import dataclass

from .errors import PermissionDenied

MARKETING, SALES_REP, SALES_MANAGER, VP_SALES = "Marketing", "SalesRep", "SalesManager", "VPSales"
CSM, FINANCE, ADMIN, SYSTEM = "CSM", "Finance", "Admin", "System"


@dataclass(frozen=True)
class User:
    name: str
    role: str
    region: str | None = None


SYSTEM_USER = User("system-job", SYSTEM)

PERMISSIONS: dict[str, set[str]] = {
    "lead.write": {MARKETING, SALES_REP, SALES_MANAGER, ADMIN},
    "opportunity.write": {SALES_REP, SALES_MANAGER, VP_SALES, CSM, ADMIN, SYSTEM},
    "quote.write": {SALES_REP, SALES_MANAGER, VP_SALES, CSM, SYSTEM},
    "quote.approve.SalesManager": {SALES_MANAGER, VP_SALES, SYSTEM},
    "quote.approve.VPSales": {VP_SALES, SYSTEM},
    "quote.accept": {SALES_REP, SALES_MANAGER, VP_SALES, CSM, FINANCE, SYSTEM},
    "contract.write": {CSM, FINANCE, ADMIN, SALES_REP, SALES_MANAGER, SYSTEM},
    "termination.write": {CSM, FINANCE, ADMIN},
    "migration.run": {ADMIN},
}


def require(actor: User, action: str) -> None:
    """Implements: FR-AUD-002 — refuse the action unless the actor's role is allowed."""
    if actor.role not in PERMISSIONS[action]:
        raise PermissionDenied(f"{actor.name} ({actor.role}) may not perform {action}", "FR-AUD-002")
