# 03 — Configure, Price, Quote (CPQ)

### FR-CPQ-001 — Product catalog
**Priority:** Must  ·  **Persona:** Raj Patel, Grace Kim
**Description:** A catalog of sellable products with a pricing model.
**Acceptance criteria**
- Each product has SKU, name, family, pricing model (`subscription` = per unit per year, or `one_time`) and an active flag.
- Given an inactive product, when it is added to a quote, then the action is refused.
**Business rule / data (seed catalog):**
| SKU | Name | Model | List price |
|---|---|---|---|
| CRM-PRO | CRM Professional (per seat) | subscription | 600.00 / seat / yr |
| CRM-ENT | CRM Enterprise (per seat) | subscription | 1,200.00 / seat / yr |
| ANALYTICS | Revenue Analytics add-on (per seat) | subscription | 240.00 / seat / yr |
| SUPPORT-PREM | Premium Support (per org) | subscription | 5,000.00 / yr |
| IMPL | Implementation services (per package) | one_time | 15,000.00 |
| GROWTH-BUNDLE | Growth Bundle = CRM-PRO + ANALYTICS | bundle | (components) |
| CRM-LEGACY | Legacy CRM (retired) | subscription, **inactive** | 400.00 |

### FR-CPQ-002 — Volume tiers
**Priority:** Must  ·  **Persona:** Raj Patel
**Description:** Per-seat products get cheaper at volume.
**Acceptance criteria**
- Given 50 seats of CRM-PRO, then unit price = 600.00.
- Given 100 seats, then unit price = 540.00 (10% tier).
- Given 500 seats, then unit price = 480.00 (20% tier).
**Business rule / data:** tiers apply to per-seat subscription SKUs only (`CRM-PRO, CRM-ENT, ANALYTICS`): 1–99 list · 100–499 −10% · 500+ −20%. Tier discount does **not** count toward approvals.

### FR-CPQ-003 — Discount approval thresholds
**Priority:** Must  ·  **Persona:** Elena Rossi, Victor Osei
**Description:** Reps may discount within limits; larger discounts need approval.
**Acceptance criteria**
- Given the largest rep discount on a quote is ≤ 15%, when it is submitted, then it is auto-approved.
- Given it is > 15% and ≤ 30%, then it needs `SalesManager` approval.
- Given it is > 30% and ≤ 50%, then it needs `VPSales` approval.
- Given any line discount > 50%, when it is added, then the action is refused.

### FR-CPQ-004 — Bundles
**Priority:** Should  ·  **Persona:** Raj Patel
**Description:** Selling a bundle adds its components with a built-in bundle discount.
**Acceptance criteria**
- Given GROWTH-BUNDLE × 100 seats is added, then two lines are created: CRM-PRO × 100 and ANALYTICS × 100, each with a 10% bundle discount on top of tier price, and both reference the bundle.
- The bundle discount does not count toward approval thresholds.

### FR-CPQ-005 — Term pricing
**Priority:** Must  ·  **Persona:** Fatima Al-Sayed
**Description:** Subscription prices are annual; the quote covers a term.
**Acceptance criteria**
- Term is 12, 24 or 36 months.
- Line total for a subscription = net annual price × term / 12.
- Terms of 24 months or more get an extra 5% multi-year discount on subscription lines (does not count toward approvals).
- One-time lines are charged once regardless of term.

### FR-CPQ-006 — Product rules (dependencies)
**Priority:** Must  ·  **Persona:** Raj Patel, Elena Rossi
**Description:** Prevent quotes that cannot be delivered.
**Acceptance criteria**
- Given a quote with ANALYTICS but no CRM-PRO or CRM-ENT, when it is submitted, then it is refused.
- Given a quote with SUPPORT-PREM but no CRM-PRO or CRM-ENT, when it is submitted, then it is refused.
- Given ANALYTICS quantity is greater than the CRM seat quantity, when it is submitted, then it is refused.

### FR-CPQ-007 — Proration (co-termination)
**Priority:** Should  ·  **Persona:** Fatima Al-Sayed
**Description:** Mid-term add-ons are charged only for the time left on the contract.
**Acceptance criteria**
- Prorated amount = annual price × remaining days / 365, where remaining days = contract end − add-on start + 1. Rounded half-up to cents.
- Given a 600.00 annual line starting with 73 days left, then prorated amount = 120.00.
