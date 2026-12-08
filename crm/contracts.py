"""Contracts, subscriptions, assets, ARR and mid-term expansion."""
from datetime import date, timedelta
from decimal import Decimal

from . import cpq
from .clock import add_months
from .errors import BusinessRuleError
from .models import Asset, Contract, Quote, Subscription
from .money import ZERO, money
from .security import User, require

ARR_STATUSES = ("Active", "Pending Termination")


class ContractService:
    def __init__(self, crm):
        self.crm = crm
        self.store = crm.store

    def get(self, contract_id: str) -> Contract:
        return self.store.get(self.store.contracts, contract_id, "Contract")

    def create_from_quote(self, actor: User, quote: Quote, start: date,
                          previous: Contract | None = None) -> Contract:
        """Implements: FR-CON-001, FR-CON-002"""
        opp = self.crm.opportunities.get(quote.opportunity_id)
        end = add_months(start, quote.term_months) - timedelta(days=1)
        contract = Contract(self.store.next_id("K"), opp.account_id, start, end, quote.term_months,
                            opportunity_id=opp.id, quote_id=quote.id, auto_renew=quote.auto_renew,
                            total_value=quote.net_total,
                            previous_contract_id=previous.id if previous else None)
        self.store.contracts[contract.id] = contract
        self.store.audit.record(actor.name, "Contract", contract.id, "created", {},
                                {"status": "Active", "start": start, "end": end,
                                 "total_value": contract.total_value, "quote": quote.id}, "FR-CON-001")
        for line in quote.lines:
            if line.model == "subscription":
                self._add_subscription(actor, contract, line.sku, line.quantity, line.annual_net, start, end)
            else:
                asset = Asset(self.store.next_id("AS"), contract.id, contract.account_id, line.sku,
                              line.quantity, line.total)
                self.store.assets[asset.id] = asset
                self.store.audit.record(actor.name, "Asset", asset.id, "created", {},
                                        {"sku": line.sku, "amount": line.total}, "FR-CON-002")
        return contract

    def _add_subscription(self, actor, contract, sku, qty, annual, start, end, fr="FR-CON-002",
                          external_id=None) -> Subscription:
        sub = Subscription(self.store.next_id("S"), contract.id, contract.account_id, sku, qty,
                           money(annual), start, end, external_id=external_id)
        self.store.subscriptions[sub.id] = sub
        self.store.audit.record(actor.name, "Subscription", sub.id, "created", {},
                                {"sku": sku, "quantity": qty, "annual_price": sub.annual_price,
                                 "start": start, "end": end}, fr)
        return sub

    def subscriptions_of(self, contract_id: str, status: str | None = "Active") -> list[Subscription]:
        return [s for s in self.store.subscriptions.values()
                if s.contract_id == contract_id and (status is None or s.status == status)]

    # --- ARR -------------------------------------------------------------------
    def _active_on(self, sub: Subscription, on: date) -> bool:
        contract = self.store.contracts[sub.contract_id]
        return (sub.status == "Active" and contract.status in ARR_STATUSES
                and sub.start <= on <= sub.end)

    def account_arr(self, account_id: str, on: date | None = None) -> Decimal:
        """Implements: FR-CON-003"""
        on = on or self.store.clock.today
        return sum((s.annual_price for s in self.store.subscriptions.values()
                    if s.account_id == account_id and self._active_on(s, on)), ZERO)

    def contract_arr(self, contract_id: str) -> Decimal:
        return sum((s.annual_price for s in self.subscriptions_of(contract_id)), ZERO)

    def total_arr(self, on: date | None = None) -> Decimal:
        """Implements: FR-CON-003"""
        on = on or self.store.clock.today
        return sum((s.annual_price for s in self.store.subscriptions.values() if self._active_on(s, on)), ZERO)

    @staticmethod
    def mrr(arr: Decimal) -> Decimal:
        """Implements: FR-CON-003"""
        return money(arr / 12)

    # --- expansion -------------------------------------------------------------
    def add_expansion(self, actor: User, contract_id: str, sku: str, quantity: int,
                      start: date | None = None):
        """Implements: FR-CON-004, FR-CPQ-007 — returns (subscription, prorated charge)."""
        require(actor, "contract.write")
        contract = self.get(contract_id)
        start = start or self.store.clock.today
        if contract.status != "Active":
            raise BusinessRuleError(f"contract is {contract.status}", "FR-CON-004")
        if not (contract.start <= start <= contract.end):
            raise BusinessRuleError("add-on start must fall within the contract dates", "FR-CON-004")
        p = cpq.check_quotable(sku)
        if p.model != "subscription":
            raise BusinessRuleError("only subscription products can be added mid-term", "FR-CON-004")
        existing = sum(s.quantity for s in self.subscriptions_of(contract_id) if s.sku == sku)
        annual = money(cpq.tier_unit_price(sku, existing + quantity) * quantity)
        sub = self._add_subscription(actor, contract, sku, quantity, annual, start, contract.end,
                                     fr="FR-CON-004")
        charge = cpq.prorate(annual, start, contract.end)
        self.store.audit.record(actor.name, "Subscription", sub.id, "prorated_charge", {},
                                {"charge": charge, "days": (contract.end - start).days + 1}, "FR-CPQ-007")
        return sub, charge
