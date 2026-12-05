# M3 source tools independent test report

Date: 2026-11-11

## Results

- Final frozen production hashes verified: `source_tools.py` `1914e91d0748acc486c0eb5603ce4aeee7e8ffd6dbe70eaf4734bb033d14388d`; `m3_search.py` `5b6e4ef22c4bb02637746fed937541c37dfc5decc139193f92b6f6dd7f6b2ea3`; `m3_search.json` `d8366bd909b40b4cb4894efdf83808a8b9ffd6d7995ab0b45ab8a936a8ce44a0`.
- `.venv/Scripts/python.exe -m unittest pipeline_v2.tests.test_m3_source_tools -v`: PASS, 13 tests.
- `.venv/Scripts/python.exe -m unittest pipeline_v2.tests.test_m3_hybrid_dense -v`: PASS, 8 tests after the fixture portability correction below.
- CLI controlled error smoke: PASS. A mocked session raised after argument parsing and initialization; CLI returned exit 2 with valid error JSON including `phase`, `cli_request_id`, `internal_cli_seconds`, `session_initialization_seconds`, and `model_requests: 0`.
- Main's prior combined regression had 1 error in `test_embedding_failure_leaves_request_with_unknown_tokens_in_ledger`: `sqlite3.OperationalError: unable to open database file`. The fixture assigned `Path(temp)` directly; on Windows the temporary directory can use an 8.3 path, while production `_query_embedding` requires `directory.resolve() == directory` before creating the ledger. The test now assigns `Path(temp).resolve()`, matching `HybridSession.__init__` behavior. This is a test fixture correction; production code was not changed. The previous failure evidence remains in `m3_completion_v1/regression_stderr.txt`.
- The new direct-open regression initially failed for literal `search_case`, phrase, and identity (3 subtests) with `TypeError: SourceToolsSession.open_source() got an unexpected keyword argument 'intersecting_handles'`; lexical `search_case` passed. After production moved `intersecting_handles` to hit-level metadata and left accepted arguments in `open_ref`, the updated 13-test source-tools module passed, including direct `open_source(**hit['open_ref'])` for all four channels.

## Source-tools coverage

Hermetic injected-snapshot tests cover Unicode full casefold with whole-codepoint mapping (including `ß`, `İ`, and `ﬁ`), partial-fold rejection, CRLF/BOM, cross-unit and overlapping/repeated matches, cursor continuation and query/scope/logical-tool binding, strict bool version rejection, raw source drift/missing-source invalidation, query-case eligibility, open-source pagination and UTF-8 progress, interval deduplication and hit mapping, source-order fragments, and preservation of M1 heading/whitespace metadata.

The test validates protocol and deterministic local behavior against fixtures. It does not establish semantic case-link quality, COLIEE performance, or gold-label agreement. Main owns bounded corpus acceptance; this report does not claim it.
