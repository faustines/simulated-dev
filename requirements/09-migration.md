# 09 — Environments and Data Migration

### FR-MIG-001 — Environment promotion
**Priority:** Must  ·  **Persona:** Grace Kim
**Description:** The same build runs in DEV → QA → UAT → PROD with environment-specific data.
**Acceptance criteria**
- Each environment has a config: name, data source, PII masking on/off, approvers.
  | Env | Data | Masking |
  |---|---|---|
  | DEV | synthetic seed | n/a |
  | QA | synthetic seed + scenario data | on |
  | UAT | masked copy of legacy data + persona scenarios | on |
  | PROD | legacy data migrated | off |
- A build may be promoted only from the immediately previous environment and only when that environment's gate passed.

### FR-MIG-002 — Legacy data migration and reconciliation
**Priority:** Must  ·  **Persona:** Grace Kim, Fatima Al-Sayed
**Description:** Move customers, contracts and subscriptions from the legacy CRM.
**Acceptance criteria**
- Legacy account, contact, contract and subscription rows are mapped to the new model (field and status mapping in `crm/migration.py`).
- Rows that fail validation (missing account, end before start, negative price, unknown SKU) go to an error list with the row id and reason; valid rows are loaded.
- Reconciliation report: per entity, source count, loaded count, rejected count; source ARR vs loaded ARR. Migration passes when loaded + rejected = source for every entity and loaded ARR = Σ ARR of valid source subscriptions.
- Legacy SKU `CRM-LEGACY` maps to `CRM-PRO`.

### FR-MIG-003 — PII masking outside production
**Priority:** Must  ·  **Persona:** Grace Kim
**Acceptance criteria**
- When data is loaded into QA or UAT, contact emails become `user<id>@example.test` and phone numbers are removed. Production data is not masked.

### FR-MIG-004 — Idempotent re-run
**Priority:** Must  ·  **Persona:** Grace Kim
**Acceptance criteria**
- Every migrated record keeps its legacy id as `external_id`. Running the migration twice does not create duplicates; the second run reports 0 inserted and N skipped.
