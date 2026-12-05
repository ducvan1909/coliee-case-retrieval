# Kết quả terminal partial và lỗi host — 01/12/2026

Run `cpu-delta-gen272-20261130-01`, call `fc-01M8PPF7FYXPV98GZHMM1DYS6B`, kết thúc **partial**, không phải complete. Đã chạy thêm 99 controller requests/actions, không retry, dùng hết 5 cache; tổng 614 requests/608 actions. Mới 419.805 input/8.198 output tokens, provider latency 1.023,837s. Campaign known floor 3.636.913 input/74.043 output, billing và unknown lịch sử chưa đầy đủ. Còn trần 715 controller requests/716 actions/7 embedding/8 reranker. Không có inference, deploy hoặc RPC mới bởi Codex ở bước kiểm này.

## 1. Tính toàn vẹn được kiểm tới đâu

Đã giữ bản byte nguyên gốc của gen302, gen303, terminal tail, native result và telemetry trong `inputs/`. SHA gen302 khớp parent của gen303; SHA gen303 khớp correctness head của telemetry. Tail302/2.203.917byte khớp descriptor, chứa receipt2447 → action_started2448 → success result2449 → run_stopped2450. Native-result/10.350byte khớp descriptor gen303 và kết quả function sau khi bỏ trường terminal telemetry. Trace/stderr khớp SHA trong telemetry; usage cuối trace bằng kết quả function. Hashes ở `source-hashes.json`.

Chưa tải/restore toàn bộ delta chain, nên không gọi đây là full audit độc lập toàn prefix 2053→2450. Modal idle/globalowner=None dựa trên báo cáo AG sau chạy, Codex không gọi lại Modal. Không sửa native receipts, gen272, source ledger, raw response hay báo cáo AG để làm kết quả trông tốt hơn.

## 2. Đã đánh giá phần quan sát, không chờ whole_case_complete

Hướng dẫn trước của Codex đòi whole_case_complete trước khi mở gold là quá chặt: evaluator hiện có hỗ trợ partial với `observed_metrics_full_denominator`, trong khi `final_micro=null`. Đã dùng đúng chế độ này, sau khi xác minh terminal suffix/result. Gold chỉ đọc offline từ `data/task1_train_files_2026/clean_task1_train_labels_2026.json`, SHA `4051ea64cc65153237fc7837329b994b12ba2e4ad8bf197eb8c4f166dbd914e3`; không đưa vào payload hoặc sửa runtime.

Prediction hiện có chỉ `004268.txt`, không nằm trong gold. **TP=0, FP=1, gold denominator=5; precision/recall/F1 quan sát đều0.** Đây là kết quả provisional của output partial, không phải F1 cuối toàn án hay giới hạn dưới bảo đảm. Không coi các cặp chưa xử lý là model negatives.

| Gold | Vào shortlist | Đã raw exposed/được chốt trong ít nhất một need | Được chọn |
|---|---|---|---|
| 013935 | Có | Có, `cites_other` | Không |
| 047054 | Có | Có, `unresolved` và `cites_other` | Không |
| 093806 | Có | Có, `cites_other` | Không |
| 028315 | Chưa thấy | Chưa thấy | Không |
| 074546 | Chưa thấy | Chưa thấy | Không |

218 unique cases vào shortlist, 192 raw exposed và đã có ít nhất một quyết định; 3/5 gold tới shortlist, 0/5 được chọn. Không có đủ full retrieval union/rerank pool của cả run để kết luận hai gold còn lại chưa từng được dense/BM25 tìm thấy. Gold áp dụng ở mức case; bác một gold tại một need dẫn nguồn khác có thể đúng, không tự gán mọi quyết định local là sai. Chưa kiểm ngữ nghĩa tất cả42 `cites_other`.

`metrics.json`, `funnel.json` và `provenance.json` giữ chi tiết. 16 refs của các quyết định focus đều đối chiếu được text/hash/offset với nguồn gốc.

## 3. Một lỗi nhận diện rõ từ nguồn thật

`identity-diagnostic.json` giữ nguyên quyết định, refs, văn bản và ngữ cảnh:

- A=`065831`, SHA `08c6f76c2686603667857d7519c2291dde5571f74455b0f33c5e841360fc136b`, bytes `[19704,20051]`: A chỉ rõ Justice Michel Shore, paragraph22, lập luận misrepresentation/H&C và việc regulation trở nên meaningless.
- B=`047054`, SHA `21ae25d4f6d29e1c39aea59293c126d671aa329948e2d43385e83fb9c5c25ea2`: header là Shore; refs `[7484,8846]` chứa paragraph22 khớp lập luận A. Cuối đoạn B có viện dẫn một án FCA khác. Model thừa nhận đoạn khớp nhưng chốt `cites_other` vì viện dẫn FCA. Đây là evidence mạnh của lỗi đã nhắm tới: **B dẫn C không phủ định A đang dẫn B**.
- B được chọn=`004268`, SHA `7c9e0434dcb295d973b16948f200fbddff5c094dbe9f3452164d92227594d4ba`: cũng Shore và chủ đề H&C, nhưng paragraph22 nói Suresh/trọng lượng yếu tố; không có các cụm rendered meaningless/special dispensation/misrepresentation/family separation của nguồn A. Lý do chọn dựa vào cùng judge/chủ đề/người nộp đơn Hàn Quốc, chưa nối đúng quyết định được A viện dẫn.

Hai frozen admissions và model receipts được giữ ở `decision-requests/`; rendered prompt/schema/aliases/token parity được kiểm qua manifest gốc đã pin trong bundle và exact tokenizer, lưu `decision-payloads/`. Select004268 dùng3.202input/199output (seq220/221); reject047054 dùng6.717input/153output (seq268/269). Đây là quyết định lịch sử kế thừa, không phải hai trong99 calls mới. SDK call arguments không có artifact độc lập để so lại, nên không tuyên bố đã kiểm remote wire toàn run. Không sửa nhãn sau chạy hoặc gửi model judge khác.

## 4. Partial không chỉ do một embedding cũ

Stop cuối là `external_unknown_work_remaining`. Unknown `dee22e95cb2544cf84323d88ecb2a2ae` vẫn không có bằng chứng đủ để resend: ledger chỉ có `started`, receipt/tokens/elapsed/error null, reserve69input. Mã M3 ghi started ngay trước encode/RPC; thiếu receipt không chứng minh chưa tới provider. Không tạo abort giả, refund hoặc gửi lại.

Nhưng “không còn công việc độc lập” là diễn giải quá mạnh. `blocked_only()` chỉ kiểm approved gates và việc mọi query đã có conclusion. Cả28 query đều `partially_resolved`, còn41 cặp chưa final; model đóng query cuối dù reason tự nói còn2 candidate cần review. Query đã conclude bị loại khỏi active list. Vì thế không thể suy ra 41 cặp đã được xử lý hoặc chỉ cần giải một embedding là xong.

Ngoài ra,188 quyết định `unresolved` đã final/khóa vẫn bị completion reducer tính là unfinished; `engine.stop` chuyển complete thànhpartial khi còn unresolved. Với `insufficient_evidence → not_select` là kết luận hợp lệ, yêu cầu complete hiện đang trộn “đã xử lý workflow” và “đủ chứng cứ ngữ nghĩa”. Ngay cả giải được embedding cũng chưa đảm bảo whole_case_complete. Chưa đổi stop policy, nhãn hoặc reopen quyết định trong đợt này.

## 5. Tốc độ: tìm được lỗi host thực sự

| Khoảng đo trong trace99lượt | Tổng | p50 |
|---|---:|---:|
| compile_context | 2.386,799s | 23,923s |
| controller_remote_wait | 3.073,163s | 15,642s |
| GPU inference, nằm trong wait | 1.023,837s | 6,570s |
| wait kết thúc → controller_receipt | **2.364,343s** | **23,967s** |
| execute_action | 42,646s | 0,238s |
| action kết thúc → guard | 4,487s | 0,045s |

Báo cáo AG thiếu khoảng39m24s trước receipt; khoảng này đi qua engine.reply/validation/budget, không được tự quy cho checkpoint. Tổng collect khoảng9.642,935s. Trước trace origin có khoảng1.615s, rồi startup guard115,429s; chưa đủ phase evidence để gán toàn 28phút startup cho FUSE. GPU có đổi startup metadata/container ởcall90, không chạy liên tục một container cả run.

**Lỗi được sửa:** `_usage_reason()` lấy `state.requests[request_id]` trong vòng lặp receipt. `StateView` deepcopy cả requests collection mỗi lần, gây N lần copy toàn lịch sử cho N receipts; prepare và reply đều đi qua guard này. Đã chuyển sang lấy requests/receipts mỗi collection một lần. Không đổi caps, unknown policy, overage checks, schema, model hoặc prompt.

Benchmark local dùng admissions thật gen272 và StateView, so hàm cũ lấy từ overlay đã deploy với bản sửa, mỗi mốc3lần:

| Requests | Guard cũ median | Bản sửa median |
|---|---:|---:|
| 100 | 1,070s | 0,016s |
| 300 | 5,755s | 0,048s |
| 515 | **15,018s** | **0,083s** |

Chi tiết `budget-benchmark.json`: mỗi collection còn1read, mọi outcome như cũ. Không suy đây là tốc độ solver mới trên Modal, cũng chưa đo terminal614requests. Trace không có timing_breakdown đủ để gán chính xác toàn bộ23,9s cho riêng hàm guard, dù source defect và benchmark xác nhận chi phí lớn. Memo37hits/278misses chỉ theo từng compile;340source_opens không gồm verify_sources_fresh rereads, nên không kết luận chúng là toàn bộ I/O.

Kiểm Main20testsPASS0,264s (budget/evaluator/actual partial binding). Reviewer độc lập8testsPASS và so600 randomized+14boundarycases với guard đã deploy: mọi kết luận budget/unknown giữ nguyên. Bản sửa **chỉ ở local**, chưa deploy; bundle5e2156... và runplan đã seal được giữ nguyên, sẽ không còn khớp working tree sau sửa controller_budget.py. Không dùng plan cũ để submit/collect lại terminal run.

## 6. Việc nên làm tiếp

Đã có đánh giá ngữ nghĩa quan sát, không cần một vòng live gate nữa để mở gold. Giữ terminal partial này làm baseline thất bại có provenance. Trước lần live tiếp theo, cần chốt lại completion/đóng query để phân biệt final-insufficient với chưa đọc, và quyết định cách giữ/giải quyết unknown cũ. Không tự resend unknown hay chạy lại188 quyết định đã khóa. Host fix có thể đưa vào bundle mới khi có scope chạy mới; lỗi suy luận nêu riêng theo yêu cầu đã chấp nhận giới hạn model, không âm thầm thay prompt/model hoặc thêmjudge.
