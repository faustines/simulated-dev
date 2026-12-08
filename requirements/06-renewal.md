# 06 — Renewals

### FR-REN-001 — Renewal opportunity creation
**Priority:** Must  ·  **Persona:** Sam Rivera
**Description:** Start every renewal early enough to save it.
**Acceptance criteria**
- Given an `Active` contract ending in ≤ 90 days, when the daily renewal job runs, then a `Renewal` opportunity is created: stage Prospecting, owner = the account's CSM (or the original opportunity owner), close date = contract end, amount = contract ARR × (1 + uplift).
- Given the contract ends in more than 90 days, then nothing is created.

### FR-REN-002 — One renewal per contract
**Priority:** Must  ·  **Persona:** Sam Rivera
**Acceptance criteria**
- Given the renewal job runs again for a contract that already has a renewal opportunity, then no second one is created.

### FR-REN-003 — Renewal quote with uplift
**Priority:** Must  ·  **Persona:** Sam Rivera, Fatima Al-Sayed
**Description:** Renewals carry a price increase.
**Acceptance criteria**
- Given a renewal opportunity, when its renewal quote is generated, then it contains every active subscription of the contract (same SKU and quantity) at the current net annual price × (1 + uplift), term 12 months.
- Default uplift is 5%. Uplift may be set between 0% and 7%; outside that range is refused.

### FR-REN-004 — Churn risk score
**Priority:** Should  ·  **Persona:** Sam Rivera
**Description:** Flag renewals at risk.
**Acceptance criteria**
- Risk points: product usage < 50% of seats → +40; each open P1 support ticket → +20 (max 40); NPS < 7 → +20.
- Level: High ≥ 60 · Medium ≥ 30 · Low < 30.
- Given usage 40%, 1 P1 ticket and NPS 5, then score = 80, level High.

### FR-REN-005 — Renewal acceptance
**Priority:** Must  ·  **Persona:** Fatima Al-Sayed
**Acceptance criteria**
- Given the renewal quote is accepted, then a new contract starts the day after the old contract ends, the old contract becomes `Renewed`, its subscriptions end on the old end date, and the renewal opportunity is `Closed Won`.

### FR-REN-006 — Auto-renew (evergreen)
**Priority:** Should  ·  **Persona:** Fatima Al-Sayed
**Acceptance criteria**
- Given a contract with `auto_renew` = true reaches its end date with no accepted renewal and no termination, when the renewal job runs on or after that day, then it renews automatically for 12 months with the default uplift (same outcome as FR-REN-005).
- Given `auto_renew` = false and the end date has passed, then the contract becomes `Expired` and its open renewal opportunity is Closed Lost with reason `Churn`.
