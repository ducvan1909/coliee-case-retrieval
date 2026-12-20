# Q3.1.3 — Audit nguyên nhân gợi ý không hỗ trợ Review FN

Kiểm ngày **20/12/2026, giờ Việt Nam**. Nhánh `codex/review-quality`, base `a6235f47260fa6f06b229704734fde9b0af38237`; hướng dẫn main `56235d5`, phần Prompt Codex Review và mục6.9. Main điều phối implementer package mới, tester độc lập và giữ phần export/report. Không merge main, không chờ hoặc sửa Retrieval. Không tích hợp runner/pilot/runtime; advisory vẫn OFF cho pilot.

**Nguyên nhân chính không nằm ở số lượng quyền hay gợi ý:** năm episode của hai FN không có cue thuộc bộ nhận diện hiện tại; FN còn lại có pinpoint nhưng thiếu subject bridge, locator chưa được gọi với chủ thể xác minh, và attribution window không bao đoạn cần kiểm. 149fragments ở các cặp khác không chứng minh đã tìm đúng passage cho FN. Chi tiết tái hiện: [CASE_DIAGNOSIS.md](CASE_DIAGNOSIS.md).

## Phạm vi và khóa đầu ra

Thêm `pipeline_v2/experiments/cm4_q313_review/` để chẩn đoán lineage và CLI `analyze/evaluate`; Q3.1.2 bất biến làm đối chứng. Không thêm cue hoặc filter, không dùng ID gold, verdict hoặc trace tương lai trong thuật toán. Mọi kết quả `ADVISORY_ONLY`, `runtime_authority=false`; không cấp quyền đọc/conclude hoặc chuyển context tool thành paragraph/focus authority. Không inference, retrieval, tokenize, provider/service/GPU/deploy/campaign/pins; không mở lại12/60/303thao tác.

Thứ tự thực hiện: kiểm input Q3.1.2 → export delivery flags từ chính frozen admissions → analyze473episode → ghi khóa → mới đọc nhãn AG Q3.1.2 cho đánh giá tách biệt. [OUTPUT_LOCK.json](OUTPUT_LOCK.json) giữ thời điểm, code và raw/canonical hashes. Canonical analysis SHA **`67eb6df5afb9a4c200a43efc0fac41b92145875caf62eb94ed4d8fd883a4a1e2`**. Input raw SHA `f4ad6b5d…be23619c`, Q3.1.2 output `084247a0…3282083`, delivery file `c9e055f8…4a22abf5`. Canonical hashes khác raw file hashes; CLI lưu cả hai.

Tester sau đó tái hiện lỗi precedence ở fixture: status permission đè lên subject chưa rõ và target đã visible. Chỉ sửa lỗi kiểm thử xác nhận này, không thêm heuristic sau khi đọc nhãn. [FINAL_VERIFICATION.json](FINAL_VERIFICATION.json) xác minh toàn historical analysis sau sửa **giống nguyên object và khóa trước nhãn**. Không viết lại lịch sử hoặc nhãn cho đẹp kết quả. Đây là corpus phát triển lịch sử đã được xem, không holdout validation mù.

## Kiểm từng tầng

[CUE_FIRST_STOP.csv](CUE_FIRST_STOP.csv) có2.058rows:1.912cue/targetstage rows và146NO_SIGNAL episode rows. [EPISODE_FIRST_STOP.csv](EPISODE_FIRST_STOP.csv) có473episode. Mỗi cue giữ information/subject/citation-pinpoint/locator/permission-tools/visibility/prior-delivery cùng điểm dừng đầu. Các trạng thái thiếu tín hiệu, mơ hồ, chưa định vị, thiếu quyền, đã visible/read được kiểm riêng bằng fixture; historical dừng sớm không được giả thành tất cả tầng downstream đã fail.

| Tầng | Historical quan sát | Giới hạn |
| --- | --- | --- |
| Evidence/tín hiệu | 2.911 visible rows, giữ1.056cues và856pinpoint target instances từ Q3.1.2 | Marker trong án không tự là cited pinpoint; không cue không có nghĩa không evidence hữu ích. |
| Chủ thể | 1.912rows dừng AMBIGUOUS_SUBJECT;146episode không cue | Context offer vẫn có thể được đọc, nhưng semantic target chưa chứng minh. |
| Citation/pinpoint | Reporter references có trong một số query excerpt; historical located0 | Labelled neutral header bridge hẹp, không tự đồng nhất reporter/judge hay gán inner quote về candidate. |
| Locator | Fixture dương định vị được; historical chưa qua subject gate | Source Index tìm span không tạo read authority. |
| Quyền | Q3.1.2 có442candidate attribution grants/327candidatecases | Attribution window không phải quyền paragraph tùy ý. |
| Bytes |149fragments không còn nằm trong payload hiện tại | Không đồng nghĩa bytes chưa từng giao. |
| Hữu ích | Chưa có needed-passage labels độc lập cho45candidatefragments | Không lấy TP/FP/FN hoặc số lượng gợi ý thay cho nhãn passage. |

## Delivery và chi phí đọc thêm

`export_delivery.py` reverify exact Q3.1.2 admission/capability equality, manifest/payload/source bindings,5ledger read-only SHA không đổi. Chỉ đọc `currently_visible/previously_delivered` từ tool reading option tại admission, không đọc future receipts. **6.743proofs**, không thiếu flags; classification `LOG_OBSERVED_FROZEN_HOST_FLAGS_NOT_INDEPENDENT_RECEIPT_REPLAY`. [DELIVERY_FLAGS.csv](DELIVERY_FLAGS.csv), [DELIVERY_EXPORT_SUMMARY.json](DELIVERY_EXPORT_SUMMARY.json).

| Role | Gợi ý | Known revisit | Còn lại partial/new UNKNOWN | Bytes không hiện tại |
| --- | ---: | ---: | ---: | ---: |
| Query case |104|61|43|32.606|
| Candidate case |45|0|45|52.322|
| Tổng |149|61|88|84.928|

61queryfragments tương ứng32.298bytes đã được host đánh dấu giao trước đó. 43queryfragments còn308bytes;45candidatefragments52.322bytes chưa có bằng chứng toàn bộ là mới: flagfalse chỉ nói offer chưa được giao đầy đủ. Không cộng những số này thành unique source bytes, thực đọc, token hoặc USD. Revisit có thể cần để phục hồi comparison context, không tự là lãng phí. Không xóa đề xuất hoặc thao tác dựa vào flag.

## Ba FN và bốn case trọng tâm

Khóa Q3.1.2 output khớp nhãn AG; kiểm11/11checksum, sau khóa mới nối19cặp tại [LABEL_INPUT_PROVENANCE.json](LABEL_INPUT_PROVENANCE.json), [POST_LOCK_PAIR_EVALUATION.csv](POST_LOCK_PAIR_EVALUATION.csv). Ba Review FN có6episode,0suggestion; năm FN ngoài Review tách riêng, không gán lỗi cho advisory.

- **016438→033345:** 1episode/NO_SIGNAL. Có visible compelling-reasons passage và context grant; không literal cited paragraph/identity bridge trong query visible. Không đủ căn cứ kỳ vọng automatic pinpoint cụ thể.
- **024310→064454:** 4episode/NO_SIGNAL. Có rule text, footnote cue và fragment suppression; không explicit NAME marker hoặc bridge. Legal rule tương tự đã visible, nên không quy toàn bộ lỗi cho chưa đọc body.
- **053591→030760:** 1episode/8AMBIGUOUS rows. Query có paras23–24 nhưng reporter/suppressed identity và quote lồng chưa xác minh. Human target23/24 ngoài header visible và grant `[1874,2346)`. Chỉ xuất host metadata, không target text, không quyền paragraph mới.

Human potential target không phải automatic detection. Source hash `3539089f…e06bc50`: Source Index23/24 ở `[9686,10137)`/`[10139,10851)`, host literal route giữ thêm CRLF; AG reference ghi `[21620,22059)` chồng paragraph43. [HUMAN_POTENTIAL_TARGETS.json](HUMAN_POTENTIAL_TARGETS.json) giữ cả hai, không sửa reference lịch sử hoặc coi span lệch là gold.

**034675:**9AMBIGUOUS rows,0reads; reporter2008/date2009 ở chủ thể chưa nối không được hard reject. **064698:**23AMBIGUOUS rows qua3episode,0reads; Pinard/cited Lagacé/inner authority không được gộp thành một judge hoặc một para1. **040685:**7episode,4candidate/2queryreads; **063754:**6episode,1candidate/3queryreads. Cả hai TP vẫn có warning chưa rõ subject; không suy TP→EXCESS hoặc quote→wrong identity. Case diagnosis ghi refs/spans và nguyên nhân cụ thể.

Đối chiếu semantic usefulness còn **BLOCKED_REFERENCE_ANNOTATIONS**: nguồn đánh giá cung cấp outcome/high-level expectations, chưa có needed-passage labels độc lập và một reference offsets còn mâu thuẫn. Candidate usefulness báo **USEFUL0 /EXCESS0 /UNKNOWN45**, hai số0 nghĩa chưa có nhãn xác nhận, không precision0. [UNKNOWN_REVIEW_TEMPLATE.json](UNKNOWN_REVIEW_TEMPLATE.json) và CLI evaluate chỉ minh họa toàn bộ149UNKNOWN, không giả làm đánh giá gold. [MINIMUM_CONTRACT.md](MINIMUM_CONTRACT.md) đề xuất riêng subject/quote provenance, literal navigation capability, receipt-prefix coverage và annotation contract. Không mở rộng implementation để bù thiếu dữ liệu.

## Kiểm thử và giới hạn

Tester độc lập kiểm bản cuối **96/96 PASS, không skip**: Q3.1.3:14, Q3.1.2:23, Q3.1.1:22, Q3.1:24 và Source Index:13; CLI473 và hash khóa trùng Main. Lệnh/kết quả/code SHA tại [TEST_RESULTS.json](TEST_RESULTS.json), [INDEPENDENT_REVIEW.json](INDEPENDENT_REVIEW.json). Fixture kiểm first-stop precedence, context-only quyền, sai source/scope/hash/cutoff, prior-delivery, missing locator/no signal, input gold/future rejection và lock/evaluation isolation. Main chạy lại toàn96test và tái xuất host report sau sửa source-hash permission check do tester phát hiện. Frozen Q3.1.2 và runtime không đổi so base.

[BENCHMARK.json](BENCHMARK.json): full CLI load/hash/analyze/lock/write473episode,2,078s wall/2,031s CPU, process peak RSS97,2MiB; một mẫu, không latency live. Export flags60,32s wall/45,00s CPU gồm ledger I/O/hash. 0request/token/cost mới, không retry/unknown provider mới; không tính thành savings.

Auto-review chặn thêm một lần đọc bảng lịch sử `Q31_GOLD_FP_FN_COVERAGE.csv` vì nguy cơ nhiễm nhãn. Không đọc lại hoặc truy cập gián tiếp bảng đó; không dùng nó trong code/báo cáo. Phần chẩn đoán dùng frozen evidence và kết quả AG Q3.1.2 đã được khóa/đối chiếu, giữ thiếu nhãn passage là blocker rõ ràng.

[CLI cho AG](AG_HANDOFF.md). **Dừng sau Q3.1.3 offline**, không chặn Retrieval hoặc thay đổi pilot.
