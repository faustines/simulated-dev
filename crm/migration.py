"""Legacy CRM data migration: mapping, validation, masking, idempotent load and reconciliation.

Legacy row formats (see ``simulation/legacy_data.py``)::

    accounts:      ACCT_ID, ACCT_NAME, REGION_CD, OWNER, CSM
    contacts:      CONTACT_ID, ACCT_ID, FNAME, LNAME, EMAIL, PHONE
    contracts:     CONTRACT_NO, ACCT_ID, START_DT, END_DT, STATUS (A/E/T), AUTO_RENEW (Y/N), TERM_MO
    subscriptions: SUB_ID, CONTRACT_NO, PRODUCT_CODE, QTY, ANNUAL_AMT
"""
from datetime import date
from decimal import Decimal, InvalidOperation

from . import cpq
from .models import Account, Contact, Contract, Subscription
from .money import ZERO, money
from .security import User, require

STATUS_MAP = {"A": "Active", "E": "Expired", "T": "Terminated"}
REGION_MAP = {"US": "NA", "CA": "NA", "UK": "EMEA", "DE": "EMEA", "FR": "EMEA", "JP": "APAC", "AU": "APAC"}
SKU_MAP = {"CRM-LEGACY": "CRM-PRO"}
ENTITIES = ("accounts", "contacts", "contracts", "subscriptions")


def mask_email(contact_id: str) -> str:
    """Implements: FR-MIG-003"""
    return f"user{contact_id.lower()}@example.test"


class MigrationService:
    def __init__(self, crm):
        self.crm = crm
        self.store = crm.store

    def _by_external(self, table: dict, ext: str):
        return next((r for r in table.values() if r.external_id == ext), None)

    def run(self, actor: User, legacy: dict, mask_pii: bool = False) -> dict:
        """Implements: FR-MIG-002, FR-MIG-003, FR-MIG-004 — load legacy data and return the report."""
        require(actor, "migration.run")
        report = {e: {"source": len(legacy.get(e, [])), "inserted": 0, "skipped": 0, "rejected": 0}
                  for e in ENTITIES}
        errors: list[dict] = []
        acct_ids, contract_ids = {}, {}

        def reject(entity, row_id, reason):
            report[entity]["rejected"] += 1
            errors.append({"entity": entity, "row": row_id, "reason": reason})

        # accounts
        for r in legacy.get("accounts", []):
            ext = r["ACCT_ID"]
            existing = self._by_external(self.store.accounts, ext)
            if existing:
                acct_ids[ext] = existing.id
                report["accounts"]["skipped"] += 1
                continue
            if not r.get("ACCT_NAME"):
                reject("accounts", ext, "missing account name")
                continue
            a = Account(self.store.next_id("A"), r["ACCT_NAME"], REGION_MAP.get(r.get("REGION_CD"), "NA"),
                        r.get("OWNER") or "Unassigned", csm=r.get("CSM") or None, external_id=ext)
            self.store.accounts[a.id] = a
            acct_ids[ext] = a.id
            report["accounts"]["inserted"] += 1
            self.store.audit.record(actor.name, "Account", a.id, "migrated", {}, {"external_id": ext}, "FR-MIG-002")

        # contacts
        for r in legacy.get("contacts", []):
            ext = r["CONTACT_ID"]
            if self._by_external(self.store.contacts, ext):
                report["contacts"]["skipped"] += 1
                continue
            if r.get("ACCT_ID") not in acct_ids:
                reject("contacts", ext, f"unknown account {r.get('ACCT_ID')}")
                continue
            cid = self.store.next_id("C")
            email = mask_email(cid) if mask_pii else r.get("EMAIL", "")
            c = Contact(cid, acct_ids[r["ACCT_ID"]], r.get("FNAME", ""), r.get("LNAME", ""), email,
                        "" if mask_pii else r.get("PHONE", ""), external_id=ext)
            self.store.contacts[c.id] = c
            report["contacts"]["inserted"] += 1
            self.store.audit.record(actor.name, "Contact", c.id, "migrated", {},
                                    {"external_id": ext, "masked": mask_pii}, "FR-MIG-003" if mask_pii else "FR-MIG-002")

        # contracts
        for r in legacy.get("contracts", []):
            ext = r["CONTRACT_NO"]
            existing = self._by_external(self.store.contracts, ext)
            if existing:
                contract_ids[ext] = existing.id
                report["contracts"]["skipped"] += 1
                continue
            if r.get("ACCT_ID") not in acct_ids:
                reject("contracts", ext, f"unknown account {r.get('ACCT_ID')}")
                continue
            try:
                start, end = date.fromisoformat(r["START_DT"]), date.fromisoformat(r["END_DT"])
            except (KeyError, ValueError):
                reject("contracts", ext, "invalid date")
                continue
            if end < start:
                reject("contracts", ext, "end date before start date")
                continue
            k = Contract(self.store.next_id("K"), acct_ids[r["ACCT_ID"]], start, end, int(r.get("TERM_MO", 12)),
                         status=STATUS_MAP.get(r.get("STATUS"), "Active"),
                         auto_renew=r.get("AUTO_RENEW") == "Y", external_id=ext)
            self.store.contracts[k.id] = k
            contract_ids[ext] = k.id
            report["contracts"]["inserted"] += 1
            self.store.audit.record(actor.name, "Contract", k.id, "migrated", {},
                                    {"external_id": ext, "status": k.status}, "FR-MIG-002")

        # subscriptions
        source_arr = rejected_arr = skipped_arr = ZERO
        inserted_ext: set[str] = set()
        for r in legacy.get("subscriptions", []):
            try:
                source_arr += money(r["ANNUAL_AMT"])
            except (KeyError, InvalidOperation):
                pass
        for r in legacy.get("subscriptions", []):
            ext = r["SUB_ID"]
            if self._by_external(self.store.subscriptions, ext):
                report["subscriptions"]["skipped"] += 1
                skipped_arr += money(r["ANNUAL_AMT"])
                continue
            sku = SKU_MAP.get(r.get("PRODUCT_CODE"), r.get("PRODUCT_CODE"))
            try:
                amount = money(r["ANNUAL_AMT"])
            except (KeyError, InvalidOperation):
                reject("subscriptions", ext, "invalid amount")
                continue
            if r.get("CONTRACT_NO") not in contract_ids:
                reject("subscriptions", ext, f"unknown contract {r.get('CONTRACT_NO')}")
                rejected_arr += amount
                continue
            if sku not in cpq.CATALOG:
                reject("subscriptions", ext, f"unknown SKU {sku}")
                rejected_arr += amount
                continue
            if amount < 0:
                reject("subscriptions", ext, "negative price")
                rejected_arr += amount
                continue
            k = self.store.contracts[contract_ids[r["CONTRACT_NO"]]]
            status = {"Active": "Active", "Terminated": "Cancelled"}.get(k.status, "Expired")
            s = Subscription(self.store.next_id("S"), k.id, k.account_id, sku, int(r.get("QTY", 1)), amount,
                             k.start, k.end, status=status, external_id=ext)
            self.store.subscriptions[s.id] = s
            report["subscriptions"]["inserted"] += 1
            inserted_ext.add(ext)
            self.store.audit.record(actor.name, "Subscription", s.id, "migrated", {},
                                    {"external_id": ext, "sku": sku, "annual_price": amount}, "FR-MIG-002")

        # Read back what actually landed in the store, independent of the counters above.
        loaded_arr = sum((s.annual_price for s in self.store.subscriptions.values()
                          if s.external_id in inserted_ext), ZERO)
        return self.reconcile(report, errors, source_arr - rejected_arr - skipped_arr, loaded_arr)

    @staticmethod
    def reconcile(report: dict, errors: list, valid_source_arr: Decimal, loaded_arr: Decimal) -> dict:
        """Implements: FR-MIG-002 — every source row is inserted, skipped (already loaded) or rejected,
        and the ARR read back from the store equals the ARR of the valid source rows."""
        counts_ok = all(r["inserted"] + r["skipped"] + r["rejected"] == r["source"] for r in report.values())
        return {"entities": report, "errors": errors, "valid_source_arr": valid_source_arr,
                "loaded_arr": loaded_arr, "counts_balanced": counts_ok,
                "arr_balanced": valid_source_arr == loaded_arr,
                "balanced": counts_ok and valid_source_arr == loaded_arr}
