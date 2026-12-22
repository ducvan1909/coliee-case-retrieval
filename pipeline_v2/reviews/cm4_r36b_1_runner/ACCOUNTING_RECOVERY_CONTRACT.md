# Accounting and recovery contract

The immutable full descriptor binds query case, search query, need, variant, runtime, historical prefix, PLAN, source, observation and budget. The six sessions share one registry; each native ledger is independent. SQ8 starts from its own historical prefix and never imports trial SQ3 state.

Historical usage is deduplicated across variants and nested SQ3/SQ8 prefixes: 421 requests, including 3 retries, 1,787,459 charged input tokens and 45,129 charged output tokens. These are inherited charges, not a new allocation. New fixture groups are reported separately and their inherited history must not be summed together. Reservations and actual known mock receipt usage persist across processes. Unknown exposure is retained, not refunded. Cached-token/live-price fields absent from evidence remain unknown.

| Durable boundary | Required behavior |
|---|---|
| INTENT before admission | Reservation persists; missing proof becomes UNKNOWN; no automatic execute/retry |
| SENDING before a known response | No resend; only exact durable response proof permits receipt reconstruction |
| RECEIVED | Verify session/native request/payload/guard/SDK proof and native prior head; commit existing response without HTTP |
| Native action committed, registry uncommitted | Verify recognized native suffix and identical stored response; finish registry commit without reapplying action |
| Registry committed, session terminal marker missing | Read native workflow proof; reconcile terminal marker without HTTP |
| Timeout or missing response proof | UNKNOWN; retain root and reservation, block execute; repeated resume cannot dispatch |
| STOP | Block new dispatch; retain evidence and permit no-send reconciliation |
| Missing registry, modified binding/code/input/seal | Refuse; do not rebuild/reset the registry |
| Concurrent workers | Package lease excludes a second coordinator; durable registry checks independently bind attempts |

Native accepted action success, accepted candidate conclusion and search-query workflow terminal are separate facts. Exhausting a scripted step allowance never creates COMPLETE. Valid unresolved conclusions can produce a legal partially_resolved workflow terminal. Supplementary fixtures establish that protocol path on both runtimes without claiming semantic citation accuracy.

Real provider transport, campaign lifecycle, operational budget policy, quality validation and deployment are outside this prototype. operational_ready is always false.
