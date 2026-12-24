# Reuse and invalidation contract

| Data | Owner and lifetime | Content proof and invalidation | Before-effect condition |
|---|---|---|---|
| Memory proof memo | Worker; one invocation only | Full typed traversal; no memo between requests; changes to any covered field change proof | Compare before use; mismatch blocks, no automatic reseal |
| Runtime and five Engine caches | One session/variant/generation | Keep complete B2 projection, including lazy/guard fields | Both before and after seals remain |
| Source assets and nine native backings | One worker/session | Full native content validation each reuse; backing identity before/after; metadata alone insufficient | Drift rebuilds under full validation or blocks |
| Package and code | Each existing invocation/process | Full existing verification retained | No verified=True token or metadata-only shortcut |
| Durable ledger | Session and exact historical prefix | SHA bytes, exact old SQL rows, continuous correct-session tail | Drift or in-flight blocks |
| Full replay oracle | Session cache, existing cadence | Full structural comparison, existing exclusions only | No removal or frequency reduction |
| Mailbox reply/ACK/pending | Root+session+generation+command | Integrate final B2 repair; exact reply hash/binding; bounded cleanup | No implicit send or retry; foreign pending never removed |

RAM assumptions must be explicit: the worker owns Engine mutations; a protocol lease alone does not prevent an arbitrary writer from changing objects. New proof code must not invoke user reducer/getstate hooks. Container subclasses, cycles, type distinctions, aliases and fallback routes require negative tests. Canonical payload/wire/receipt/ledger hashes do not change.
