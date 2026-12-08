# 05 — Contracts and Subscriptions

### FR-CON-001 — Contract creation
**Priority:** Must  ·  **Persona:** Fatima Al-Sayed
**Description:** An accepted quote creates the legal contract.
**Acceptance criteria**
- Given a quote is accepted with start date S and term T months, then a contract is created with status `Active`, start = S, end = S + T months − 1 day, notice period 30 days, `auto_renew` = false unless set on the quote, total value = quote net_total, and a link to the source quote and opportunity.

### FR-CON-002 — Subscriptions and assets
**Priority:** Must  ·  **Persona:** Fatima Al-Sayed, Sam Rivera
**Description:** What the customer owns.
**Acceptance criteria**
- Each subscription line on the quote creates one `Active` subscription (SKU, quantity, net annual price, start, end = contract end).
- Each one-time line creates an asset record (not a subscription) and does not count toward ARR.

### FR-CON-003 — ARR
**Priority:** Must  ·  **Persona:** Fatima Al-Sayed, Victor Osei
**Description:** Annual recurring revenue per account and in total.
**Acceptance criteria**
- Account ARR = Σ net annual price of its subscriptions that are `Active` on the given date.
- MRR = ARR / 12 rounded to cents.

### FR-CON-004 — Mid-term expansion
**Priority:** Should  ·  **Persona:** Sam Rivera
**Description:** Add seats or products during the contract.
**Acceptance criteria**
- Given an active contract, when an add-on of SKU × qty is added with start date D, then a subscription is created from D to the contract end (co-termed), with a prorated charge per FR-CPQ-007, and account ARR increases by the full annual amount.
- Given D is outside the contract dates, then the action is refused.
