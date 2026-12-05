# Future decision workflow (not implemented)

Any later action path must use **preview → approval → execution → verification**. This slice contains no approval, execution, campaign, budget, billing, or GA4 configuration mutation endpoint.

- Preview is read-only, bounded, expiring, tenant/account-bound, and records provider preconditions and a content digest.
- Approval is explicit human consent bound to an authenticated identity, tenant, account, exact preview digest, allowed operation, and expiry. Consent scope is narrow; UI identity alone is not a security boundary.
- Before execution, recheck provider preconditions and permissions. Atomically claim approval and reserve any authorized budget to prevent replay or concurrent overspend.
- Treat timeout or lost response as an unknown provider outcome. Do not blindly retry; reconcile provider state before any retry or reservation release.
- Verify by reading provider state after execution, compare it with the approved preview, and retain sanitized audit evidence. Never claim success from an accepted request alone.

Production design must specify durable atomic claims/reservations, identity authorization, secret handling, recovery and operator escalation before implementation.
