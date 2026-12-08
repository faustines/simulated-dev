"""A controllable clock so simulations are repeatable."""
import calendar
from datetime import date, timedelta


def add_months(d: date, months: int) -> date:
    """Add calendar months, clamping the day to the end of the target month."""
    m = d.month - 1 + months
    year, month = d.year + m // 12, m % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


class Clock:
    def __init__(self, today: date | None = None):
        self.today = today or date(2026, 1, 5)

    def set(self, d: date) -> None:
        self.today = d

    def advance(self, days: int) -> date:
        self.today = self.today + timedelta(days=days)
        return self.today
