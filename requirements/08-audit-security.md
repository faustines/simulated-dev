# 08 — Audit and Security

### FR-AUD-001 — Audit trail
**Priority:** Must  ·  **Persona:** Grace Kim (Admin), Fatima Al-Sayed
**Description:** Every change can be traced to who, what and when.
**Acceptance criteria**
- Every create or status change of Lead, Account, Contact, Opportunity, Quote, Contract, Subscription and Termination writes an audit entry with sequence number, date, actor, entity type, entity id, action, and before/after values of the changed fields.
- Audit entries cannot be edited or deleted through the application.
- The audit log can be filtered by entity id and by FR tag.

### FR-AUD-002 — Roles and permissions
**Priority:** Must  ·  **Persona:** Grace Kim
**Acceptance criteria**
| Action | Allowed roles |
|---|---|
| Create / qualify / convert lead | Marketing, SalesRep, SalesManager, Admin |
| Create quote, submit quote | SalesRep, SalesManager, VPSales, CSM |
| Approve quote (SalesManager tier) | SalesManager, VPSales |
| Approve quote (VPSales tier) | VPSales |
| Request / withdraw termination | CSM, Finance, Admin |
| Run data migration | Admin |
- Given an actor whose role is not allowed, when they attempt the action, then it is refused with a permission error and nothing changes.
