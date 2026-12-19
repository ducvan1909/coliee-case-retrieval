# Q3.1 — phân tích chất lượng offline

19/12/2026, `codex/review-quality`, base `0fc8c7a87b1c0a49b0d8d9bce036d44351542e21`. Hướng dẫn từ main `7dc9bd9`, CM4_Q31_REVIEW_OFFLINE.md và mục 6.6. Không merge hoặc sửa Engine, prompt, Case Profile, gate, aggregation, cache, runtime, pins. Prototype nằm riêng tại `pipeline_v2/experiments/cm4_q31_review/`.

## Kết quả và ý nghĩa

`analyze_quality` chuyển **observation đã được caller khai báo** thành gợi ý kiểm tra/đọc có mục tiêu. Mỗi observation có ref, query case/candidate case, subject, status, source hash và UTF-8 span. Grant phải khớp role/case/source/episode/need/action và bao toàn target. Hit ref hay metadata không tự thành quyền đọc. Không có grant thì `MISSING_PERMISSION`; chưa phân giải pinpoint thì `UNRESOLVED_TARGET`. Không tự khôi phục tên bị che hoặc tìm offset chưa biết.

Đây là prototype kiểm contract/advisory, **không phải classifier tự hiểu citation**: signal/status/subject và grant phải được producer chứng minh. Module kiểm hình dạng/binding, không đọc corpus để chứng minh người nói hay source hash từ raw bytes. Fixture audit có raw source tổng hợp để kiểm offsets/hash; historical quality mới chưa được đo. Không hard-filter năm/thẩm phán, không tạo verdict hoặc receipt, không ép loại quote lồng khi tòa hiện tại thực sự áp dụng phần trích. Official case IDs gần trùng giữ riêng; không đổi gold vì nghi trùng bản thể.

## Fixtures và kiểm tra

[QUALITY_INPUT.json](QUALITY_INPUT.json) có **21 episodes**: 9 families × 2 positive/verified controls, thêm thiếu quyền, target đã phủ và gợi ý trùng. Sources là văn bản hư cấu có UTF-8 Ω; [FIXTURE_SOURCE_CONTEXT.json](FIXTURE_SOURCE_CONTEXT.json) giữ hash/span để đối chiếu. Families gồm decision year/reporting year, quoted/signing judge, conflicting citations, suppression, nested/adopted quote, pinpoint ngoài excerpt, paragraph chưa giải và near-duplicate IDs. Nhãn kỳ vọng ở [QUALITY_FIXTURE_EXPECTATIONS.json](QUALITY_FIXTURE_EXPECTATIONS.json), không truyền vào policy.

[QUALITY_PROPOSALS.json](QUALITY_PROPOSALS.json) xuất ref/subject/status/reason và span mới dự kiến theo từng episode. [Metrics](QUALITY_FIXTURE_METRICS.json): 9 targeted read intents, 0 sai action/count so kỳ vọng fixture, 0 đề xuất đọc trên 9 verified negative controls, 2 covered/duplicate intents được tránh. Đây là kiểm hành vi với declared observations, không phải precision/recall citation, F1 COLIEE hoặc số FP đã sửa. `verdict=NOT_PRODUCED`, `runtime_authority=false` trên mọi kết quả.

Tester độc lập: **24/24 test mới PASS**; regression **76 run: 71 PASS, 5 SKIP** do corpus pilot/artifact terminal. Bao ref/hash/role/span/episode/need, grant giả từ hit ref, source khác, leakage gold/old outcome, dedup interval, cả 9 verified/unverified controls, quote adoption và CLI BOM/input-output safety. Comparator phân biệt JSON true/1/1.0 và từ chối NaN/Infinity. Chi tiết ở [TEST_RESULTS.json](TEST_RESULTS.json).

## Luồng code hiện hành được lần theo, không sửa

- `context_manager_v2/passage_review.py:688–727` chỉ offer identity action khi có refs/feature hợp lệ. `:1150–1192` tạo/bind identity packet từ evidence được phép, không cấp verdict mặc định.
- `:1193–1238` kiểm frozen packet và refs rồi gọi `citation_contract.validate`; `citation_contract.py:82,121` kiểm contract/source, `:131` reduce existential positives.
- Nhánh legacy `passage_review.py:1239–1318` giữ disposition/ref scope/source verifier và pending guard; `:1329–1345` yêu cầu mọi candidate case trong shortlist đã final trước conclude search query.
- Alternate assessment API qua `agent_harness/ledger.py:524–550` và `selection.py:78–87` là đường riêng có pending-aware aggregate; không đánh đồng nó với passage-review packet.

Không chỉ kiểm `request_identity_check` action success rồi suy host acceptance. Các guard/source/packet vẫn cần thiết; prototype không thay bất kỳ guard nào.

## Rủi ro TP và giới hạn lịch sử

[HISTORICAL_TP_RISK.csv](HISTORICAL_TP_RISK.csv) là **evaluation sau policy**, lấy nhãn lịch sử riêng, không đưa ID gold/kết quả cũ vào code quyết định. Trong 4 TP chính thức, 3 chỉ thành positive ở episode 3/4/5 sau các need khác. Vì vậy cache negative/verdict theo candidate case có nguy cơ chặn 3/4 TP trong trace lịch sử. Prototype không phát hành động block, nhưng TP retention dưới model behavior mới vẫn **UNKNOWN**. Không dùng con số fixture làm chất lượng live hoặc tái sử dụng verdict BASELINE cho CONTEXT.

Phần hiệu suất độc lập ở [REPORT_EFFICIENCY.md](REPORT_EFFICIENCY.md). Chỉ bàn giao schema/CLI offline; chưa Q3.2, không inference hay campaign.
