# 07 — Termination

### FR-TERM-001 — Termination request
**Priority:** Must  ·  **Persona:** Sam Rivera, Fatima Al-Sayed
**Description:** Record a customer's request to cancel.
**Acceptance criteria**
- Given an `Active` contract, when a termination is requested with a reason from the list and a requested effective date, then a termination record is created with status `Pending` and the contract status becomes `Pending Termination`.
- A request without a valid reason is refused. Only `CSM`, `Finance` or `Admin` may request (FR-AUD-002).
**Business rule / data:** reasons: `Budget, Competitor, Product Gaps, M&A, Other`.

### FR-TERM-002 — Notice period
**Priority:** Must  ·  **Persona:** Fatima Al-Sayed
**Acceptance criteria**
- Effective date = max(requested date, request date + notice period days). Given a request on 1 Mar for 10 Mar with a 30-day notice, then effective date = 31 Mar.
- The effective date can never be after the contract end; requests that would fall after the end are set to the end date (non-renewal).

### FR-TERM-003 — Early termination fee and credit
**Priority:** Must  ·  **Persona:** Fatima Al-Sayed
**Acceptance criteria**
- Remaining value = Σ subscription annual price × (contract end − effective date) days / 365.
- Early termination fee (ETF) = 50% of remaining value. Credit to customer = remaining value − ETF (contract is prepaid).
- If the effective date equals the contract end, ETF = 0 and credit = 0.

### FR-TERM-004 — Termination takes effect
**Priority:** Must  ·  **Persona:** Fatima Al-Sayed
**Acceptance criteria**
- Given a `Pending` termination, when the daily job runs on/after its effective date, then the contract becomes `Terminated`, every active subscription ends on the effective date (status `Cancelled`), any open renewal opportunity is Closed Lost with reason `Churn`, and the termination becomes `Completed`.

### FR-TERM-005 — Churn record
**Priority:** Must  ·  **Persona:** Victor Osei, Fatima Al-Sayed
**Acceptance criteria**
- When a termination completes, a churn record stores account, churned ARR, reason and date. The churn summary returns total churned ARR by reason.

### FR-TERM-006 — Retention save
**Priority:** Should  ·  **Persona:** Sam Rivera
**Acceptance criteria**
- Given a termination request for an account with ARR ≥ 50,000, then a retention task is created for the CSM.
- Given a `Pending` termination before its effective date, when the CSM records a save, then the termination is `Withdrawn` and the contract returns to `Active`.
- A `Completed` termination cannot be withdrawn.
