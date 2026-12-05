# Pipeline compact JSON — kết quả thực chạy và audit, 28/11/2026

**Nhánh runtime quan sát đã đạt; toàn ca P3 vẫn partial do hết ngân sách controller.** AG chạy một job `065831.txt` / `citation_native_v2` trong `cache/c3c2`. Codex chỉ kiểm artifact local, không gọi provider, deploy, retry hoặc mở namespace mới. P2 reasoning risk đã được chấp nhận, không mở lại vòng sửa semantic.

## Kết quả kiểm chứng

- **60/60 controller mới thành công**, `finish_reason=stop`, schema PASS, input parity khớp, compact policy đúng trên từng response (`xgrammar`, `disable_any_whitespace=true`, version `0.1.33`, app SHA `f75ce64a5c39a58660b0bcb8c64fc59f405a6a40207120a78efe09d9c22b887e`). Output **30–216 tokens**, cap 1024; **0 lỗi length, 0 retry, 0 unknown mới**.
- Thực hiện **60 action**: 26 `conclude_candidate`, 25 `open_candidate_passages`, 3 `conclude_search_query`, 3 `search_corpus`, 3 `show_context_page`. Ba tìm kiếm embedding/M3+Qdrant và ba rerank L4 đều thành công.
- **244/244 raw JSON seal** của 61 thư mục khớp (60 mới, một lỗi length kế thừa). Raw text/provider envelope/capture hash khớp. Payload hash, manifest fingerprint và schema của cả 60 lượt mới đã được kiểm lại.
- Ledger **508 events**; prefix events 2–267 khớp seed. Phần mới gồm 60 admission + 60 receipt + 60 action start + 60 action result + một terminal stop. Không có request/action đang chờ. Binding hiện hành khớp; các namespace lịch sử giữ nguyên hash.
- Audit source hash, byte offsets, nguyên văn và text hash của toàn bộ refs trong **31 quyết định** khớp nguồn. Nguồn A vẫn SHA `08c6f76c2686603667857d7519c2291dde5571f74455b0f33c5e841360fc136b`. Đây là provenance PASS, không phải kiểm đúng/sai pháp lý.

## Trạng thái còn lại

Run dừng ở `seq=508`: `partial`, `budget/controller_request_cap`, `error=null`, `native_final=true`, `safe_to_resume=false`, `whole_case_complete=false`. Đây là dừng đúng cap, không phải lỗi runtime mới.

Survey coverage giữ `full`, **21.403/21.403 bytes nội dung survey** đã assessed, unassessed 0; không đồng nhất số này với kích thước raw file. Có **4 query / 39 cặp / 37 candidate khác nhau**, 30 candidate đã nhận raw excerpts, tổng 173 excerpts.

**31 quyết định** gồm **1 `cites_B`, 4 `cites_other`, 26 `unresolved`**. Có 26 quyết định mới; selection `004268.txt` là quyết định kế thừa. `prediction=["004268.txt"]` vẫn `pending_selection`, không phải gold hay output toàn ca hoàn tất. Các `unresolved` không được đổi thành chứng cứ chắc chắn khác án.

Còn **25 source need approved chưa search**, **8 cặp chưa có kết luận**. Cả bốn query vẫn unresolved: **3 có closure `partially_resolved`, 1 chưa có closure**. Một số câu tự nhận “search complete/no positive findings” trong reason là lời model; trạng thái host vẫn giữ partial/unresolved và công việc chưa đọc. Audit không xác nhận những câu đó đúng ngữ nghĩa.

## Chi phí: phần mới và phần kế thừa

| Thành phần mới | Requests | Input | Output | Latency được ghi nhận |
|---|---:|---:|---:|---:|
| Controller | 60 | 263.068 | 5.345 | provider 636.161,208443 ms |
| Embedding | 3 | 242 | 0 | client RPC 1.678.920,768600 ms |
| Reranker | 3 | 49.909 | 0 | elapsed 1.115.317,210300 ms |
| Tổng delta | 66 | **313.219** | **5.345** | **3.430.399,187343 ms** |

Rerank padded input 73.584, reserved input 1.548.288. Controller transport elapsed 1.391.175,690100 ms, tool elapsed 2.872.597,723400 ms; các số này không cộng thêm vào tổng latency thành phần bên trên vì có chồng lấn. Bốn controller cold start khoảng 141,10 / 150,19 / 152,74 / 155,39 giây được giữ riêng. Tổng latency thành phần không được trình bày như wall time hoặc GPU compute thuần.

Phần kế thừa: **69 controller / 64 action**, một embedding, một rerank; **389.276 input / 14.570 output / 1.887.057,012370 ms**. Tích lũy native: **129 controller / 124 action**, bốn embedding, bốn rerank; **702.495 input / 19.915 output / 5.317.456,199713 ms**. Delta khớp cumulative trừ inherited; không cộng cumulative thêm lần nữa vào campaign.

| Campaign sau c3c2 | Kết quả |
|---|---:|
| Controller known receipts | 199 |
| Controller submission chưa biết usage (`cjson1`) | 1 |
| Controller charged / cap | **200 / 200**, còn **0** |
| Embedding / cap | 5 / 16, còn 11 |
| Reranker / cap | 4 / 8, còn 4 |
| Tổng component slot đã gán | 209 / 224 |
| Known input / output | **1.092.647 / 34.120** |
| Known component latency | **7.351.790,802041 ms** |

Usage `cjson1` vẫn unknown; cancel API ack không chứng minh terminal cancellation hoặc chi phí bằng 0. Giữ một reservation, max 6.717 input / 1.024 output riêng. Vì vậy tổng chi phí đầy đủ của campaign vẫn chưa biết.

## Nghiệm thu và điểm dừng

Lệnh audit local đã PASS:

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_citation_compact_pipeline_actual_20261128.audit
```

Kiểm read-only độc lập bằng implementer xác nhận event prefix, delta cost, reducer prediction, 31 nhãn, 25 needs, 8 cặp và budget stop. Reviewer advanced trước đó hết quota; không coi kiểm này là semantic review độc lập. Không chạy lại suite production cho thay đổi chỉ gồm audit và tài liệu.

**Chốt được:** runtime compact JSON trên 60 lượt liên tiếp, retrieval/rerank thật, checkpoint/provenance/accounting và budget enforcement trên nhánh đã quan sát. **Chưa chốt:** hoàn tất toàn ca, chất lượng citation/gold/F1 hoặc toàn bộ nghiệm thu P3. Không hứa mọi output tương lai đều không length.

Đã hết allowance controller của chiến dịch. Không run/recover `cache/c3c2`, không tự fork hoặc mở thêm budget. Bước tiếp theo trong phạm vi hiện tại là bàn giao kết quả partial và inventory còn lại; một lượt chạy tiếp cần được giao ngân sách mới cụ thể trước.

Artifact: [audit.json](audit.json), [run_hashes.json](run_hashes.json), [citation_provenance.json](citation_provenance.json), [remaining_work.json](remaining_work.json). Model reasons giữ nguyên; không đưa gold vào runtime payload hoặc ép ca chưa xác định thành đúng/sai.
