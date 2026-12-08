"""CRM facade: one object per environment wiring all services to one store."""
from .clock import Clock
from .contracts import ContractService
from .environments import ENVIRONMENTS
from .leads import LeadService
from .migration import MigrationService
from .opportunities import OpportunityService
from .quotes import QuoteService
from .renewals import RenewalService
from .store import Store
from .terminations import TerminationService


class CRM:
    def __init__(self, env: str = "DEV", clock: Clock | None = None):
        self.env = ENVIRONMENTS[env]
        self.store = Store(clock)
        self.clock = self.store.clock
        self.leads = LeadService(self)
        self.opportunities = OpportunityService(self)
        self.quotes = QuoteService(self)
        self.contracts = ContractService(self)
        self.renewals = RenewalService(self)
        self.terminations = TerminationService(self)
        self.migration = MigrationService(self)

    @property
    def audit(self):
        return self.store.audit

    def run_daily_jobs(self) -> dict:
        """Terminations first (so a terminated contract is not auto-renewed), then renewals."""
        return {"terminations": self.terminations.run_daily_job(),
                "renewals": self.renewals.run_daily_job()}
