# Functional Requirements — Simulated CRM

Owner: **functional** agent · Branch: `requirements`

The CRM supports the full revenue lifecycle of a B2B subscription business:

```
 Lead ──► Opportunity ──► Quote (CPQ) ──► Contract + Subscriptions ──► Renewal ──┐
   │            │                                    │                         │
   └─► Disqualified  └─► Closed Lost                 └─► Termination ◄──────────┘
```

| File | Area | IDs |
|------|------|-----|
| [01-lead.md](01-lead.md) | Lead capture, de-duplication, scoring, routing, qualification, conversion | FR-LEAD-001…006 |
| [02-opportunity.md](02-opportunity.md) | Stages, probability, gates, loss reasons, pipeline | FR-OPP-001…005 |
| [03-cpq.md](03-cpq.md) | Catalog, price book, volume tiers, discounts & approvals, bundles, term pricing, product rules, proration | FR-CPQ-001…007 |
| [04-quote.md](04-quote.md) | Quote versions, totals, approval workflow, expiry, acceptance, document | FR-QUOTE-001…006 |
| [05-contract.md](05-contract.md) | Contract & subscription creation, ARR, mid-term expansion | FR-CON-001…004 |
| [06-renewal.md](06-renewal.md) | Renewal opportunity, uplift, churn risk, renewal acceptance, auto-renew | FR-REN-001…006 |
| [07-termination.md](07-termination.md) | Termination request, notice, early termination fee, churn, retention | FR-TERM-001…006 |
| [08-audit-security.md](08-audit-security.md) | Audit trail, roles & permissions | FR-AUD-001…002 |
| [09-migration.md](09-migration.md) | Environment promotion, legacy migration, masking, idempotency | FR-MIG-001…004 |
| [traceability.md](traceability.md) | FR → code → tests | — |
| [CHANGELOG.md](CHANGELOG.md) | Requirement change history | — |

## Requirement template

```markdown
### FR-AREA-NNN — Title
**Priority:** Must | Should | Could  ·  **Persona:** who benefits
**Description:** one or two sentences of business intent.
**Acceptance criteria**
- Given …, when …, then …
**Business rule / data:** constants, lists, formulas.
```

## Personas (used for UAT, see `simulation/personas.py`)

| Persona | Role | Cares about |
|---------|------|-------------|
| Maya Chen | Marketing Ops (`Marketing`) | Lead quality and routing |
| Raj Patel | Account Executive (`SalesRep`) | Converting leads, building quotes fast |
| Elena Rossi | Sales Manager (`SalesManager`) | Discount control, pipeline accuracy |
| Victor Osei | VP Sales (`VPSales`) | Big-deal approvals, forecast |
| Sam Rivera | Customer Success Manager (`CSM`) | Renewals, churn risk, retention |
| Fatima Al-Sayed | Finance / Revenue Ops (`Finance`) | ARR, contract terms, termination fees |
| Grace Kim | CRM Admin (`Admin`) | Data migration, audit, environments |
