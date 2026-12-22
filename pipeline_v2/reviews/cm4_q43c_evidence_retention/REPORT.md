# Q4.3c — Evidence Retention & Context Fitting

Ngày kiểm 22/12/2026. Nhánh `codex/review-quality`, base `396020432087de3e04c258116e86ebd78ff50226`, hướng dẫn main `880520e`. Chỉ ghi hai thư mục Q4.3c. Q4.3b và runtime vận hành là đối chứng nguyên trạng; Case Profile/Advisory OFF. Không inference, retrieval mới, campaign prepare/seal/resume hoặc deploy.

**Root cause đã xác minh ở selection trước fit. Prototype C giữ đủ evidence ở hai snapshot sau một retry cùng mã của ca 064454. Chưa integration-ready:** access violation trong một lượt C chưa rõ nguyên nhân; toàn Source Gate/verdict và adaptive partial/full-target-cut chưa được chứng minh đầy đủ.

## Câu hỏi và ranh giới

Tách mất khỏi payload hiện tại khỏi mất khỏi catalogue/nguồn. Tách ref đổi tên khỏi mất bytes; tách bytes đang hiện với bytes nguồn chưa từng đọc. Mọi phép tính coverage chia theo query case/candidate case, source hash và byte interval. Các trường protocol lịch sử như `a_refs` chỉ được dùng để kiểm contract, không thay tên vai trò của án.

Harness sử dụng code view native đúng snapshot như Q4.3b: archive `a4544ef` cùng overlays đã kiểm bằng snapshot/PLAN pins, frozen prefix và admission đối chiếu ledger có hash đã khóa. Nguồn `E:/r3b/p` chỉ đọc; fixture/ledger/output riêng. Worker chặn socket/DNS và tái sử dụng HTTP mock đúng endpoint/body của Q4.3b. Native fitter, tokenizer, schema validator, receipt và commit vẫn thực thi; C có adapter selection riêng được ghi digest, không gọi đó là native nguyên trạng.

## Root cause: không mặc định token cap

Ở 024310 → 064454, cửa sổ query case đang đọc trước hành động là `[1053,1490)` dài 437 byte, chứa p.299. Khi nhận hành động đọc Footnote 1, native capture vẫn lưu cửa sổ này trong `comparison_context.windows.query_case`. Catalogue, raw bytes và provenance không bị xóa.

Điểm loại đầu tiên cần đối chiếu trong trace là `passage_review._comparison_rows`: mặc định `include_active=False`; khi cửa sổ đọc mới và cửa sổ comparison cũ cùng thuộc query case, helper bỏ qua cửa sổ comparison cũ. `compile_view` gọi helper theo mặc định này. Kết quả selection/packet trước fit đã thiếu p.299; fitter và serializer không phải nơi đầu tiên làm mất nó. Native fit không cần đầy context để quan sát hành vi thay cửa sổ cùng phía này.

Trace ghi comparison capture/state/selection, catalogue, compile rows, projection, native fit, prepared manifest, body serialization và receipt/commit. Ref canonical và alias được nối riêng với case/hash/span. Ca 092108 không có p.299 trong query evidence gốc; không lấy p.229/p.299 trong candidate case làm bằng chứng query case đã viện dẫn chính án đó.

## Các phương án

| Phương án | Cách thực hiện | Giới hạn so sánh |
|---|---|---|
| A — original | Frozen original được xác thực với admission, không đọc thêm | Không tái chạy factory; parity native dùng B cùng binding |
| B — Q4.3b | Hành động đọc offer rồi request chứa evidence, HTTP/receipt/commit mô phỏng | Native selection/fitting nguyên trạng; có thể mất context cũ |
| C — retain | Cùng hành động đọc có optional `retain_evidence`, thêm adapter selection trước freeze | Prototype có policy/digest riêng; không sửa payload đã freeze |
| D — reuse | Kiểm target đã visible và schema cho ref query case ở request gốc | Không tự append từ catalogue/quyền revisit; không khả dụng thì báo read required |

C chọn rõ toàn bộ refs baseline đang được nhận trong cặp, theo ba role arrays native. Đây là model action được script mô phỏng để kiểm contract, không phải CPU phân loại semantic identity. Native `evidence_packet.replace` kiểm current/delivered, source/hash, pair và role/caps. Chỉ ghi các refs vào draft không tự làm context cũ xuất hiện: `C_NATIVE_RETAIN_ONLY_PREVIEW` giữ đối chứng riêng cho điểm này.

A/D không tái chạy native factory; artifact copied byte-identical và payload/manifest/token được kiểm với admission đã xác thực. Chỉ khi B cuối có cùng baseline bytes/binding mới đối chiếu parity chung. Không ghi A/D là fresh native fitting hoặc delivery PASS.

Adapter C chỉ gọi native `_comparison_rows(..., include_active=True)` khi cửa sổ comparison được các refs đã chọn rõ bao phủ, cùng binding và đã nhận. Native helper tiếp tục kiểm source/hash, received span và giới hạn cửa sổ. Không bật lại mọi context đã từng thấy, không tự đọc vùng mới. Schema được native compile lại với packet trước freeze, không vá enum hoặc body đã đóng băng.

Guard C kiểm toàn bộ bytes baseline cùng **đầy đủ offer 213 byte** tại compile và sau native fit, trước freeze/admission. Wire rows phải khớp raw bytes và hash toàn nguồn. Nếu native không fit hoặc làm mất required bytes, trả conflict thay vì gửi packet suy giảm. Policy bảo thủ giữ toàn bộ baseline; chưa tối ưu chọn subset thực sự cần thiết bằng semantic reasoning.

## Native fitting, pressure và quyền

Phép so chính giữ input cap 8.500, output cap 1.024, context cap 12.288 và tokenizer pin như Q4.3b. Footnote body `[1771,1835)` dài 64 byte nằm trong offer `[1641,1854)` dài 213 byte; không rút quyền xuống body. C phải đồng thời giữ citation anchor, bốn nguyên tắc, body p.229, p.299 khi baseline có và candidate evidence baseline.

Pressure dùng tham số `progress_warning` hợp lệ của native prepare trên fixture, tăng feedback trước freeze, không thay text nguồn hay cap lịch sử. Probe preflight giữ ledger head nguyên trạng và không gửi HTTP. Coarse levels cùng boundary refinement tìm ranh giới fit/unfit. Trường `padding_bytes` là mức yêu cầu, không phải kích thước toàn request; chuỗi thật còn có prefix và làm tròn số từ padding. Các probe này là phép kiểm giới hạn, không phải workload vận hành đại diện.

Phân biệt native selection/byte-window cut trước freeze, full unfit không có request được admit, conflict guard C và mutation sau freeze. Không gọi frozen-body mutation là native partial fitting. Conflict C chỉ chứng minh từ chối an toàn, không chứng minh giữ được context ở mức pressure đó. Các lớp chưa có bằng chứng giữ UNKNOWN, không đổi guard để làm kết quả tốt hơn.

Native negative checks dùng dữ liệu clone để thử current/received/hash/role/stale ref; fixture độc lập kiểm sai hash/text cùng độ dài, UTF-8 split, quyền chỉ bao phủ một phần, quotation và ref alias. Nhóm 028250 thiếu offer không đưa text bổ sung vào payload. Quotation ownership chỉ xác nhận container cấu trúc theo Q4.3b, không xác định tác giả/identity và không cấp read/cite authority.

Delivery yêu cầu request_result thành công đã nhận, receipt đúng request và commit/coverage đúng nguồn; không suy từ việc locator tìm thấy hoặc draft role đã lưu. Schema query-ref eligibility được ghi riêng theo từng bước, gồm refs/bytes mất quyền hiện tại. Quyền cite toàn bộ, readiness Source Gate và semantic identity không được suy từ schema enum hay từ cùng đoạn trích. Fixture không tạo verdict mới hoặc nới unresolved.

## Benchmark và cách đếm

`BENCHMARK.csv`/`ANALYSIS.json` ghi từng đường; `STAGE_TRACE` và `ROOT_CAUSE` nối ref tới tầng đầu bị loại. B phải đối chiếu Q4.3b **4.489 + 4.474 = 8.963** và **4.891 + 4.870 = 9.761** input tokens. C so với B chỉ cộng phần khác sau request chung, không cộng hai lần original request. A là original request đã quan sát, không phải một lượt inference mới. D unavailable không được tính thành request tiết kiệm.

Token là toàn native input theo pinned renderer/tokenizer, gồm prompt/schema; không phải DTO token hoặc provider attestation. Model action, completion usage và network response là mock. Không quy đổi USD hoặc tuyên bố TP/savings. Số HTTP mock thực thi được ghi riêng với số request logic của mỗi counterfactual.

Window footnote là known revisit theo frozen host proof: bytes mới hiển thị không đồng nghĩa bytes nguồn mới. Ref mất nhưng interval còn được hiển thị qua alias/union được báo tách biệt. Mất schema role eligibility cũng so theo canonical ref lẫn source-interval coverage, không chỉ tên wire ref.

CPU/wall/RAM/latency gồm startup và kiểm corpus/index local; raw stage samples tách prepare, HTTP mock và commit. Pressure/trace là overhead phép đo, không suy ra provider latency hoặc chi phí production. Trial phát triển/lỗi/timeout giữ riêng, kể cả thời gian không đo đủ; không coi dừng sớm là tiết kiệm.

## Nghiệm thu và giới hạn bàn giao

### Kết quả native cuối

| Query case → candidate case | A original | B read + next | C retain read + next | C so B | Bytes cũ mất B/C |
|---|---:|---:|---:|---:|---:|
| 024310 → 064454 | 4.489 | 4.489 + 4.474 = 8.963 | 4.489 + 4.577 = 9.066 | +103 token, cùng 2 request | 437 / 0 |
| 024310 → 092108 | 4.891 | 4.891 + 4.870 = 9.761 | 4.891 + 4.908 = 9.799 | +38 token, cùng 2 request | 0 / 0 |

D không khả dụng ở cả hai snapshot: target/window không visible trong original payload; quyền revisit không cho tự append từ catalogue trước read. C tận dụng optional retention trong **chính request đọc đang có**, không cần request chỉ để lưu refs, nhưng vẫn cần thực hiện read rồi request kế tiếp chứa evidence. Mỗi đường B/C thêm một request so A. Số request ở bảng là logic counterfactual; HTTP mock vật lý của mỗi lần thực thi được ghi riêng.

C giữ citation anchor, bốn nguyên tắc, Footnote 1 đầy đủ 213 byte window, p.299 khi baseline có và toàn candidate evidence baseline. C không mất ref canonical hay source interval cũ ở hai ca; B064454 mất một ref và 437 byte query-role coverage/schema eligibility. C bổ sung 213 byte vào view hiện tại mỗi ca; 0 byte nguồn mới duy nhất theo frozen revisit proof. Xem `ANALYSIS.json` cho ref IDs, interval loss và per-role schema coverage. Không tuyên bố thông tin bổ sung dẫn đến identity hoặc verdict đúng hơn.

`ROOT_CAUSE.json` ghi trình tự trực tiếp ở B064454: capture giữ `[1053,1490)`; comparison state có old window và active mới `[1641,1854)`; original comparison selection trả rỗng; compile_pre_fit và fit entry đã thiếu p.299. Mức compile đầu tiên 5000 byte đã đủ hiện target mới; lỗi không phát sinh lần đầu do ép token cap. C_NATIVE_RETAIN_ONLY_PREVIEW vẫn thiếu p.299, còn adapter selected comparison trước fit giữ nó. Đây là thay đổi selection policy trong prototype, không phải bản sửa production.

### Pressure, edge và readiness

Cả bốn đường B/C chạy 15 probe pressure, tổng 60. B064454 full target ở mức padding 16.028, native unfit tại 16.044; B092108 full tại 15.060, unfit tại 15.076. C064454 full tại 15.248, conflict tại 15.260; C092108 full tại 13.920, conflict tại 13.936. Đây là các bracket quan sát trên fixture, không phải ngưỡng vận hành được khuyến nghị. Mọi probe chỉ preflight, không journal admission/HTTP. C có thể từ chối bảo thủ ngay compile, trước khi native thử cửa sổ nhỏ hơn; conflict không phải native fitter PASS.

**Adaptive partial window không xuất hiện trong 60 probe.** B chuyển từ full sang unfit; C chuyển từ full sang `RetentionConflict`. Native full unfit không có payload/admission, khác một request fitted nhưng vắng toàn target; trường hợp sau vẫn UNKNOWN. Các test full-cut sau freeze chỉ chứng minh transport từ chối mutation, không lấp khoảng thiếu này.

Probe riêng trong `NATIVE_EDGE.json` dùng prefix sau đúng một read đã commit, native `compile_view(byte_limit=5000/180)` và native fitter cùng cap. Đây là **forced native window proposal**, không phải nhánh adaptive được Engine chọn. Ở mức 180, actual fitted wire giữ query span `[1641,1821)`, thiếu **33 byte window / 14 byte body**. Kiểm full hash/literal UTF-8 ở `NATIVE_EDGE_WIRE.json` xác nhận partial xảy ra trước freeze; token proposal 5000/180 là **4.330 / 4.268**. Do không đi qua toàn Engine preparation/decorations, không so các token này với đường B như cùng request. Không HTTP/admission/delivery. Coverage diagnostic báo conflict nhưng **không được gọi là executed C guard**; guard C đã được thực thi ở adaptive pressure riêng.

Native `evidence_packet.replace` cloned-state valid control và năm negative cases được thực thi ở 064454 B/C. Ở 092108 không có received current query ref phù hợp cho fixture helper tại thời điểm thử, giữ `UNKNOWN_NO_RECEIVED_CURRENT_QUERY_REF`, không tính negative PASS ở đó. Bảy transport/receipt negatives của Q4.3b vẫn bị chặn ở cả bốn đường thành công.

Cloned draft readiness ở cả bốn đường: pending draft, model-not-ready và missing-delivery proof đều bị từ chối; refresh theo native received coverage cộng **model-ready assertion của fixture** mới đạt predicate. Không thay journal. Đây không phải full Source Gate, semantic identity hoặc conclude/select acceptance; các lớp đó giữ UNKNOWN. Không commit verdict để đạt chỉ tiêu.

### Chi phí, lỗi và độ ổn định

Child B/C wall/CPU lần lượt: 064454 B **69,580 / 36,063 giây**, C retry **45,503 / 35,281 giây**; 092108 B **40,317 / 39,594 giây**, C **69,274 / 40,172 giây**. RAM RSS/peak: **333.074.432 / 728.797.184**, **335.728.640 / 730.095.616**, **384.114.688 / 798.711.808**, **384.315.392 / 796.721.152 byte**. Đây là toàn process native/tokenizer/index/trace/pressure; cache OS và I/O khiến một mẫu không đủ so overhead production. Edge riêng **31,063 giây wall / 30,125 giây CPU**, 0 HTTP. Raw samples ở `PERFORMANCE.json`, `PRESSURE.json` và edge result.

Giữ nguyên first-pass matrix: C064454 thoát **3221225477 (Windows access violation)** sau modeled-read commit, trước NEXT_PREPARED. Không có Python exception/trace hoàn chỉnh để quy nguyên nhân; mối tương quan timer 30 giây chưa chứng minh nguyên nhân. Một retry **cùng code**, root mới, thành công 4.577 token/0 bytes mất. `RETRY_SELECTION.json` và `DEVELOPMENT_TRIALS.json` giữ cả lỗi lẫn retry; accepted matrix không xóa hay gọi lượt lỗi là conflict/PASS. Đây là blocker ổn định trước tích hợp.

Đợt benchmark phát triển trước đó phát hiện lỗi helper coverage khi sort trộn tuple/list; đã sửa bằng endpoint key và thêm regression. Artifact lỗi, lượt dừng chủ động và thời gian chưa đo đủ được giữ riêng. Không reset/chạy lại pilot. Không cộng thời gian thiếu thành 0 hoặc suy savings. `DEVELOPMENT_TRIALS.json` liệt kê chi phí/lượt mock đã biết, gồm lỗi và retry.

Tổng **14 HTTP mock đã quan sát**: 8 thuộc bốn đường B/C trong tập accepted, 6 thuộc trial phát triển/first-pass lỗi. A/D và edge không thêm HTTP. Provider inference **0**. Các lượt mock lỗi vẫn được tính, không gọi retry thành tiết kiệm.

Trong lúc probe primary chỉ inventory `glob('*.py')`, script phụ mới `edge.py` đang được hoàn thiện nên một số recorded directory hashes khác final. Primary không import/thực thi file này; **mọi file primary đã chạy vẫn khớp digest**. Giữ recorded hashes, ghi ngoại lệ phụ không thực thi trong `VERIFICATION.json`; edge run có binding cuối riêng khớp code final. Không gọi toàn directory inventory là freeze nguyên vẹn và không sửa bằng chứng cũ.

### Nghiệm thu

Main chạy **77 tests PASS**: Q4.3c20, Q4.3b22, Q4.3 đối chứng22, Source Index13. Verify accepted matrix 26 hàng, 728 input digests và hai native receipt/commit cycles cho mỗi B/C thành công; A/D chỉ observation. Có **20 query/candidate fixture cases** với hai case × bốn phương án cộng 18 controls, không gọi 26 hàng là 26 native ca. Ba 028250 không có offer giữ zero added text/HTTP; 15 synthetic controls không có native PASS. Tester_advanced kiểm code và artifact cuối độc lập; log/checksums nằm trong gói.

**Kết luận:** prototype C chứng minh được retention có điều kiện trước freeze tại hai snapshot, không cần thêm request so với B. Chưa đề nghị tích hợp: phải điều tra access violation, xác minh Source Gate/cite toàn lifecycle, và kiểm adaptive partial/full-target-absent với receipt tương ứng. Không có bằng chứng tăng TP; không tự mở rộng quyền, sửa runtime hoặc chuyển mốc.

CLI tại `AG_HANDOFF.md`. Bảng máy đọc, log test, digest input/output và kiểm độc lập nằm trong cùng thư mục. Raw source, ledger, code views, provider body và trace lớn nằm trong `local/` bị ignore. Main phân công implementer và tester_advanced độc lập, kiểm code cuối. Không đọc kết quả mới R3.5.1 để chỉnh prototype; không sửa CM4_CURRENT do scope chỉ cho hai thư mục mới.

Kết luận tích hợp phải dựa trên kết quả native cuối từng lớp, không chỉ test/unit coverage. Prototype không được tự chuyển sang runtime/pilot. Cần quyết định riêng trước mọi tích hợp, kiểm chất lượng hoặc vận hành. Dừng sau Q4.3c.
