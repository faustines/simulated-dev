# 01 — Lead Management

### FR-LEAD-001 — Lead capture
**Priority:** Must  ·  **Persona:** Maya Chen (Marketing)
**Description:** Capture inbound and outbound leads with the minimum data sales needs to follow up.
**Acceptance criteria**
- Given a lead with last name, company and a valid email, when it is created, then it is saved with status `New`.
- Given a lead missing last name, company or email, when it is created, then it is rejected with a validation error naming the missing field.
- Given a lead whose source is not in the allowed list, when it is created, then it is rejected.
**Business rule / data:** allowed sources: `Web, Event, Referral, Partner, Outbound`. Email must contain `@` and a dot after it.

### FR-LEAD-002 — Duplicate detection
**Priority:** Must  ·  **Persona:** Maya Chen, Raj Patel
**Description:** Stop the same person entering the funnel twice.
**Acceptance criteria**
- Given an open lead (not Converted/Disqualified) with email `a@x.com`, when a lead with `A@X.com` is created, then it is rejected as a duplicate.
- Given an existing contact with email `a@x.com`, when a lead with that email is created, then it is rejected as a duplicate.
- Given a disqualified lead with that email, when a new lead is created, then it is accepted (re-engagement).

### FR-LEAD-003 — Lead scoring and grade
**Priority:** Must  ·  **Persona:** Maya Chen, Raj Patel
**Description:** Score each lead 0–100 so reps work the best leads first.
**Acceptance criteria**
- Given a Referral lead from a 1,500-employee company with budget and a VP title, when it is scored, then score = 30+30+20+20 = 100 and grade `A`.
- Given a Web lead from a 20-employee company, no budget, title "Analyst", when it is scored, then score = 15+5 = 20 and grade `D`.
- The score is recalculated whenever scoring fields change and never exceeds 100.
**Business rule / data:**
| Factor | Points |
|---|---|
| Source | Referral 30 · Partner 25 · Event 20 · Web 15 · Outbound 10 |
| Employees | ≥1000: 30 · ≥200: 20 · ≥50: 10 · otherwise 5 |
| Has budget | 20 |
| Title | contains Chief/CEO/CFO/CTO/VP: 20 · Director/Head: 10 · otherwise 0 |
Grade: A ≥ 70 · B ≥ 50 · C ≥ 30 · D < 30.

### FR-LEAD-004 — Territory routing (round robin)
**Priority:** Must  ·  **Persona:** Elena Rossi (Sales Manager)
**Description:** Assign each new lead to a rep in the lead's region, in turn.
**Acceptance criteria**
- Given region `NA` has reps [Raj, Ana], when three NA leads are created, then they are owned by Raj, Ana, Raj.
- Given a lead whose region has no reps, when it is created, then it is owned by the `Unassigned` queue.
**Business rule / data:** regions: `NA, EMEA, APAC`.

### FR-LEAD-005 — Qualification
**Priority:** Must  ·  **Persona:** Raj Patel
**Description:** Reps work a lead and decide whether it is a real opportunity.
**Acceptance criteria**
- Allowed transitions: `New → Working → Qualified | Disqualified`, and `New → Disqualified`.
- Given a lead, when it is disqualified without a reason, then the action is refused.
- Given a `New` lead, when it is set to `Qualified` directly, then the action is refused (must be worked first).
**Business rule / data:** disqualify reasons: `No Budget, No Authority, No Need, Bad Timing, Competitor, Spam`.

### FR-LEAD-006 — Lead conversion
**Priority:** Must  ·  **Persona:** Raj Patel
**Description:** Turn a qualified lead into the records sales works on.
**Acceptance criteria**
- Given a `Qualified` lead, when it is converted, then an Account (matched by company name, case-insensitive, or created), a Contact and an Opportunity (stage `Prospecting`, type `New Business`, owner = lead owner) are created and the lead becomes `Converted` with links to all three.
- Given a lead that is not `Qualified`, when it is converted, then the action is refused.
- Given an account named "Acme Corp" already exists, when a lead for "ACME corp" is converted, then no second account is created.
