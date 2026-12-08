"""Configure-Price-Quote engine: catalog, tiers, discounts, approvals, bundles, term pricing,
product rules and proration."""
from datetime import date
from decimal import Decimal

from .errors import BusinessRuleError, NotFound, ValidationError
from .models import Product, Quote, QuoteLine
from .money import ZERO, less_pct, money
from .security import SALES_MANAGER, VP_SALES

D = Decimal

CATALOG: dict[str, Product] = {p.sku: p for p in (
    Product("CRM-PRO", "CRM Professional (per seat)", "Platform", "subscription", D("600.00"), per_seat=True),
    Product("CRM-ENT", "CRM Enterprise (per seat)", "Platform", "subscription", D("1200.00"), per_seat=True),
    Product("ANALYTICS", "Revenue Analytics add-on (per seat)", "Add-on", "subscription", D("240.00"), per_seat=True),
    Product("SUPPORT-PREM", "Premium Support (per org)", "Support", "subscription", D("5000.00")),
    Product("IMPL", "Implementation services (package)", "Services", "one_time", D("15000.00")),
    Product("GROWTH-BUNDLE", "Growth Bundle", "Bundle", "bundle", ZERO, per_seat=True,
            components=("CRM-PRO", "ANALYTICS")),
    Product("CRM-LEGACY", "Legacy CRM (retired)", "Platform", "subscription", D("400.00"),
            per_seat=True, active=False),
)}

PLATFORM_SKUS = ("CRM-PRO", "CRM-ENT")
VOLUME_TIERS = ((500, D(20)), (100, D(10)), (1, D(0)))   # (min qty, discount %)
APPROVAL_THRESHOLDS = ((D(15), None), (D(30), SALES_MANAGER), (D(50), VP_SALES))
MAX_DISCOUNT = D(50)
BUNDLE_DISCOUNT = D(10)
MULTI_YEAR_DISCOUNT = D(5)
TERMS = (12, 24, 36)


def product(sku: str) -> Product:
    """Implements: FR-CPQ-001"""
    try:
        return CATALOG[sku]
    except KeyError:
        raise NotFound(f"unknown SKU {sku}", "FR-CPQ-001") from None


def check_quotable(sku: str) -> Product:
    """Implements: FR-CPQ-001 — inactive products cannot be quoted."""
    p = product(sku)
    if not p.active:
        raise BusinessRuleError(f"{sku} is inactive and cannot be quoted", "FR-CPQ-001")
    return p


def tier_discount(sku: str, quantity: int) -> Decimal:
    """Implements: FR-CPQ-002 — volume tier % for per-seat subscriptions."""
    p = product(sku)
    if not (p.per_seat and p.model == "subscription"):
        return D(0)
    return next(pct for min_qty, pct in VOLUME_TIERS if quantity >= min_qty)


def tier_unit_price(sku: str, quantity: int) -> Decimal:
    """Implements: FR-CPQ-002"""
    return money(less_pct(product(sku).list_price, tier_discount(sku, quantity)))


def validate_discount(pct) -> Decimal:
    """Implements: FR-CPQ-003 — no line may exceed 50%."""
    pct = D(str(pct))
    if pct < 0:
        raise ValidationError("discount cannot be negative", "FR-CPQ-003")
    if pct > MAX_DISCOUNT:
        raise BusinessRuleError(f"discount {pct}% exceeds the {MAX_DISCOUNT}% maximum", "FR-CPQ-003")
    return pct


def required_approver(max_rep_discount) -> str | None:
    """Implements: FR-CPQ-003 — None means auto-approved."""
    d = D(str(max_rep_discount))
    for limit, role in APPROVAL_THRESHOLDS:
        if d <= limit:
            return role
    raise BusinessRuleError(f"discount {d}% exceeds the maximum", "FR-CPQ-003")


def expand_bundle(sku: str) -> list[str]:
    """Implements: FR-CPQ-004 — a bundle SKU becomes its component SKUs."""
    p = product(sku)
    return list(p.components) if p.model == "bundle" else [sku]


def price_line(line: QuoteLine, term_months: int) -> QuoteLine:
    """Implements: FR-CPQ-002, FR-CPQ-004, FR-CPQ-005 — compute unit/annual/total for a line.

    Order: list -> volume tier -> bundle -> multi-year -> rep discount.
    """
    if term_months not in TERMS:
        raise ValidationError(f"term must be one of {TERMS}", "FR-CPQ-005")
    is_sub = line.model == "subscription"
    if not line.fixed_price:
        line.tier_discount_pct = tier_discount(line.sku, line.quantity)
        line.term_discount_pct = MULTI_YEAR_DISCOUNT if is_sub and term_months >= 24 else D(0)
    unit = D(line.list_price)
    for pct in (line.tier_discount_pct, line.bundle_discount_pct, line.term_discount_pct,
                line.rep_discount_pct):
        unit = less_pct(unit, pct)
    line.unit_net = money(unit)
    line.annual_net = money(line.unit_net * line.quantity)
    years = D(term_months) / D(12) if is_sub else D(1)
    line.list_total = money(D(line.list_price) * line.quantity * years)
    line.total = money(line.annual_net * years)
    return line


def quote_totals(quote: Quote) -> Quote:
    """Implements: FR-QUOTE-002"""
    for line in quote.lines:
        price_line(line, quote.term_months)
    quote.list_total = sum((l.list_total for l in quote.lines), ZERO)
    quote.net_total = sum((l.total for l in quote.lines), ZERO)
    quote.acv = sum((l.annual_net for l in quote.lines if l.model == "subscription"), ZERO)
    quote.one_time_total = sum((l.total for l in quote.lines if l.model == "one_time"), ZERO)
    quote.discount_total = quote.list_total - quote.net_total
    return quote


def check_product_rules(quote: Quote) -> None:
    """Implements: FR-CPQ-006 — dependencies between products on one quote."""
    qty = {}
    for l in quote.lines:
        qty[l.sku] = qty.get(l.sku, 0) + l.quantity
    platform_seats = sum(qty.get(s, 0) for s in PLATFORM_SKUS)
    if not quote.lines:
        raise BusinessRuleError("quote has no lines", "FR-CPQ-006")
    for dependent in ("ANALYTICS", "SUPPORT-PREM"):
        if dependent in qty and platform_seats == 0:
            raise BusinessRuleError(f"{dependent} requires CRM-PRO or CRM-ENT", "FR-CPQ-006")
    if qty.get("ANALYTICS", 0) > platform_seats:
        raise BusinessRuleError("ANALYTICS seats exceed CRM seats", "FR-CPQ-006")


def prorate(annual_price, start: date, contract_end: date) -> Decimal:
    """Implements: FR-CPQ-007 — annual price x remaining days / 365 (inclusive of start)."""
    remaining = (contract_end - start).days + 1
    if remaining <= 0:
        return ZERO
    return money(D(annual_price) * remaining / D(365))
