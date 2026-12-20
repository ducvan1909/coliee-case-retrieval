# R3.2b.5 · Bàn giao CLI cho AG

Chỉ kiểm offline. Technical gate đạt fixture không mở pilot; operation vẫn BLOCKED_WAITING_AG. Báo cáo AG phải ghi SHA commit đang kiểm trùng commit bàn giao, ba runtime, đường send/recovery, coverage và giới hạn. Không lấy kết quả cũ ở b7305b0 thay cho kiểm cùng code mới.

## Tái hiện ma trận

```powershell
Set-Location '<WORKTREE_codex-r32b-runtime-compat>'
& '<CHECKOUT>/.venv/Scripts/python.exe' -X utf8 -B -m pipeline_v2.experiments.cm4_r32_runtime_compat.openrouter_cli --repo '<WORKTREE>' --assets-root '<ASSET_ROOT>' --metadata-root '<MAIN_METADATA_CHECKOUT>' --output '<NEW_OUTPUT>.json'
```

Output phải chưa tồn tại. metadata-root mặc định assets-root. Nguồn metadata là pipeline_v2/reviews/cm4_r32b2_ag_verification_20261220/CODE_PIN_AUDIT.json và năm PLAN theo plan_path. CLI chỉ lọc controller/tokenizer metadata; không sửa hoặc vận hành run gốc. Cần controller assets cache/tokenizers/qwen38_27b_fp8 và embedding assets/lock đúng hash. Không tải asset hay đọc credential thật. CLI đặt placeholder chỉ trong child đã bỏ environment nhạy cảm, chặn socket/DNS/subprocess và dùng HTTP fixture.

CLI **cố ý trả mã Python 2** vì chưa chứng nhận vận hành. PowerShell có thể ánh xạ process exit thành 1; xem $LASTEXITCODE và JSON. Nghiệm thu kỹ thuật cần technical_status=OFFLINE_MATRIX_VERIFIED, mandatory_unknown=[], metadata_unchanged=true, helper_sources_before=after, cả ba probe OFFLINE_MATRIX_VERIFIED và recovery_status=OFFLINE_RESTART_VERIFIED. status=BLOCKED_NOT_CERTIFIED/operational_status=BLOCKED_WAITING_AG vẫn đúng thiết kế. Không đổi gate để có exit 0.

Schema raw JSON: runtime_results chứa revision, profile_evidence (PLAN/audit path/hash, effective controller), filesystem_before/after và probe. Mỗi probe có 30 trường hợp; giữ mode/status, HTTP count, fitted excerpt count, canonical new refs, delivered delta, cite coverage, context trước/sau, target receipt đúng request ID, native transport receipts, cost_summary, prefix_usage, in-flight và proof state. http_proofs giữ raw_http_body/raw_http_sha256 riêng canonical_body_sha256 cùng binding/attempt/session. Bản MATRIX.json commit lược raw body/context/file rows; raw local được bind SHA trong VALIDATION.json.

Chạy test đầy đủ:

```powershell
$env:CM4_R32_METADATA_ROOT='<MAIN_METADATA_CHECKOUT>'
& '<CHECKOUT>/.venv/Scripts/python.exe' -X utf8 -B -m unittest discover -s pipeline_v2/experiments/cm4_r32_runtime_compat/tests -p 'test*.py' -v
```

## API và recovery contract

Xem openrouter_probe.py làm ví dụ fixture chính xác. Owner tạo transport bằng durable_api_transport(...,max_upstream_retries=0), cài OpenRouterGuard.install_http_fence trước khi công bố transport/Engine và **trước target admission**. Engine.prepare phát admission được guard quan sát; callback send dùng native method/receipt/raw model reply nguyên bản. Guard.send kiểm trước SUCCESS proof; authorize_native cấp đúng một native received write, kiểm lại raw reply, transport metadata và usage. Không chuyển TransportError thành reply thành công.

Restart không được dùng send với admission cũ kể cả journal/attempt bị mất. recover_native chỉ đọc proof và native response còn nguyên, gọi native recover_reply, không POST. Thiếu proof, response không đủ, source/context/session lệch hoặc UNKNOWN phải dừng. Artifact .recovered được kiểm idempotent; không sửa receipt/SQLite/pins, không tự dựng safe failure hay chữ ký. Không dùng các API này để resume measurement thật trong đợt kiểm.

Guard/proof thể hiện evidence có mặt trong request; không cho kết luận đúng ngữ nghĩa. Đối chứng fitter_loss_control cố ý không cài guard: HTTP1, excerpt0, delivery4 là lỗi native kỳ vọng được tái hiện, không phải guard chấp nhận mất evidence. Các positive có guard mới cần success/recovered proof.

## Phần AG độc lập và điều kiện tiếp

Giữ audit cũ, nguồn chỉ đọc và output mới. Theo kế hoạch main 290e81e, đối chiếu 1.733 request, 1.735 attempt, 5.650 lượt ref, sáu malformed, hai retry và năm prefix. Đây là phạm vi được yêu cầu cho AG, không phải số liệu Codex vừa chạy. Tách HISTORICAL_BODY_AUDIT, PINNED_TOKENIZER_REFIT và SIMULATED_HTTP. Thiếu raw HTTP/proof/binding phải ghi UNKNOWN, không tái tạo bằng cách serialize attempt.json rồi gọi đó là bytes thực cũ. Không gọi provider hoặc gửi lại request.

AG ghi commit, nguồn/hashes, coverage, false delivery/false blocking, retry/recovery, quyền cite, state/accounting, CPU/RAM/latency và mọi UNKNOWN. Không dùng fixture PASS hoặc kết quả audit body cũ để tự seal/prepare. Khi hai báo cáo cùng code đạt đủ mục 6.13 trên cả ba runtime, Codex tiếp tục ngay 3b đã được duyệt. Nếu thiếu evidence hoặc cần đổi kiến trúc thì giữ chặn; không tự migration hay mở Advisory.
