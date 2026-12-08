# 02 — Opportunity Management

### FR-OPP-001 — Stages and probability
**Priority:** Must  ·  **Persona:** Elena Rossi, Victor Osei
**Description:** A standard sales process with a default win probability per stage.
**Acceptance criteria**
- Given an opportunity, when its stage changes, then its probability is set from the table below.
**Business rule / data:**
| Stage | Probability |
|---|---|
| Prospecting | 10 |
| Discovery | 20 |
| Solution | 40 |
| Proposal | 60 |
| Negotiation | 80 |
| Closed Won | 100 |
| Closed Lost | 0 |

### FR-OPP-002 — Stage gates
**Priority:** Must  ·  **Persona:** Elena Rossi
**Description:** Opportunities move forward one stage at a time and must have the right evidence to move.
**Acceptance criteria**
- Given an opportunity in Prospecting, when it is moved to Solution (skipping Discovery), then the action is refused.
- Given an opportunity with amount 0, when it is moved to Solution, then the action is refused (an estimate is required).
- Given an opportunity with no primary quote, when it is moved to Proposal, then the action is refused.
- Given an opportunity whose primary quote is not `Approved`, when it is moved to Negotiation, then the action is refused.
- Given any open opportunity, when it is moved to Closed Won by hand, then the action is refused (Closed Won only through quote acceptance, FR-QUOTE-005).
- Closed opportunities cannot change stage.

### FR-OPP-003 — Loss reasons
**Priority:** Must  ·  **Persona:** Victor Osei
**Description:** Know why deals are lost.
**Acceptance criteria**
- Given an open opportunity, when it is closed lost without a reason from the list, then the action is refused.
- Given an open opportunity at any stage, when it is closed lost with a valid reason, then stage = Closed Lost, probability 0.
**Business rule / data:** `Price, Competitor, No Decision, Timing, Product Fit, Churn`.

### FR-OPP-004 — Pipeline and expected revenue
**Priority:** Should  ·  **Persona:** Victor Osei
**Description:** Forecast from the open pipeline.
**Acceptance criteria**
- Expected revenue = amount × probability / 100, rounded to cents.
- The pipeline summary returns, per stage, count, total amount and expected revenue of open opportunities, plus win rate = won / (won + lost) of closed ones.

### FR-OPP-005 — Opportunity types
**Priority:** Must  ·  **Persona:** Sam Rivera, Fatima Al-Sayed
**Description:** Separate new business from renewals and expansions.
**Acceptance criteria**
- Type is one of `New Business, Renewal, Expansion`. Converted leads create `New Business`; the renewal job creates `Renewal` (FR-REN-001).
