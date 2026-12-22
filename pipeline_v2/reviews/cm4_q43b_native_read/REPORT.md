# Q4.3b — Native Targeted Evidence Read

Kiểm ngày 22/12/2026 trên `codex/review-quality`, base `3f428068f0756ee9a40abd1a989656bcd6027c74`. Kế hoạch main `0b75d9e`. Chỉ thêm hai thư mục Q4.3b; prototype Q4.3, runtime vận hành, prompt, guard, pins và dữ liệu pilot giữ nguyên.

**Native fitter và delivery mô phỏng hoạt động ở hai snapshot ưu tiên. Chưa đủ căn cứ đề nghị tích hợp vận hành:** ca 064454 mất evidence cũ trong request tiếp theo; quyền cite toàn lifecycle và ảnh hưởng identity/verdict chưa được chứng minh. Không inference, retrieval mới, prepare campaign hoặc resume.

## Phạm vi thực sự được kiểm

Harness chạy subprocess từ code view cách ly: archive commit tham chiếu `a4544ef`, overlay đúng bytes theo 53 binding của mỗi snapshot và toàn bộ PLAN code pins. Hai snapshot query case 024310 khớp views `ex638/as638`; ba snapshot query case 028250 khớp `exfcd/asfcd`. Không coi archive thuần `a4544ef` là đủ: sáu binding của primary snapshot khác commit tham chiếu. Digest và origin từng file được xuất trong `NATIVE_BINDINGS.json`.

Builder/probe kiểm LOCKED_OUTPUTS từ `0d1d5b4`, SHA256 `878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004`. Ledger native được mở `mode=ro&immutable=1`, kiểm hash trong tập đã khóa, đối chiếu nguyên prefix trước admission và chính admission. Nối theo query case, need, search query, candidate case, variant, session, native request ID và attempt ID; không nối chỉ theo alias. Hash mới ghi ở lúc đọc không thay thế hash seal.

Fixture có ledger riêng, chép prefix trước quyết định. Native factory, Engine, InputPolicy, schema, tokenizer, transport, receipt validator và commit không bị vá. Socket/DNS bị chặn trong worker; `requests.Session.send` là biên HTTP mock, chỉ chấp nhận POST đúng endpoint cùng nguyên body/model được native freeze tạo ra. Không trả response thành công cho HTTP ngoài allowlist. Dùng khóa giả trong process fixture, không đọc `.env`. Không mở controller trên `E:/r3b/p`.

Baseline `Engine.prepare(admit=False)` phải khớp hash payload gốc và tokenizer fingerprint; admit thật trong fixture phải khớp payload/schema/input token của preflight. Đường đọc dùng đúng enum tool và current reading option. Window được cấp là 213 byte, không tự tạo quyền 64 byte. Hai response model là hành động fixture: đọc offer, rồi navigation không đưa verdict để commit receipt của request chứa evidence. Không gọi mô hình để chọn hành động. Payload input cap 8.500 token, output cap 1.024, model context cap 12.288 giữ nguyên.

## So sánh hai đường trên cùng trạng thái/cap

Đường đối chứng là original request trước quyết định, không bổ sung lượt đọc; chỉ đếm input gốc, không mô phỏng lại verdict lịch sử. Đường thử đổi hành động model ở chính request này thành đọc offer, sau đó gửi request tiếp theo qua HTTP mock. Request tiếp theo có response navigation fixture nhằm kiểm receipt/commit; nó không phải continuation do model chọn. Hai đường giữ input cap, output cap 1.024 và model context cap native, không tăng budget để ép evidence vào.

| Query case → candidate case, BASELINE | Original/read request | Next request | Read + next | Delta so original một request | Ref nguồn cũ mất |
|---|---:|---:|---:|---:|---:|
| 024310 → 064454 | 4.489 | 4.474 | 8.963 | +4.474, thêm 1 request | 1, tương ứng 437 byte |
| 024310 → 092108 | 4.891 | 4.870 | 9.761 | +4.870, thêm 1 request | 0 |

Đây là input token toàn native request theo pinned renderer/tokenizer, có prompt và schema, không phải excerpts DTO của Q4.3. `+92` DTO ở Q4.3 không dự báo chi phí native. Request tiếp theo nhỏ hơn 15/21 token không chứng minh tiết kiệm: đường thử vẫn thêm một request và ca 064454 bị mất evidence.

Token locally estimated bằng native renderer và chat template; không có remote provider attestation. Response usage được mô phỏng từ local count, completion fixture cũng là số local, không phải usage hoặc chi phí provider thật. Prefix usage lịch sử giữ nguyên. Không quy đổi USD hoặc tổng chi phí model chưa chạy. Bytes serialized HTTP body và input tokens là hai phép đo khác nhau; `HTTP_REQUESTS.csv` ghi body hashes, độ dài và local token count.

## Footnote 1, bốn nguyên tắc và pinpoint

Dấu `[see footnote 1]` tại `[1034,1050)` dẫn đến body đúng `[1771,1835)` dài **64 byte**, nằm trong offer `[1641,1854)` dài **213 byte**. Cả hai request tiếp theo chứa nguyên window theo nguồn/hash; không thu hẹp quyền hoặc chèn chỉ body. Có 149 byte ngoài body, gồm footer/kết luận/editor/định dạng. Bốn nguyên tắc trong query case vẫn hiện diện ở cả hai ca.

Ca 064454: payload gốc có paragraph [4] `[1053,1490)` chứa `p.299`; request tiếp theo thay đoạn 437 byte này bằng window footnote có `p.229`. Vì thế model không còn nhìn đồng thời cả hai pinpoint trong request đó. Không được kết luận khả năng phân biệt hai nguồn đã cải thiện; thông tin mới vào context hiện tại đi kèm mất context cũ. Đây là hành vi native packet/fitting quan sát được, chưa quy nguyên nhân riêng cho token cap. Prototype không ép giữ ref hoặc sửa packet policy.

Ca 092108: toàn bộ khoảng nguồn cũ được giữ, thêm 213 byte query context; paragraph p.299 không có trong query evidence baseline của snapshot này. Sự xuất hiện của `p.229` trong candidate case được tách khỏi query case, không dùng text của candidate case làm bằng chứng query case viện dẫn chính án đó.

Frozen host đánh dấu window đã được delivery trước đây nhưng hiện không visible. Do đó **213 byte thêm vào payload hiện tại, 0 byte nguồn mới duy nhất theo bằng chứng revisit**, không phải lần đầu model được đọc. Tên authority vẫn bị che; CPU không xác định citation identity hoặc tác giả ngữ nghĩa. Hai CONTEXT của 024310 còn pending, không dựng verdict hay snapshot thay thế từ BASELINE.

## Các tầng lifecycle và quyền cite

1. Locator dùng Source Index, kiểm marker nguồn và need anchor. Q4.3 vẫn là đối chứng nguyên trạng.
2. Authority kiểm đúng frozen enum, option, source, scope và 213-byte span. Không có offer thì không đọc.
3. Native prepare xác nhận window nguyên vẹn sau projection/fitting; token được freeze bằng native policy.
4. Transport thực sự serialize và đi qua HTTP mock; response được native parser/receipt validator xử lý.
5. `native._commit` chạy trên fixture. Delivery cần request_result thành công có received_response, receipt đúng request, commit thành công và toàn window trong current bound source coverage. Không suy từ locator hoặc metadata.
6. Schema expanded của request tiếp theo cho ref window ở vai trò query case (`a_refs`) trong các nhánh `cites_other`/`unresolved`. Đây là **reference eligibility tại snapshot**, không phải select permission, identity bridge, verdict đã chấp nhận hoặc Source Gate đủ điều kiện. Pre-next packet requests còn pending; fixture không thực hiện conclude/identity-check. Toàn quyền cite/gate cuối cùng giữ UNKNOWN.

Native response và navigation fixture không làm xuất hiện một quyết định thật. Không cấp quyền `cites_B`, không nới unresolved, không thay semantic attribution. Result JSON là host artifact, không gửi toàn bộ cho model. Các metadata Q4.3b/probe/locator/timing không được inject vào payload; native payload lịch sử có các trường vốn có của nó, harness không tự sửa prompt nhằm loại hoặc thêm chúng.

## Ma trận và đối chứng

Đủ **20 ca Q4.3**: hai native historical comparisons, ba historical `NOT_ATTEMPTED_NO_AUTHORIZED_OFFER`, 15 synthetic fixtures `NOT_APPLICABLE_SYNTHETIC_FIXTURE`. Không gọi cả 20 là native PASS. Nhóm 028250 tìm được prefix cấu trúc nhưng không có offer bao trùm; zero HTTP và zero text bổ sung. Parent-paragraph association chỉ là context, không chứng minh need–citation identity. `HISTORICAL_MATRIX.csv` giữ cả pending/outside-shortlist từ đối chứng.

Fixture own footnote có quotation được cải thiện bằng module `ownership.py` riêng: chỉ nhận numbered footnote ở heading top-level không trong quotation, marker ngoài quotation, mọi quote chồng body đều đóng và nằm hoàn toàn bên trong body. Proof là **source container**, semantic author vẫn UNKNOWN và read/cite authority vẫn false. Quotation bao quanh cả footnote, quote chưa đóng, marker bị trích, duplicate bodies và inferred need vẫn UNKNOWN. Không tắt guard Q4.3 để tăng recall.

Các edge tests kiểm sai prefix cùng độ dài, admission giả/tương lai, sai source/hash, thiếu assets, output ngoài scope, duplicate/adversarial quotations. Hai native ca chạy thêm bảy negative checks: sửa scope, cắt một phần đúng target, bỏ toàn target, đổi source case, thiếu frozen schema proof, stale engine reply và stale transport receipt. Các trường hợp bị chặn trước HTTP/commit. **Mutation sau freeze kiểm integrity, không chứng minh native fitter đã cắt target.** Partial target trim dưới native fitter chưa được tái hiện ở cap lịch sử, giữ UNKNOWN; không đổi cap của phép so chính để tạo kết quả thuận lợi.

Probe riêng gọi native `InputPolicy.prepare` trên bản sao request với cap **1 token**: cả hai trả `PromptBudgetExceeded`, journal và số HTTP giữ nguyên. Đây là whole-packet unfit trên cap fixture riêng; không phải partial-cut hay historical-cap PASS.

## CPU, RAM, latency và kiểm độc lập

Chi tiết final measurements ở `PERFORMANCE.json` và `BENCHMARK.csv`; local wall/CPU gồm dựng code view, kiểm pins và khởi tạo factory (có hash corpus/index), không phải provider generation latency. RSS/peak là toàn child process với native imports/tokenizer/index, không phải RAM tăng riêng locator. Stage timings tách prepare và mock HTTP/commit; số liệu một lần mỗi snapshot, có OS cache, không suy throughput production.

Final matrix wall **71,609 giây** gồm parent orchestration. Child 064454: **29,790 giây wall / 29,563 giây CPU**, RSS **328.859.648 byte**, peak **723.566.592 byte**. Child 092108: **31,235 giây wall / 31,047 giây CPU**, RSS **381.001.728 byte**, peak **793.350.144 byte**. Phép đo dùng Windows `GetProcessMemoryInfo`, không cần psutil. Riêng primary baseline prepare khoảng **190 ms**, next prepare **188 ms**, hai HTTP mock transport lần lượt khoảng **18/16 ms**; không phải độ trễ provider thật. Xem raw stage samples cho cả hai ca.

Các trial phát triển lỗi/timeout/mock rejection và lượt đo trước khi thêm instrumentation được giữ riêng ở `DEVELOPMENT_TRIALS.json`; không bỏ chi phí những lần này khỏi mô tả. Không tính mock HTTP thành provider inference hay coi dừng sớm là tiết kiệm. Nguồn corpus, pilot, code pins và tokenizer chỉ đọc; digest trước/sau ở `INPUT_HASHES.json`/`VERIFICATION.json`.

Có **9 HTTP mock đã quan sát trong trial phát triển/đợt đo cũ**, thêm **4 trong final matrix**; tổng **13**, đều không inference. Một timeout 180 giây và trial kết thúc do mock action thiếu `reason` không có terminal measurement đầy đủ; thời gian/CPU còn thiếu giữ UNKNOWN, không gộp thành tổng hoàn chỉnh. Lỗi setup Windows MAX_PATH được xử lý bằng fixture root ngắn, không sửa runtime. Các trial lỗi không được gọi là native PASS.

Main phân công implementer và tester_advanced độc lập. Kiểm cuối, lệnh và kết quả thực tế nằm ở `TEST_RESULTS.json`; kiểm toàn ma trận, baseline payload parity, receipt/request binding, old source-span loss, schema eligibility và HTTP bodies. Raw source/body/ledger fixture/stack logs nằm trong `local/` bị ignore; chỉ metadata, benchmark, code, test, checksum được commit. Không đọc kết quả mới Q4.4b/R3.5 trước khi khóa đầu ra; chỉ dùng kế hoạch chung đã duyệt. Không sửa CM4_CURRENT do phạm vi ghi giới hạn hai thư mục; Main tổng hợp trạng thái trung tâm sau bàn giao.

Kết quả cuối: **57 test PASS** (22 Q4.3b, 22 Q4.3 đối chứng, 13 Source Index), tester độc lập xác minh **20/20 dòng matrix** và **2/2 native HTTP/receipt/commit artifact sets**. `verify.py` kiểm lại 356 input digests cùng hai journal fixture, bytes nguồn, receipt/request binding, negative checks và RAM. Không có skip/lỗi ở suite cuối. Old byte loss/additions được tính hợp khoảng riêng theo case/hash; đổi alias không bị tính thành mất evidence.

## Kết luận về tích hợp

Có bằng chứng khả thi để evidence được locator gợi ý đi qua bounded native read, exact local fitting và delivery mô phỏng. **Chưa sẵn sàng tích hợp:** cần bảo vệ/kiểm tra mất context query case ở ca 064454, kiểm đúng Source Gate/identity packet qua toàn quyết định, mở rộng native edge về fitter cut/drop và đánh giá chất lượng độc lập. Không có bằng chứng tăng TP hoặc khả năng phân biệt identity tốt hơn. Việc đề xuất thay đổi packet hay quyền ở đây chưa được triển khai. Bàn giao CLI tại `AG_HANDOFF.md`; dừng sau Q4.3b.
