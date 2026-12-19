# Q3.1.1 — Historical Review adapter, offline

Kiểm ngày 19/12/2026. Nhánh `codex/review-quality`, base `8c23ea32e81e9596b1d5cd33a922f41ef860ec2f`; hướng dẫn main `3f54b9f`, phần Prompt Codex Review của `CM4_R32_OFFLINE_PROPOSAL.md`. Không merge main. Main phụ trách exporter, phép đo và nghiệm thu; implementer phụ trách module mới; tester độc lập phụ trách tests và kiểm lại code cuối.

**Hoàn tất adapter và kiểm offline trong phạm vi được giao. Chưa chứng minh phát hiện lỗi ngữ nghĩa hoặc bỏ được thao tác lịch sử nào.** Tất cả output `ADVISORY_ONLY`, không verdict, không quyền runtime. Không thay logic Q3.1, Engine, prompt, tools, Case Profile, Source Gate, aggregation, pins hoặc model payload. Không inference, retrieval mới, GPU, service, deploy hoặc campaign.

## Nguồn và ranh giới thời gian

`export_history.py` đọc read-only năm native SQLite ledger đã biết; từ chối nguồn có WAL/SHM và kiểm SHA256 trước/sau. Cả năm ledger giữ nguyên bytes. Mỗi episode lấy **frozen request admission ngay trước quyết định**; tên action `conclude_candidate` chỉ làm chỉ mục chọn ranh giới, không đưa arguments, verdict, acceptance hoặc trace sau quyết định vào features. Kiểm cuối xác nhận admission đứng trước action, không có request/action trùng mơ hồ và mọi decision đều có admission. Đây là tập episode lịch sử được xác định hồi cứu, không phải bộ phát hiện phase online.

Mỗi request kiểm manifest fingerprint, request ID, payload SHA, schema và canonical excerpts fingerprint. Evidence chỉ lấy `payload.excerpts` thực sự đã fit và hiển thị, resolve wire aliases về canonical refs, đối chiếu literal text/case/span và độ dài UTF-8. Không lấy toàn bộ context chứa kết luận cũ hoặc toàn corpus. Source hash kế thừa canonical admission đã đóng băng; kiểm này không phải đối chiếu lại toàn source file hiện tại.

| Query case | Episode |
| --- | ---: |
| 024310.txt | 38 |
| 053591.txt | 124 |
| 016438.txt | 58 |
| 038947.txt | 136 |
| 028250.txt | 117 |
| Tổng | **473** |

473 manifest được kiểm; **2.911 evidence rows**, không loại wire row nào; **925 grant** gắn episode/need/source/ref và cutoff. Grant chỉ đến từ giao của enum `read_query_citation_context.target_ref` với `m6.reading_options` thực tế trong cùng payload. Numeric span của offer phải bao visible evidence hỗ trợ. Không suy grant từ hit/ref. Tool đọc candidate case dùng paragraph/focus, chưa có byte-bound proof phù hợp generic adapter: **0 candidate bounded grants**, không có nghĩa candidate case bị runtime cấm đọc.

Hash đã khóa trước khi ghép nhãn:

- Export: `9c300658a37ace072edee330a01150be0ba59e7adabafe5c938527580eb68780`.
- Source inventory canonical: `7668dbee8737dcc69e8f5a32a5fff90074d13e780ddaa08aa1c186b90ef2e451`.
- Kết quả adapter: `7def65c5f0d677813cb95b748b3b53fe9a2530d4f876373ef3d0a0339cb52569`.

Ba lần export cho cùng checksum, gồm lần cuối có kiểm thứ tự event theo góp ý tester. [EXPORT_SUMMARY.json](EXPORT_SUMMARY.json) giữ năm ledger SHA/path; [SOURCE_MANIFESTS.csv](SOURCE_MANIFESTS.csv) giữ 473 manifest file SHA, canonical manifest SHA, payload SHA và cutoff. [EXPORT_COVERAGE.csv](EXPORT_COVERAGE.csv) là bảng admission; [EPISODE_COVERAGE.csv](EPISODE_COVERAGE.csv) là bảng kết quả từng episode. Raw text/export và full advisory ở `cache/q311_history_offline/`, không commit dữ liệu nguồn lớn.

## Khả năng tạo signal và giới hạn chất lượng

`derive_signals` độc lập với bước áp dụng advisory Q3.1. Auto signal là **cue từ vựng**, subject luôn `UNRESOLVED_SUBJECT`; tên signal không chứng minh identity, người phát biểu, nested quotation hoặc adoption. Không đọc `Q31_GOLD_FP_FN_COVERAGE.csv`, không đưa gold/verdict/trace tương lai vào input; 0 human signals trong export lịch sử.

| Cue family | Số cue | Điều chưa xác minh |
| --- | ---: | --- |
| unresolved_paragraph | 558 | Pinpoint thuộc án nào, target byte nào |
| decision_reporter_year | 307 | Năm quyết định/reporter có xung đột identity thật hay không |
| adopted_quote | 119 | Tòa hiện tại có chấp nhận lập luận được trích hay không |
| nested_quote | 42 | Quote có lồng và attribution thuộc ai |
| quoted_signing_judge | 15 | Tên thuộc thẩm phán ký hay nguồn được trích |
| suppressed_name | 0 | Không thấy explicit NAME marker trong export này |

Tổng **1.041 cue trên 319/473 episode**. Signal gần trùng official ID, xác nhận subject, xung đột identity, semantic nested quote/adoption và pinpoint chính xác cần người khai báo hoặc bước xác minh độc lập; API đếm riêng `HUMAN_DECLARED`, không tính thành tự động phát hiện. Không dùng số tình huống có thể biểu diễn bằng signal để kết luận đã tìm hoặc sửa lỗi.

Áp dụng advisory nguyên trạng tạo **105 span fragments trên 52 episode**, tổng 74.856 byte chưa thấy trong phạm vi từng episode. Đây là tổng đề xuất có thể trùng giữa episode, không phải byte đã đọc hay tăng evidence thực tế. Mục tiêu của quote/attribution cue chỉ được lấy từ explicit active context offer bao đoạn đang thấy; không dựng cửa sổ quanh cue hoặc suy pinpoint. Có 978 cue chưa có target và 636 cue không có proven grant theo role/source. `MISSING_PERMISSION=0` là kết quả thứ tự cảnh báo Q3.1 (unresolved target được xử lý trước), **không chứng minh mọi quyền đọc đã đầy đủ**. Permission assessment: 466 UNKNOWN, 7 PROVEN_FOR_DECLARED_TARGETS; chỉ có ý nghĩa cho target đã khai báo, không phải quyền conclude.

Mọi episode giữ `historical_tp_effect=UNKNOWN`, cảnh báo ảnh hưởng TP cần label evaluation riêng. Chưa đo precision/recall/F1, chưa xác nhận giữ 4 TP hay phát hiện 7 FP/3 FN lịch sử. AG khóa output trên rồi mới ghép nhãn theo kế hoạch; năm FN ngoài shortlist phải tách riêng. Không có policy loại năm/reporter/judge, gộp official IDs, phủ nhận quoted authority hoặc hạ gate.

Lỗi phát triển đã tái hiện và sửa trong module mới: regex suppression rộng nhận `[DATE_SUPPRESSED]` thành tên bị che (3 cue sai); bản cuối chỉ nhận explicit `[NAME_SUPPRESSED]`. Tester có NAME positive và DATE/generic negative. Không sửa extractor hoặc artifact lịch sử.

## Replay đúng 12 thao tác

[APPROVED_OPERATIONS.json](APPROVED_OPERATIONS.json) khóa 12 request ID từ reconciliation đã duyệt, CSV SHA `54c891b5954341b35b82f173e83251e067e97665f54f035413ba86cb72ce1120`; selection canonical SHA `0cfe376755a12f051acaa0ff8389f41c4d8177817c244880f2874ff5acc8237d`. Adapter từ chối tập 3+9 tùy ý dù caller tự hash lại. Export đối chiếu action name với native ledger; script kiểm query case/candidate case/need binding với bảng Q3.1 đã commit.

| Nhánh | read_case_passages | read_query_citation_context | Kết quả |
| --- | ---: | ---: | --- |
| Historical supplied trace | 3 | 9 | **12 UNKNOWN**: thiếu omitted trace và state đầy đủ |
| Isolated direct-omission fixture | 3 | 9 | **12 DIFFERENT**, sai khác đầu ở state |

Fixture khai báo riêng feedback `already_read` hoặc context revisit, thứ tự request, pending read requests/cursor, quyền, receipt, aggregation, next action và payload kế tiếp. Hai state ban đầu deep-copy độc lập. Bỏ trực tiếp thao tác làm khác feedback/order/state; comparator dừng ở sai khác đầu. **Đây là effect model `SIMULATED_PROJECTION_RENDERER`, không phải replay historical Engine hoặc chứng minh model tiếp tục tương đương.** Các layer sau state trong input phục vụ completeness/schema, không được dùng để suy hành vi model sau phân kỳ. [REPLAY12_MATRIX.csv](REPLAY12_MATRIX.csv) giữ kết quả theo request ID; input/output fixture và partial historical trace được lưu riêng.

Thiếu feedback/request_order hoặc bất kỳ trace proof bắt buộc không được gọi equivalent. Test có complete noop simulated control nhưng không thuộc kết quả lịch sử. Không có runtime removal/reuse authority và không có live savings. **Hoãn nguyên 60 lượt cần đổi contract và 303 lượt redesign.** Không chuyển phần việc đó vào tập 12.

## Kiểm thử, benchmark và nghiệm thu

Tester độc lập chạy code cuối **46/46 PASS, 0 skip**: 22 test Q3.1.1 và 24 hồi quy Q3.1. Bao gồm future/cross-need/source/role/expired grant, UTF-8, suppression, human-vs-auto, approved scope poison, missing feedback/order, first divergence và CLI. Tester chạy riêng adapter trên 473 episode và thu cùng checksum output đã khóa. Main chạy lại 46 test bằng [delivery_audit.py](delivery_audit.py); [TEST_RESULTS.json](TEST_RESULTS.json) giữ lệnh/stdout/stderr/hash. [INVARIANTS.json](INVARIANTS.json) giữ các kiểm giao nhận.

Benchmark Windows CPU, 7 lượt API in-memory, tách một lượt tracemalloc; không tokenizer/provider. [BENCHMARK.json](BENCHMARK.json) giữ toàn samples/mẫu số:

| Phép đo | Median wall | Median CPU | Peak traced Python |
| --- | ---: | ---: | ---: |
| Adapt 473 | 0,373 s | 0,375 s | 1.325.232 bytes |
| Historical compare 12 | 0,00104 s | dưới độ phân giải timer | 41.292 bytes |
| Fixture compare 12 | 0,00243 s | dưới độ phân giải timer | 73.134 bytes |

RSS process sau adapt khoảng 38,6 MiB, lifetime peak 40,5 MiB; RSS bao interpreter/input/output và các phép đo cùng process, không phải delta RAM của adapter. CPU 0 ở thao tác ngắn không có nghĩa không tốn CPU. Export cuối read-only gồm I/O/hash/parse năm ledger và 473 manifest: **54,99 s wall / 54,59 s CPU**; tách khỏi benchmark API, không phải latency live. 0 request/token/cost mới, không có retry/unknown provider mới. Chi phí lịch sử không bị sửa hoặc coi thành savings.

Phạm vi diff so base: chỉ package offline mới, gói bàn giao này và `CM4_CURRENT.md`. Logic Q3.1 và runtime giữ nguyên. CLI và quy trình AG: [AG_HANDOFF.md](AG_HANDOFF.md). Blocker còn lại là thiếu historical omitted trace/full state và nhãn ngữ nghĩa độc lập sau khi khóa output; không chặn bàn giao adapter offline. **Dừng Q3.1.1; chưa cho phép pilot hoặc bỏ thao tác live.**
