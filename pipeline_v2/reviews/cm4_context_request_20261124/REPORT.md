# CM4 — sửa vòng lặp yêu cầu context, 24/11/2026

Run nguồn `cache/cm4-rendered-fit-pilot-20261124-191750` do AG chạy, STOP sau T150. Đợt này chỉ sửa/kiểm local, không inference/deploy; giữ nguyên mọi artifact của run nguồn. [Audit read-only](pilot_audit.json) ghi hash trước/sau cùng từng lượt và usage thật.

## Lỗi và chi phí quan sát được

Không còn packet rỗng: 150/150 lượt nhận raw. Nhưng từ T04–T150, cùng `[1899,1953)` chỉ 54 byte bị cắt giữa từ được đưa lại **147 lần**. Model yêu cầu `need_more_context` vì thiếu phần tiếp theo là hợp lý. Có route mở vùng rộng hơn trong map nhưng host ghi yêu cầu như lỗi quote, không cung cấp progression hợp lý và tiếp tục nhận cùng yêu cầu trên cùng evidence. Không kết luận model hiểu sai luật từ vòng lặp này.

- Auto đọc bị khóa ở mép packet cũ `1953`; sau các quyết định một phần, host lấy suffix `[1899,1953)` thay vì refill đến paragraph end `2551`.
- `need_more_context` không có selector bị đưa qua nhánh quote mơ hồ; feedback nói không xác định được quote dù đây là yêu cầu đọc thêm hợp lệ. Request không tạo việc cung cấp context mới.
- Guard chỉ cảnh báo; đổi revision/reason không phải evidence mới. Run đã tốn **150 controller requests, 865.748 input + 19.676 output token**, không error/retry/unknown; embedding/reranker bằng 0. Riêng 147 request cùng mảnh có **848.652 input + 18.773 output token**.
- Tổng provider latency **2.539,379 s**, observed transport **2.992,026 s**, wall-clock theo trace AG khoảng **3.082,555 s**. Dừng với prediction `null`, chưa retrieval/closure; assessed **1.897/48.346 byte**, exposed **1.951 byte**. Không coi run dừng là tiết kiệm.

## Contract sửa

Auto source reading có logical paragraph scope riêng với cửa sổ packet. Sau quyết định một phần, host refill từ byte còn việc trong scope, tôn trọng skipped spans. Explicit read vẫn đúng khoảng model chọn cho tới khi model yêu cầu thêm context. Không đổi chunk retrieval, model, output cap, reranker hoặc global `LoopGuard=warn`.

`need_more_context` là yêu cầu context hạng nhất: không cần primary quote/ref khi chỉ hỏi context, không settle/approve/no-search; khi có selector hợp lệ vẫn giữ anchor và provenance. Host lưu request lineage riêng, mở rộng đoạn nguồn trước/sau tại admission kế tiếp nếu có thể. Preview không commit, admission chưa là exposure; source receipt mới xác nhận đã giao. Đọc đủ context không tự giải quyết nhu cầu pháp lý. Đóng survey không tự fulfill request còn pending; resume mới tiếp tục survey.

Schema và host chặn lặp **cùng target + cùng actual A evidence**, không dùng reason string hoặc context revision. Target khác trong cùng packet/batch, anchor khác và evidence mới (kể cả ngữ cảnh A bên cạnh) vẫn được xét độc lập. Không chặn toàn bộ quote của paragraph vì một target đã xin context. Fingerprint guard giữ ở canonical dispatch, không lặp lịch sử hash trong input model. Nếu paragraph hết context, offer read/neighbor/blocker phù hợp; không ép model phân loại hoặc tự close survey.

## Kiểm và giới hạn

Bản cuối [validation_final.json](validation_final.json): **281/281 CM4 PASS (118,435 s) + 92/92 shared/evaluator PASS (15,748 s) = 373/373**. Reviewer độc lập chạy lại 14 regression cuối (8,398 s), không còn P1/P2 tái hiện được trong phạm vi này. [Differential baseline](legacy_parity_final.json) giữ exact 10 stage. [Preflight](preflight_final.json) namespace `cache/cm4-context-request-final-20261124` trên `[0,927)` có **4.931 input token**, binding/source/frozen-count verified, **0 controller/embedding/reranker calls**. Compile khoảng 285 ms, startup source/index khoảng 50,2 s trong lần kiểm có contention; không phải benchmark end-to-end.

[progress_final.json](progress_final.json) tái hiện local T01–T03 bằng **quyết định model đã ghi** (không phải gold), remap ref theo exact original span, nguồn `021095.txt` và tokenizer pin. Paragraph 1/2 dùng đúng extents đã ghi trong ledger. Lượt tiếp theo cung cấp `[1899,2551)` với raw 652 byte thay vì 54. Ca fault injection đưa lại đúng fragment cũ và reply T04 thật, rồi yêu cầu context; next packet cũng mở rộng `[1899,2551)`, giữ 1.897 assessed bytes, unresolved còn nguyên. Không gọi provider. Đây là scripted reply replay/fixture retrieval, không phải chạy model hoặc full replay ledger lịch sử.

Frozen input trong hai ca lần lượt **6.585 token** (refill tự nhiên) và **6.720 token** (context request từ fragment cũ), đều dưới 8.500. Preview và admission chưa tăng exposure; không có query retrieval. Browser-only raw rỗng chỉ xuất hiện có chủ đích khi toàn bộ work bị skip/settle, vẫn có hidden read/complete do model chọn và không có tool assessment; không phải lặp fallback rỗng của pilot cũ.

Review độc lập kiểm target/anchor scope, batch atomicity, backward context, dữ liệu mới sau request cũ, closure/resume, receipt boundaries và skip/hidden routes. Các receipt/test count của bản trước giữ nguyên theo lịch sử. Kết quả và binding cuối ghi ở `validation_final.json`, preflight ở `preflight_final.json`.

Chưa có pilot sau sửa, recall/F1 hoặc chứng minh chất lượng suy luận không giảm. Cần AG prepare namespace mới; không resume STOP run hoặc các preflight cũ với binding khác. Không cần deploy lại worker cho thay đổi host này; chưa commit/push.

Lệnh local:

```powershell
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_context_request_20261124/audit_pilot.py
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_context_request_20261124/measure_progress.py
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_context_request_20261124/run_checks.py
```
