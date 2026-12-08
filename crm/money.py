"""Money helpers. Money is always Decimal, rounded half-up to cents."""
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def money(value) -> Decimal:
    """Convert to Decimal and round half-up to 2 places."""
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def less_pct(amount, pct) -> Decimal:
    """Return ``amount`` reduced by ``pct`` percent (unrounded)."""
    return Decimal(str(amount)) * (Decimal(100) - Decimal(str(pct))) / Decimal(100)
