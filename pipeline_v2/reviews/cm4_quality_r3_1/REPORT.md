# R3.1 — Tái dựng shortlist offline

**Nghiệm thu code/local bằng fixture synthetic.** Nhánh codex/retrieval-quality, base `1078845b935eebf5109a22b2faf90c4aa3a5703e`; quyết định main `0ff9bace404fae5b78e9872c1197044a628c144b`. Không merge main, không sửa production/policy/harness/pins. Không inference, retrieval, rerank mới, Qdrant, database thật hoặc chuẩn bị campaign.

## Kết quả triển khai

Module mới `pipeline_v2/experiments/cm4_r31_shortlist/` có CLI reconstruct và refs-audit. Full mode kiểm inventory/hash mọi artifact được tham chiếu, bundle/scorer/documents/source bytes, đủ153logical/124selected receipt/29alias, signature/lineage, replacement winner và canonical result/evaluation seals. Không lấy attempt101 gốc hoặc bản original về muộn thay replacement.

Dùng select_baseline_shortlist hiện hành với review_limit10: sort (-score,case_rank,hit_ref), cap passage trước dedup candidate case. Git diff policy giữa commit B2 gốc015320c và base hiện hành rỗng. Giữ nhiều hit cùng candidate case, không đổi passage selection, K hoặc pool.

HITS.csv, PAIR_DELTA.csv, REPLAY_READINESS.json và SUMMARY.json phân biệt mất/thêm candidate case, giữ cặp nhưng đổi refs, đổi global rank/order, đổi score, thay cả order/score và metadata-only. Attribution/origins/open_ref có nguồn sidecar thì giữ binding, thiếu thì UNKNOWN. Bốn mẫu số hit/candidate-per-search/unique-need-pair/query-case-pair giữ riêng run. Bảng delta không dùng gold.

Chế độ refs-only chỉ audit dãy refs từ evaluator, không tái lập vector hoặc suy candidate case/need/span. Mọi output có mode/giới hạn rõ. Summary full mode có integrity và provenance hashes để lần tới input/result/policy; output không cấp quyền chạy Review.

## Kiểm thử đã thực thi

- Implementer: **19/19 PASS,104.818s**. Tester độc lập: **19/19 PASS,105.928s**. Không skip. Coverage và log tại TEST_MATRIX.csv, IMPLEMENTER_TESTS.txt, INDEPENDENT_TESTS.txt.
- Regression: **34/34 PASS,0.335s**, gồm DualSearch/shortlist/evidence31ca và complete-merge evaluator3ca. Không chạy lại suite harness/state không bị thay đổi.
- Rehearsal CLI trên source cuối:51scopes/153arms/124receipt/29alias, toàn102dãy Top10 BASELINE/CONTEXT khớp oracle sort độc lập. Source và manifest bất biến. CLI reconstruct/refs-only exit0, output đã tồn tại exit2, expected-ref đảo thứ tự exit3. HITS tính từ score không đổi khi dãy kỳ vọng bị đảo.
- Core rehearsal chặn socket và sqlite3.connect. Không client/provider/database call. Raw model data, scores, nguồn và labels trong fixture đều giả.
- Scenario tích hợp riêng: all-ties; giữ2hit cùng candidate case;510hits/side,261candidate case cộng theo search query xuống256unique need–candidate pair do đúng5candidate giao trong cùng run. Cross-run case/search/need giống nhau có giao candidate vẫn tách riêng. Oracle tie/order PASS. Reviewer độc lập đã kiểm phép tính; assertion giao candidate giữa run được bổ sung và rerun PASS.
- Profile b2 positive winner unit dùng identity/protocol patches cô lập trên dữ liệu giả để kiểm nhánh binding/physical-child; không phải kiểm real capture/provider.

| Nguồn | Hits BASELINE/CONTEXT | Candidate case theo search query | BASELINE refs rời Top10 |
|---|---:|---:|---:|
| Fixture CLI synthetic | 510/510 | 510/510 | 20 |
| Fixture ties/shared-need synthetic | 510/510 | 261/261 | 0 |
| Mốc thật từ kế hoạch để AG đối soát, Codex chưa chạy | 510/510 | 473/457 | 262 |

Không hardcode mốc thật để dựng hit hoặc ép MATCH. Chênh giữa fixture và mốc thật không là baseline drift; chúng là các dữ liệu khác nhau.

## Khả năng tái dựng Review

[STATE_AUDIT](STATE_AUDIT.md) lần source từ DualSearch.finish qua observation/normalization, read grants, query_review events, passage_review compiler và fitting. Có thể tái dựng shortlist và fragment nguồn đã bind từ bundle. Chưa đủ để tái dựng observation nguyên trạng, quyền đọc, literal bytes sau fitting, Review receipt hoặc state trước Review; các lớp đó vẫn UNKNOWN với lý do/artifact cần có.

Thẻ survey được compiler sắp theo candidate case ID, còn lịch request thực phụ thuộc active session, survey/raw exposure, catalog/current, conclusions/pending và lựa chọn hành động. Top10 rank không phải lịch Review. Cùng ranked refs/score cũng không chứng minh cùng model input. Metadata không được cung cấp không thể coi là giống. Review có thể thay memory, source-need progress và search query/request sau; replay shortlist trên các query B2 đã cố định không là chạy phản thực toàn pipeline.

Không tái dùng verdict hoặc chuyển usage lịch sử sang CONTEXT. review_replay_ready=false ở full reconstruction v1. Chưa đủ bằng chứng common state/post-fit input để đề xuất phép chạy R3.2; R3.2/Q3 không được thực hiện.

## Phạm vi bằng chứng và giới hạn

Codex chỉ tham khảo schema evaluation/results_lock và metadata CHECKSUMS tại checkout main, như FILTERED_SCHEMA.md. Không mở DB thật, chạy continuation hoặc dùng vector/gold/verdict thật cho tests. Không chạy CLI R3.1 trên gói measurement thật. AG giữ audit độc lập/checksum trước khi dùng CLI trên JSON đã khóa, so từng ID/order và giải trình mismatch hai chiều.

Reranker receipt VERIFIED là kiểm cấu trúc/model/input/result binding của dữ liệu cung cấp, không chứng minh ngữ nghĩa COLIEE. Attribution sidecar chỉ có structural binding; không tự suy hoặc xác nhận attribution pháp lý. Sidecar có key gold/verdict/audit/label bị từ chối; thiếu metadata báo UNKNOWN, không âm thầm bổ sung từ báo cáo gold.

Guard path chặn symlink/junction, resolved path ra ngoài root, NTFS ADS và mọi reference không có trong inventory trước đọc. Output phải mới và ngoài source; input và external manifest được kiểm lại sau xử lý. Đây là công cụ offline trên nguồn được AG khóa, không là giao dịch snapshot chống một host/writer đối kháng có thể đổi rồi phục hồi dữ liệu trong lúc đọc.

Bàn giao: [AG_HANDOFF](AG_HANDOFF.md), INPUT_SCHEMA.json, PASSAGE_METADATA_SCHEMA.json, OUTPUT_CONTRACT.md, hai script validate_cli/validate_groups và mẫu nhỏ examples/. VALIDATION.json giữ source hashes và phân loại bằng chứng. **Dừng sau R3.1.**
