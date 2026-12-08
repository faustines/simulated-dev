# 04 — Quotes

### FR-QUOTE-001 — Quote versions and primary quote
**Priority:** Must  ·  **Persona:** Raj Patel
**Description:** An opportunity can have several quote versions; one is primary.
**Acceptance criteria**
- Given an open opportunity, when a quote is created, then it gets version = previous max + 1, status `Draft`, and becomes the primary quote (earlier quotes lose primary).
- Given a closed opportunity, when a quote is created, then the action is refused.

### FR-QUOTE-002 — Quote totals
**Priority:** Must  ·  **Persona:** Raj Patel, Fatima Al-Sayed
**Description:** Show the numbers finance needs.
**Acceptance criteria**
- `list_total` = Σ list price × qty (× term/12 for subscriptions).
- `net_total` (TCV) = Σ line totals after tier, bundle, multi-year and rep discounts.
- `acv` = Σ net annual amount of subscription lines. `one_time_total` = Σ one-time line totals.
- `discount_total` = list_total − net_total.
- The opportunity amount is set to the primary quote's `net_total` whenever totals change.

### FR-QUOTE-003 — Approval workflow
**Priority:** Must  ·  **Persona:** Elena Rossi, Victor Osei
**Description:** Route quotes to the right approver.
**Acceptance criteria**
- Given a Draft quote, when submitted, then product rules (FR-CPQ-006) are checked and status becomes `Approved` or `In Approval` with `required_approver_role` per FR-CPQ-003.
- Given a quote `In Approval` for `SalesManager`, when a `SalesManager` or `VPSales` approves, then status = `Approved`; when a `SalesRep` approves, then the action is refused (FR-AUD-002).
- Given a quote `In Approval`, when the approver rejects with a comment, then status = `Rejected`.
- Given an `Approved` or `Rejected` quote, when a line changes, then status returns to `Draft`.

### FR-QUOTE-004 — Expiry
**Priority:** Must  ·  **Persona:** Fatima Al-Sayed
**Description:** Prices are honoured for a limited time.
**Acceptance criteria**
- `expires_on` = created date + 30 days.
- Given today is after `expires_on`, when the quote is accepted, then the action is refused and the quote is marked `Expired`.

### FR-QUOTE-005 — Customer acceptance (Closed Won)
**Priority:** Must  ·  **Persona:** Raj Patel, Fatima Al-Sayed
**Description:** A signed quote wins the deal and starts the contract.
**Acceptance criteria**
- Given the primary quote is `Approved` and not expired, when the customer accepts with a start date, then the quote becomes `Accepted`, the opportunity `Closed Won` (amount = quote net_total) and a contract is created (FR-CON-001).
- Given a quote that is not `Approved` or not primary, when it is accepted, then the action is refused.

### FR-QUOTE-006 — Quote document
**Priority:** Could  ·  **Persona:** Raj Patel
**Description:** A readable quote to send to the customer.
**Acceptance criteria**
- The rendered document contains the quote number (`Q-<opp id>-v<version>`), account name, each line (SKU, qty, unit price, discount %, total), term, totals and expiry date.
