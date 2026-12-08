"""Domain records. Plain dataclasses; behaviour lives in the service modules."""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from .money import ZERO


@dataclass
class Lead:
    id: str
    first_name: str
    last_name: str
    company: str
    email: str
    source: str
    region: str
    title: str = ""
    employees: int = 0
    has_budget: bool = False
    phone: str = ""
    status: str = "New"
    score: int = 0
    grade: str = "D"
    owner: str = "Unassigned"
    disqualify_reason: str | None = None
    converted_account_id: str | None = None
    converted_contact_id: str | None = None
    converted_opportunity_id: str | None = None
    created_on: date | None = None


@dataclass
class Account:
    id: str
    name: str
    region: str
    owner: str
    csm: str | None = None
    external_id: str | None = None
    # Customer health inputs used by churn risk (FR-REN-004)
    usage_pct: int = 100
    open_p1_tickets: int = 0
    nps: int = 9


@dataclass
class Contact:
    id: str
    account_id: str
    first_name: str
    last_name: str
    email: str
    phone: str = ""
    external_id: str | None = None


@dataclass
class Opportunity:
    id: str
    account_id: str
    name: str
    owner: str
    type: str = "New Business"
    stage: str = "Prospecting"
    probability: int = 10
    amount: Decimal = ZERO
    close_date: date | None = None
    loss_reason: str | None = None
    primary_quote_id: str | None = None
    source_contract_id: str | None = None   # set on Renewal opportunities
    created_on: date | None = None

    @property
    def is_closed(self) -> bool:
        return self.stage in ("Closed Won", "Closed Lost")


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    family: str
    model: str            # "subscription" | "one_time" | "bundle"
    list_price: Decimal
    per_seat: bool = False
    active: bool = True
    components: tuple[str, ...] = ()


@dataclass
class QuoteLine:
    line_no: int
    sku: str
    quantity: int
    model: str
    list_price: Decimal                  # unit list price (annual for subscriptions)
    rep_discount_pct: Decimal = Decimal(0)
    tier_discount_pct: Decimal = Decimal(0)
    bundle_discount_pct: Decimal = Decimal(0)
    term_discount_pct: Decimal = Decimal(0)
    bundle_parent: str | None = None
    fixed_price: bool = False            # renewal lines: no catalog tiers/term discounts
    # computed by cpq.price_line
    unit_net: Decimal = ZERO
    annual_net: Decimal = ZERO
    list_total: Decimal = ZERO
    total: Decimal = ZERO


@dataclass
class Quote:
    id: str
    opportunity_id: str
    version: int
    term_months: int = 12
    status: str = "Draft"   # Draft, In Approval, Approved, Rejected, Accepted, Expired
    is_primary: bool = True
    auto_renew: bool = False
    created_on: date | None = None
    expires_on: date | None = None
    lines: list[QuoteLine] = field(default_factory=list)
    required_approver_role: str | None = None
    approved_by: str | None = None
    rejection_comment: str | None = None
    uplift_pct: Decimal | None = None
    list_total: Decimal = ZERO
    net_total: Decimal = ZERO
    acv: Decimal = ZERO
    one_time_total: Decimal = ZERO
    discount_total: Decimal = ZERO

    @property
    def number(self) -> str:
        return f"Q-{self.opportunity_id}-v{self.version}"


@dataclass
class Contract:
    id: str
    account_id: str
    start: date
    end: date
    term_months: int
    status: str = "Active"   # Active, Pending Termination, Terminated, Renewed, Expired
    opportunity_id: str | None = None
    quote_id: str | None = None
    notice_days: int = 30
    auto_renew: bool = False
    total_value: Decimal = ZERO
    renewal_opportunity_id: str | None = None
    previous_contract_id: str | None = None
    external_id: str | None = None


@dataclass
class Subscription:
    id: str
    contract_id: str
    account_id: str
    sku: str
    quantity: int
    annual_price: Decimal
    start: date
    end: date
    status: str = "Active"   # Active, Cancelled, Renewed, Expired
    external_id: str | None = None


@dataclass
class Asset:
    id: str
    contract_id: str
    account_id: str
    sku: str
    quantity: int
    amount: Decimal


@dataclass
class Termination:
    id: str
    contract_id: str
    reason: str
    requested_on: date
    requested_date: date
    effective_date: date
    requested_by: str
    status: str = "Pending"   # Pending, Completed, Withdrawn
    remaining_value: Decimal = ZERO
    fee: Decimal = ZERO
    credit: Decimal = ZERO


@dataclass
class ChurnRecord:
    account_id: str
    contract_id: str
    arr: Decimal
    reason: str
    on: date


@dataclass
class Task:
    id: str
    account_id: str
    owner: str
    subject: str
    related_id: str
    status: str = "Open"
