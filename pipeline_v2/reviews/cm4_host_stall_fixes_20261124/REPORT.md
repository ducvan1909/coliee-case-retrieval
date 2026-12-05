# CM4 H1–H5 — triển khai và kiểm local, chốt 25/11/2026

Thực hiện [kế hoạch mục 5.7](../../docs/plan/CM4_SOURCE_BOUND_SEARCH_IDENTITY.md#57-kế-hoạch-sửa-năm-lỗi-host-phát-hiện-qua-audit--24112026) theo yêu cầu người dùng. Base checkout `9f75d5a`, cùng các thay đổi runtime/survey trước đó trong working tree; đợt này chưa commit/push. Không inference, embedding, reranker hoặc deploy Modal. Receipt [audit trước sửa](../cm4_host_stall_audit_20261124/findings.json) giữ nguyên; script acceptance mới không ghi đè audit cũ.

## Hành vi đã sửa

| Lỗi | Kết quả sau sửa | Giới hạn giữ nguyên |
| --- | --- | --- |
| H1 — need cha treo sau khi các con phủ hết | Reconcile placeholder context theo union primary decisions sau atomic batch, chuyển parent sang superseded và lưu replacement_refs; final không giữ stale unresolved ID | Không lấy supports/skip/deferred/đã giao làm assessment. Search-needed con vẫn nằm trong queue. Không tự resolve một semantic need độc lập |
| H2 — repair lặp không giới hạn dưới warn | Repair v2 bền qua ledger/restart; lần đầu cho sửa, cùng batch lỗi lặp chuyển single-assessment fallback; lỗi không có fallback dừng no_progress rõ | Warn không mở lại correction. Target/error/input/evidence mới hợp lệ không dùng chung khóa lỗi cũ. Unknown không resend |
| H3 — mất route attribution B | Khi attribution từng nhận nhưng vắng current payload, có route reread trực tiếp; giữ logical requested span, read_mode và cursor khi đổi identity/restart | Revisit không tăng historical coverage, không suy speaker/identity/selection |
| H4 — quote hợp lệ bị xem như recovery | selector_resolution tách trạng thái bind nguồn khỏi semantic uncertainty; valid quote context giữ các quote độc lập | Quote sai/mơ hồ lần đầu vẫn unresolved với suggestions. Cùng failed quote lặp dùng bounded repair, không fuzzy autoaccept hoặc cấm toàn paragraph |
| H5 — ghim lại root no-op | Root hiện hành không còn trong pin enum; host cũng chặn gọi lại, không mutate state/revision | Root vẫn dùng để group qua trang và đọc nguồn. Ref lịch sử không eligible có thể giữ trong context nhưng catalog/guard không dùng nó làm root active |

H1 lưu lineage đúng source_need_ref, stable source ID, decision revision và **context_request_binding của lần yêu cầu**. Revision thuộc từng source ID, vì vậy parent revision 2 có thể được thay bởi các child span IDs mới revision 1 khi lineage chứng minh chúng được chấp nhận sau request đó. Child cũ, link tới parent revision cũ hoặc request generation cũ không được resolve request mới. Lineage chỉ stamp trên quyết định mới được chấp nhận, không retrofit history/consumed snapshots; closure cũ bất biến. `replacement_ref` đơn cũ vẫn được đọc; `replacement_refs` biểu diễn nhiều con.

H2 khóa lỗi theo tool/code/target, canonical refs, actual source intervals/text và phần invalid input ảnh hưởng validation. Repacking cùng bytes, đổi alias/reason/revision hoặc safe whitespace không tạo scope mới. No-selector ở một window khác vẫn là target khác. `correction_allowed=false` cùng `fallback=single_assessment` có thể đi với `retry_allowed=true`: nghĩa là được gọi controller để chọn **fallback**, không được sửa lại batch đã khóa. Fallback áp dụng ở schema/catalog và host guard. Runtime index lấy durable repair events; không dùng quota chỉ lưu RAM.

Nhánh translation và nhánh execution-time provenance đều bỏ ép retry dưới warn. Terminal repair dùng selector và provenance validation để giữ prediction đã được chấp nhận, gắn `partial_tool_input_rejection`; không gọi complete giả hoặc giữ draft chưa validated. Thiếu selector/selector sai shape giữ pending/failure metadata trung thực.

## Kiểm trước–sau

Kết quả code cuối [validation_final.json](validation_final.json): **304/304 CM4 PASS (87,826 s) + 92/92 shared/evaluator PASS (10,739 s) = 396/396**. Hai module mới có 23 ca (15 implementation regressions và 8 acceptance độc lập); Main chạy lại cả hai sau generation-binding cuối. Các số test lớn hơn ở receipt trung gian trước đó có duplicate discovery do import TestCase fixture; count cuối đã loại duplicate import trong module mới. Không dùng số trung gian làm nghiệm thu cuối.

[Preflight cuối](preflight_final.json) namespace `cache/cm4-host-stall-fixes-final-20261125`, `021095.txt [0,927)`: **4.930 input token**, frozen body/schema/count, code binding và raw source hash khớp; 0 controller/embedding/reranker requests. Compile khoảng 190 ms, startup source/index khoảng 36,4 s trong lần kiểm này. Đây không phải benchmark end-to-end hoặc số đo chất lượng.

[acceptance_final.json](acceptance_final.json) từ [verify_fixes.py](verify_fixes.py) kiểm lại cả năm probe audit. H1 parent superseded bởi hai con, final complete trong fixture đã hết work; H2 hai malformed batch không commit gate, restart vẫn giữ fallback và single hợp lệ thực thi; H4 quote branches còn; H5 bypass no-op bị chặn không đổi state; H3 attribution → identity → attribution nhận lại raw mà union coverage không tăng.

Kiểm H3 bổ sung dùng bytes gốc `070847.txt`, SHA-256 `879def1bfa580dd62724a986d9594614b8d0b2709c05b16f923ad2654088af52`; giữ original spans/text/hash. A decision và retrieval vẫn là fixture script, không xác minh liên kết A→B hay quality. Ca budget nhỏ kiểm cursor `[1120,1300)` → `[1300,1480)` → đổi identity → attribution → restart → `[1480,1660)`.

Hai module test mới không import trực tiếp các TestCase fixture khác, tránh unittest discover đếm lặp ca kiểm. Main đã sửa hai helper references còn sót sau thay import rồi chạy lại 23 ca H1–H5; không coi lỗi dựng test là production defect. Tester độc lập trước đó chạy 8 ca, gồm nhánh provenance execution với validator failure được inject; lần kiểm cuối do Main chạy trên code đã freeze. Agent quota hết ở giai đoạn chốt; không đổi model thay thế âm thầm.

[progress_final.json](progress_final.json) chạy lại diễn biến source của pilot 150 lượt: replay ba quyết định model đã ghi trên nguồn/tokenizer thật, natural T04 nhận `[1899,2551)` (652 byte), 6.585 frozen input token; fragment 54 byte + context request mở rộng cùng vùng ở 6.781 token, giữ 1.897 assessed bytes. Không full replay ledger lịch sử hoặc model inference.

## Differential, binding và integrity

Strict script baseline cũ không còn byte-parity vì H3 bổ sung read intent/requested-span metadata và H4 thêm host-only selector guard. Không báo strict parity PASS. [Differential có khai báo](legacy_declared_final_v3.json) kiểm 10 stage từ `0c2da9f`:

- Mỗi target mới được kiểm source/purpose/span và read_mode trước khi bỏ **chỉ metadata H3 mới** để so; derived refs/aliases được map về target cũ thực sự tồn tại.
- Chỉ bỏ `failed_selector_bindings` khi rỗng, không bỏ guard có nội dung. Raw excerpts/coverage/schema/semantic state/selection/context được so; chỉ code binding được loại như phép kiểm cũ.
- Input delta được xác minh từ từng admitted payload bằng fixture counter, không bỏ accounting vô điều kiện. Stage B_open thêm **9 fixture-count token**, lũy kế admission delta 9; không phải số tokenizer production hoặc speedup live.
- Các đường lỗi sửa H1/H2/H4 và reread mới H3 được nghiệm thu bằng regression/acceptance riêng; differential không chứng minh semantic behavior mới tương đương baseline.

[historical_integrity.json](historical_integrity.json) giữ 225 file run/audit/review lịch sử trước kiểm. Regression source-read trước đây tự ghi receipt cũ đã được đổi thành opt-in bằng `CM4_ACCEPTANCE_REPORT_DIR`; full suite mặc định không ghi báo cáo repo. Tất cả receipt mới nằm ở thư mục này; không sửa seal/run lịch sử.

Đã đối chiếu hash cuối: **225/225 file giữ nguyên**. Các preflight `*-20261124`, `*-v2-*` trong đợt này là trung gian trước lineage/generation cuối, không dùng để run với binding hiện tại.

## Phạm vi và vận hành

Production liên quan `engine.py`, `source_gate.py`, `survey_policy.py`, `tool_repair.py`, `passage_review.py`, `runtime_snapshot.py`, `model_view.py`. Encoding mới là selector-resolution metadata, parent replacement lineage/refs, durable repair-v2 và purpose reading state. Nguồn/hash/byte offsets/provenance, consumed query/closure history và output cap/model/reranker giữ contract.

Không có live run sau sửa, kết quả COLIEE, recall/F1, noninferiority hoặc speedup/cost toàn run. Đây là nghiệm thu engineering cho H1–H5, không chứng minh mọi nhánh host không thể lặp. AG phải prepare namespace mới; không resume STOP run hoặc preflight cũ với code binding khác. Không cần deploy lại worker khi API prompt/schema/max_tokens giữ nguyên.

Lệnh local có thể tái hiện:

```powershell
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_host_stall_fixes_20261124/verify_fixes.py
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_host_stall_fixes_20261124/measure_progress.py
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_host_stall_fixes_20261124/run_checks.py
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_host_stall_fixes_20261124/verify_preflight.py cache/cm4-host-stall-fixes-final-20261125
```

`cm4_host_stall_audit_20261124/probe.py` cố ý assert lỗi cũ và ghi receipt lịch sử; không dùng nó để ghi đè `findings.json` sau sửa. Dùng script acceptance mới ở trên.
