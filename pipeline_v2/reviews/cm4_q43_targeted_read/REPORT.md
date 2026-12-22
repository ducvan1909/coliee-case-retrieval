# Q4.3 — Targeted Evidence Read Prototype

Ngày kiểm: 22/12/2026. Base `93fe56c04d7d6d4cd84088fdd41648a4fcc27702`, nhánh `codex/review-quality`. Hướng dẫn tại main `837980a`; runtime tham chiếu `a4544ef`. **Đạt nghiệm thu prototype offline; chưa có bằng chứng tăng TP hoặc cải thiện quyết định model.**

## Kết quả chính

Prototype chạy được qua API và CLI, tái sử dụng Whole Query Case Source Index. Nó kiểm byte nguồn và quyền khai báo, tìm thân footnote/citation introduction/antecedent, rồi chạy fitter và receipt mô phỏng tách biệt. Không thay đổi runtime, Survey, prompt vận hành, extractor, Case Profile, Advisory, guard hay pins. Không gọi provider, retrieval, prepare hoặc resume.

Benchmark gồm **5 snapshot lịch sử được dựng thành input cho mock cách ly và 15 fixture**, không phải continuation của pilot. `HISTORICAL_MATRIX.csv` giữ đầy đủ 10 tổ hợp cặp–variant: hai CONTEXT của query case 024310 chưa kết luận, ba BASELINE của query case 028250 ngoài shortlist. Không dựng snapshot quyết định giả cho năm tổ hợp này.

| Query case → candidate case | Snapshot | Tìm thấy | Quyền bổ sung | Delta token DTO sau mock fit |
|---|---|---|---|---:|
| 024310 → 064454 | BASELINE | Footnote 1, body `[1771,1835)` | Window `[1641,1854)` | +92 |
| 024310 → 092108 | BASELINE | Cùng footnote body | Cùng window | +92 |
| 028250 → 003821 | CONTEXT | Prefix câu dẫn `[15693,15814)` | Không có offer bao trùm đích | 0 |
| 028250 → 004608 | CONTEXT | Cùng prefix cấu trúc | Không có offer bao trùm đích | 0 |
| 028250 → 063754 | CONTEXT | Cùng prefix cấu trúc | Không có offer bao trùm đích | 0 |

### Footnote 1 và bốn nguyên tắc

Ở snapshot 024310 → 064454, ref `r4` đã chứa đủ bốn nguyên tắc và dấu `[see footnote 1]` tại `[1034,1050)`. Nội dung gồm giới hạn phạm vi hiểu biết của bên hỏi, không biến cross-examination thành discovery, vấn đề ambiguity và bias của expert affiant. Prototype giữ nguyên `r4`, đồng thời giữ các ref cũ khác, kể cả đoạn trích ở paragraph [4].

Nội dung thân footnote dài **64 byte**, có reporter `C.P.R.(3d) 225` và pinpoint `p. 229`; đây là thông tin phân biệt bổ sung so với đoạn trích paragraph [4] có `p. 299`. Tên án vẫn bị che. Chưa đủ căn cứ chỉ từ footnote để kết luận candidate case nào là án được viện dẫn, hoặc ai là chủ thể lập luận.

Offer thật đang có trong frozen menu là cả window **213 byte**. Prototype đọc window này, không tự tạo quyền chỉ đọc 64 byte body. Có **149 byte ngoài body**, gồm kết luận, editor và định dạng footer; đây là chi phí context phụ, không được tính toàn bộ là evidence liên quan. Token DTO: **869 → 961** cho 064454; **1037 → 1129** cho 092108. Không mất ref/text cũ ở cả hai.

Frozen host flag ghi `previously_delivered=true`, `currently_visible=false`, `read_mode=revisit`. Vì vậy đây là **đưa lại context chưa có trong payload hiện tại**, không chứng minh evidence chưa từng được model đọc, cũng không có byte nguồn mới duy nhất. Prototype không đưa ra verdict mới. Hai CONTEXT tương ứng còn pending, không suy kết quả từ BASELINE sang CONTEXT.

### Nhóm 028250

Source Index giúp lấy câu dẫn xuyên dòng trong cùng paragraph. Marker citation `[15814,15832)` nằm ngoài child excerpt `[17235,18252)` của frozen gate nhưng trong parent paragraph `[15687,18495)` đã khai báo. Benchmark dùng parent này làm liên kết **context bổ trợ**, không coi đó là binding citation–candidate case hay semantic subject đã được chứng minh. Câu dẫn vốn đã có trong evidence lịch sử; việc tìm thấy nó không chứng minh thông tin mới.

Không có bounded offer hiện hành bao trùm prefix đích, nên cả ba ca dừng ở `NO_PERMISSION`, không append text, không receipt. Điều này không chứng minh thiếu quyền đối với mọi loại evidence khác. Các candidate case vẫn là ID riêng; đoạn trích giống nhau, chung tác giả hoặc dẫn gián tiếp không tự tạo identity equivalence hay lý do loại.

## Contract và ranh giới tin cậy

`SCHEMA.md` mô tả API. Scope gồm query case, need, search query, candidate case, variant, session và cutoff. Marker phải là byte nguồn chính xác, nằm trong một ref cũ được khai báo thuộc need. Hash toàn nguồn, UTF-8 offsets và source role được kiểm; nguồn không được normalize.

API nhận `EXPLICIT` binding và grants từ caller như **attestation phía host**. Nó không chứng thực quyền vận hành. Với input lịch sử, benchmark kiểm manifest/payload/schema/excerpt hashes, nguồn seal, cutoff, frozen tool enum giao với reading options, và dùng `span_bytes` thực tế của offer. `requested_span` không được dùng làm quyền. Native request ID và attempt ID giữ trong metadata tái hiện.

Không có offer phù hợp thì chỉ sinh `read_request_needed` phía host. Model DTO chỉ có `excerpts:[{ref,text}]`; hash, offsets, scope, provenance và telemetry không nằm trong DTO. Toàn bộ result JSON là artifact host, **không được gửi nguyên object cho model**.

Các tầng riêng: `FOUND` → `AUTHORIZED` → `FITTED` → `SIMULATED_DELIVERED` → `CITABLE`. Fitter chỉ là cap byte fixture: drop phần mới trước, giữ nguyên baseline. Nếu evidence cũ đã vượt cap thì ghi `UNFIT_OLD_EVIDENCE_MOCK`; không gọi đó là fit thành công và không tạo receipt.

Receipt mô phỏng bind scope, source, grant, offered span, ref mới, text và toàn DTO sau fit. Đoạn bị cắt, không được cấp quyền hoặc không emit receipt không đủ điều kiện mock cite. Checksums kiểm tính nhất quán của trusted result; không phải chữ ký chống caller sửa đồng thời result và receipt. `MOCK_CITABLE_UNDER_DECLARED_FIXTURE_POLICY` không thay quyền cite thật, Source Gate hoặc packet readiness.

## Độ phủ và lỗi còn lại

`BENCHMARK.csv` ghi từng ca, spans, stage, bytes và token trước/sau mock fit. `LOCATOR_REFERENCE.csv` giữ expectation riêng, không đưa vào thuật toán. Các fixture bao gồm trích gián tiếp, hai candidate case có cùng text nhưng khác quyền, duplicate note number, heading không body, quoted marker, target thuộc quoted case, inferred need, UTF-8, thiếu quyền và mất phần mới khi fit. Unit tests bổ sung sai nguồn/hash, scope/grant stale, partial offer, receipt mutation và bảo vệ file CLI.

Tổng **14 FOUND, 5 UNKNOWN đúng expectation, 1 bỏ sót đã biết**: footnote hợp lệ của chính query case chứa quotation bị guard bảo thủ giữ UNKNOWN. Đây là giới hạn recall cần giữ công khai. `wrong_target_confirmed=0` chỉ là không sai ở **hai literal body lịch sử được kiểm chính xác**; không phải chứng minh precision ngữ nghĩa trên 20 ca hay F1 COLIEE. Ba prefix lịch sử chỉ được đánh giá cấu trúc. Không dùng gold hoặc case ID làm điều kiện trong `core.py`; danh sách focus chỉ chọn input benchmark theo kế hoạch.

## Token, CPU và RAM

Tokenizer pin local đã khớp assets và fingerprint admission `a5172a8241c13aaa08c02be47ac9a74706e980ef66ef65c67a7c6778ea6e9343`. `TOKENIZER.json` lưu hashes/version. Token đếm trên canonical serialized **excerpts DTO**, không gồm chat template, tool schema hoặc toàn provider body. Full-provider token và exact runtime fitter đều **UNKNOWN**. Không khởi tạo controller trên pilot thật để lấp khoảng thiếu này.

Mỗi ca đo 5 lần `execute`, có build Source Index trong mỗi lần; đo tracemalloc riêng. Median wall: 024310 khoảng **4.07–4.41 ms**, 028250 khoảng **38.51–39.07 ms**. CPU median lần lượt **0 ms** và **46.875 ms**; số 0 do độ phân giải process clock Windows, không có nghĩa không tốn CPU. Tổng 100 lần gọi: **0.7333 s wall**, **0.703125 s CPU**. Python traced peak tối đa **1,214,056 byte**. RSS cuối process **109,957,120 byte**, process peak **165,527,552 byte**, bao gồm tokenizer và toàn benchmark; không phải RAM tăng riêng của module. Raw samples nằm trong `TIMINGS.json`. Không có provider/network latency hay inference usage mới.

## Kiểm tra, provenance và khóa đầu ra

Main và tester_advanced độc lập kiểm bản cuối: **22/22 Q4.3 tests + 13/13 Source Index tests PASS**, không skip. Tester replay **20/20 result objects chính xác**, kiểm CLI thật trên snapshot 024310 → 064454 với output tạm. Main chạy `verify.py`: 20/20 replay, old refs giữ nguyên, DTO chỉ ref/text, receipt/stages hợp lệ; **21 file pilot đọc vào giữ nguyên hashes**. Một lỗi target trong quoted container đã được tái hiện, sửa và kiểm lại trước khi đóng bản cuối.

Nguồn pilot chỉ đọc `E:/r3b/p`. LOCKED_OUTPUTS từ `0d1d5b4` có SHA256 `878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004`; loại artifact alias lỗi theo hướng dẫn. `INPUT_HASHES.json`, `BINDINGS.json`, `VERIFICATION.json`, `TEST_RESULTS.json` và `OUTPUT_CHECKSUMS.sha256` là gói đối chiếu. Raw REQUEST/SOURCES/RESULT có text nguồn nằm trong `local/` bị ignore; benchmark có thể tạo lại. File `.bin` trong inventory là storage ID, không được coi là raw source hash.

Không đọc kết quả mới Q4.4/R3.4; đây là triển khai dựa trên kế hoạch và audit Q4.1 đã biết, không gọi là đánh giá mù. Chỉ sửa hai thư mục Q4.3; không sửa CM4_CURRENT vì scope ghi cụ thể hai thư mục. Main tổng hợp cập nhật trạng thái chung sau bàn giao.

## Đề xuất tối thiểu cho bước được duyệt sau

Giữ locator phía host và cơ chế abstain; kết nối nó với bounded offer thực, fitter đúng phiên bản và delivery receipt thật trước khi xem xét runtime integration. Cần bằng chứng container ownership để giảm bỏ sót own footnote có quotation; không bỏ guard chỉ để tăng recall. Với nhóm 028250, cần xác minh semantic need–citation association và contract quyền đọc phù hợp thay vì tự mở parent paragraph. Phần model-facing chỉ nên là evidence nguyên văn cần thiết đã được cấp quyền/fit/delivery, không verdict hoặc identity suy ra bởi CPU. Đây là đề xuất, chưa triển khai Q4.4/R3.4 hay policy mới. Dừng sau Q4.3.
