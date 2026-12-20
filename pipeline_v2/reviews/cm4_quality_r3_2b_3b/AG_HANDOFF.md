# R3.2b.3b — bàn giao kiểm độc lập cho AG

Chỉ Codex fixture/mock. Chưa prepare, seal hoặc execute campaign thật. AG phải nghiệm thu cùng commit và kiểm tài sản tại máy vận hành trước khi dùng profile NATIVE. Không dùng fixture TEST_NATIVE, snapshot/refit lịch sử hoặc báo cáo R3.2b.5 làm quyền delivery cho request mới.

## Điểm vào

PowerShell, tại checkout nhánh `codex/r32b-runtime-compat`:

```powershell
$python = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
$module = 'pipeline_v2.experiments.cm4_r32_multiworker'
& $python -X utf8 -B -m $module --help
```

Trên Windows dùng root pilot/journal ngắn (đã tái hiện WinError206 với đường dài); dùng thư mục đầu ra test ngắn và nằm ngoài thư mục nguồn. Controller checkout cần có đủ Git object của ba commit lịch sử.

Mỗi lệnh controller mở đúng ba process cách ly, giữ nguyên runtime trong suốt đời process. Registry tuần tự hóa egress; ba process cung cấp isolation, không tuyên bố gửi song song. `status/resume` trả một object accounting toàn pilot, không cộng ba bản sao. Registry/state vẫn bền vững khi controller kết thúc. Không copy root đã hoạt động sang đường dẫn khác. `physical_root`, runner/environment, PLAN, prefix, source và receipt được ràng buộc với root/session.

## Runtime specification

AG cung cấp JSON object, ba khóa là full commit dưới đây. Mỗi giá trị có `executing_root`, `assets_root` (đường dẫn tuyệt đối) và `code` (nguyên mapping `manifest.code` từ PLAN của nhóm đó). Cả hai root phải chứa đúng byte đã pin; executing root còn phải khớp toàn bộ Python source của commit. Không thêm/bớt/sửa pins để làm preflight đạt.

| Runtime | Query case | Số phiên |
|---|---|---:|
| 638ebda3692a0a97057db63a38004526883d7a71 | 024310.txt, 053591.txt | 4 |
| a250c887cd636630c6b33bcf67c2e17d1c06d528 | 016438.txt | 2 |
| fcd2e0ffeab91742978bb5a20b3db72934b0a77c | 038947.txt, 028250.txt | 4 |

Ví dụ cấu trúc một giá trị: `{"executing_root":"<checkout>","assets_root":"<assets-checkout>","code":{"<frozen-path>":"<original-sha256>"}}`. Không đưa credential vào specification. Asset tokenizer/controller/embedding, corpus và sparse index phải khớp PLAN; không sửa runtime lịch sử.

Policy JSON chỉ nhận `profile`, `model`, `max_requests`, `input_token_cap`, `output_token_cap`. Vận hành dùng `profile=NATIVE`, model đúng PLAN, caps không đổi. `max_requests` là giới hạn request mới **mỗi session**, không phải quyền cấp lại ngân sách cũ hoặc ngân sách chung mới. Counter/reservation nằm trong registry; prefix giữ usage gốc và tính một lần theo prefix_id. AG chốt giới hạn trong phạm vi đã duyệt, giữ nguyên budget runtime từ PLAN. Không chỉnh policy sau prepare.

## CLI vận hành dành cho AG

Các placeholder phải được thay bằng artifact đã kiểm độc lập; các lệnh dưới chưa được Codex chạy trên dữ liệu thật.

```powershell
& $python -X utf8 -B -m $module prepare --adapter '<cm4-b2-pool-scored-v1.json>' --selectors '<cm4-b2-pool-state-probe-v2.json>' --policy '<policy.json>' --runtime-spec '<runtime-spec.json>' --data-assets-root '<capture-assets-root>' --output '<fresh-pilot-root>'
& $python -X utf8 -B -m $module preflight --root '<pilot-root>'
& $python -X utf8 -B -m $module verify --root '<pilot-root>'
& $python -X utf8 -B -m $module seal --root '<pilot-root>'
& $python -X utf8 -B -m $module status --root '<pilot-root>'
& $python -X utf8 -B -m $module execute --root '<pilot-root>' --session-id '<MANIFEST.sessions[].session_id>'
& $python -X utf8 -B -m $module resume --root '<pilot-root>'
& $python -X utf8 -B -m $module stop --root '<pilot-root>'
```

`execute` thực hiện tối đa một request controller của session; không phải vòng lặp campaign. AG điều phối session trong 5 query case đã duyệt, mỗi cặp dùng cùng runtime. Không mở search query thứ hai. `verify/preflight` kiểm boundary ban đầu và proof bất biến; sau khi có tiến triển dùng `status` và `resume`, không tái chuẩn bị prefix hoặc thay proof ban đầu. `stop` ghi STOP chung, không hủy được HTTP đã rời process. Theo dõi journal/in-flight trước khi kết luận đã dừng.

## Recovery và blocker

Một registry SQLite dùng khóa writer liên process cho mọi worker. Khóa request gồm session_id và native request ID: hai biến thể có thể có cùng native request ID ở một bước giống nhau, nhưng receipt/state/usage vẫn thuộc hai session riêng. Không alias hoặc gộp chi phí chỉ theo native request ID. Reservation/counter được commit trước admission; request chưa SUCCESS chặn egress toàn pilot. Resume chỉ đối soát receipt/proof đã có, không gửi HTTP lại. UNKNOWN phải giữ UNKNOWN khi chưa đủ bằng chứng. Crash giữa action có thể giữ RECEIVED/SENDING với `Receipt commit incomplete`; giữ nguyên và bàn giao, không replay action. Không xóa registry/WAL/journal, không sửa head, không chép receipt giữa session, không đánh dấu safe_failure bằng tay. Mất registry, sai root/source/PLAN/pins/import, thiếu proof hoặc receipt mâu thuẫn: dừng trước egress và trả evidence cho Codex.

Giữ `MANIFEST.json`, `PREFLIGHT*.json`, `SEALED.json` nếu có, `registry.sqlite3` cùng WAL/SHM và lock, `sessions/<id>/native/`, `transport/openrouter_requests/`, `attempts/` gồm guard proof/error/receipt và prefix nguyên gốc. Dùng SQLite backup nhất quán khi cần bản sao; không dùng bản sao làm root execute. Ghi UTC, full commit, query case, search query, variant, session/attempt/request/call ID, checkpoint cuối, toàn bộ usage/cost/reservation kể cả lỗi/retry/unknown. `status.accounting.cost_usd=UNKNOWN` không phải chi phí bằng 0; xem native transport subtotal và prefix riêng.

## Tái hiện fixture

Không dùng lệnh fixture với campaign thật. Fixture chỉ đọc metadata cấu hình và asset tokenizer khớp hash, tự tạo corpus/ledger/query case tổng hợp; HTTP leaf giả chặn socket.

```powershell
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_multiworker.fixture --output '<fresh-synthetic-dir>' --repo '<this-supplemental-checkout>' --assets-root '<verified-local-assets-root>'
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_multiworker.tests.worker_matrix --pristine '<fresh-synthetic-dir>/pilot' --output '<fresh-matrix-dir>'
& $python -X utf8 -B -m pipeline_v2.reviews.cm4_quality_r3_2b_3b.rehearsal_registry --pristine '<fresh-synthetic-dir>/pilot' --output '<fresh-short-registry-tests>'
& $python -X utf8 -B -m pipeline_v2.reviews.cm4_quality_r3_2b_3b.rehearsal_static --fixture-checkout '<donor-checkout-at-2e852b4>' --output '<fresh-synthetic-static-tests>'
& $python -X utf8 -B -m pipeline_v2.reviews.cm4_quality_r3_2b_3b.rehearsal_prepare '<fresh-synthetic-dir>/pilot' '<fresh-synthetic-prepare-tests>'
& $python -X utf8 -B -m unittest discover -s pipeline_v2/experiments/cm4_r32_multiworker/tests -p 'test_*.py' -v
```

Không gọi `refresh_pristine_binding` trên artifact vận hành; đây chỉ là helper phát triển fixture chưa có attempt. Không dùng clone fixture để resume campaign.

Static adapter/state/setup và native prepare assembly được kiểm riêng. Lệnh assembly dùng staging tổng hợp thay core.setup; full CLI prepare đã kiểm nhánh từ chối allowlist bằng adapter tổng hợp. AG vẫn phải kiểm đường prepare đầy đủ với nguồn vận hành đã duyệt; không suy READY từ các test tổng hợp này.
