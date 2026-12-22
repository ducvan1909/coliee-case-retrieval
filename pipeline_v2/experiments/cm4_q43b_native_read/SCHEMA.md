# Q4.3b isolated native harness

API `probe(spec)` / `run(spec)`; CLI `python -B -m pipeline_v2.experiments.cm4_q43b_native_read probe|run --spec <SPEC> --output <NEW_JSON>` using project .venv. Output must be new inside Q43b package/report. Fixture root must be fresh inside package/local. Pilot is read-only.

Spec: historical_revision=a4544ef, pilot_root, attempt_id, session_id, q43_request_path, q43_sources_path, tokenizer_dir, fixture_root, runtime_code_root, assets_root. Fixture-only inputs use null attempt/session; their native layer is NOT_APPLICABLE, never native PASS.

Probe verifies pinned LOCKED_OUTPUTS raw digest, frozen native DB hash, exact prior-event/admission prefix, snapshot code pins and PLAN pins. Code view is an a4544ef archive with verified snapshot/PLAN byte overlays, not pure a4544ef. Individual pin origins and harness hashes are recorded. Native factory/Engine/schema/fitter/tokenizer/receipt validator/commit remain unmodified.

Worker subprocess globally denies socket/DNS. HTTP mock only accepts exact POST URL and full body/model derived from the frozen native request. Mock usage is local tokenizer-based SIMULATED_LOCAL_USAGE_NOT_PROVIDER. Prefix usage remains historical. No provider call, retrieval, operational prepare/seal/resume or controller on pilot occurs.

Baseline Engine.prepare must match frozen payload and tokenizer fingerprint. admit=True must equal preflight payload/schema/token count. Modeled read must match actual tool enum and current offer window. Native transport crosses the HTTP mock, then native receipt validation and commit run. Native next prepare is followed by an offered non-verdict mock action, receipt validation and commit. Delivery requires successful received request_result, matching successful native receipt and exact source-window coverage; visibility alone is insufficient.

Q43 locator remains unchanged as control. q43b_locator uses separate structural own-note ownership proof; it grants no authority. No-offer historical cases stop before native initialization with zero added text/HTTP and observed admission tokens, not native recomputation.

Metrics separate original request, modeled read, next request and full-native request tokens. Two-request read path versus one original request adds one request. Old source-span loss is measured separately from ref changes; fitter may evict old evidence and is not forced to append. CPU/wall/RSS are local measurements; mock token usage is not provider usage or quality evidence.

Partial/full exact-target mutations, wrong case, missing frozen schema proof and stale receipts are rejection tests before HTTP/commit. They test frozen integrity, not actual native fitter truncation. Actual fitter-cut edge remains UNKNOWN if not exercised at historical caps. Native cite diagnostics inspect authoritative expanded response-schema query-ref eligibility and relation enum plus pre-next packet readiness; these do not establish semantic citation identity, select permission or complete Source Gate readiness. No verdict is invented.

Raw bodies, cloned ledger, source text, stack diagnostics and development trials stay in ignored local/. Failed initialization, timeout and mock rejection trials remain distinct from successful native runs. Resource/pin/blocker layers remain UNKNOWN where reconstruction fails. Checksums are integrity bindings against trusted inputs, not cryptographic authentication of an arbitrary caller-supplied fixture.

Worker stage_timings measure CPU/wall separately for baseline/next prepare,
admission, native transport/HTTP mock, receipt validation and commit. Windows
GetProcessMemoryInfo supplies RSS and lifetime peak when psutil is unavailable.
A separate copied-payload InputPolicy max_payload_tokens=1 probe exercises native
whole-request budget rejection without mutating ledger, pins, historical caps,
or sending HTTP. It is not a partial-fit truncation or historical-cap result.
Timeout paths also verify source hashes after the terminated child.
