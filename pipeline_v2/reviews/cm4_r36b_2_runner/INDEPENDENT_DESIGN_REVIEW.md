# Independent design and prototype review (not final acceptance)

Main transcribed findings from tester_advanced `/root/r36b1_final_review`, which worked read-only and did not modify production files.

The initial prototype had three confirmed defects: its cache projection used incomplete RunState.snapshot(), cleanup happened after releasing the owner lease, and historical runtime import preceded fixture verification. The implementer changed the seal/oracle to full RunState fields with unambiguous typed keys, moved cleanup under the lifetime owner lease, and validated fixture/catalog/runtime/adapter bindings before historical import. A later startup finding was fixed with early owner acquisition, STARTING state and a durable unresolved-startup gate. The reviewer independently reran 21 then-current small tests PASS; this is intermediate evidence, not a final-code test count.

The reviewer accepted the separate ledger-snapshot status design if it binds the authoritative registry attempt/reservation state, raw DB bytes and snapshot body, holds quiescence, rejects stale/torn proof and declares source_integrity_current=NOT_CHECKED and execute_allowed=false. Normal full status and execute must retain their full checks. Aggregate and session-only timing must be reported separately.

The reviewer traced pinned resource classes in ex638 and exa25 and found eight implementation files byte-identical. For the planned post-smoke optimization, a retained-backing identity inventory may replace the newly introduced whole-asset-root identity walk only under all of these constraints:

- The actual retained SparseBM25.db must have exactly the expected main database from PRAGMA database_list, matching reader.database, with no unexpected attachment or active WAL/journal.
- The actual channels must be exactly case/passage × indices/values/offsets/cases: eight memmaps. Inventory their actual filename and compare to the approved .npy paths.
- SourceTools and query tools retain RAM/borrowed objects, not additional asset handles. The factory's NoSearch hybrid session must remain None.
- Tokenizer and template are constructed from bytes/strings (Tokenizer.from_str / template.from_string); they retain no backing asset file in this pinned implementation.
- Initial identity is captured after validated construction, checked before and after every reuse's full native validators. Identity change closes the cached Engine before rebuilding or blocks. Unknown structure fails closed.
- Every full content hash, code pin, fresh SourceTools/MapFirst/query_start check remains at the original frequency. This inventory does not replace asset content validation.

This is a closure proof for these pinned classes, not a generic OS handle discovery mechanism. Atomic replacement and unexpected attachments/mapping structures still need negative tests after implementation. A stranded STARTUP gate after an unproved child death remains a fail-closed limitation and must not be deleted to force progress.

Final acceptance still requires final-code native cold/warm/restart parity, both schedules, recovery, resource measurements and independent final review.
