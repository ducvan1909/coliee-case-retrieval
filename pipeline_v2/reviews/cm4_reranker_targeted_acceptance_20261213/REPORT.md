# Nghiệm thu replay 4B/8B cho query case 016438

Kiểm ngày13/12/2026 từ artifact local thật, không gọi inference/deploy/collect remote. `verify.py` kiểm lại source/worker/runtime/input pins, tám cặp admission/submission/receipt, call IDs, tokenizer lengths/usage và tái tạo evaluation đúng file đã lưu. `VALIDATION.json` giữ số liệu và SHA-256 evidence. Không sửa source input, owner, errors, receipts hoặc báo cáo lịch sử.

## Kết luận

Đổi reranker trên exact frozen inputs **có đưa thêm gold candidate cases vào shortlist**. 8B tốt hơn theo union gold recall trong diagnostic này; 4B lại thắng riêng search query [7]. Không có model nào giữ đủ4gold trong matched top10.

| Search query | Candidate case gold | 0.6B rank | 4B rank | 8B rank |
|---|---|---:|---:|---:|
| [7] | `097343.txt` | 14 | **2** | 26 |
| [9] | `033345.txt` | **1** | **4** | 34 |
| [9] | `026334.txt` | 16 | 16 | **7** |
| [11] | `033345.txt` | 15 | **7** | **8** |
| [11] | `073772.txt` | 23 | 29 | **3** |
| [11] | `026334.txt` | 27 | 23 | 30 |

Rank tính trên passages, top10 rồi deduplicate candidate cases, cùng tie-break source case_rank/hit_ref. Query contexts là [7]53passages, [9]108, [11]71; tổng232/model. Những gold không có passage trong từng pool không gán rank giả.

| Model | Unique candidate cases trong union3shortlists | Gold hits | Recall /4 |
|---|---:|---|---:|
| 0.6B |25|`033345.txt`|0,25|
| 4B |23|`033345.txt`, `097343.txt`|0,50|
| 8B |27|`026334.txt`, `033345.txt`, `073772.txt`|0,75|

8B làm mất `033345.txt` ở [9], lấy lại ở [11]; `097343.txt` tụt14→26. Do đó không thể mô tả8B tốt hơn ở mọi source target. Hợp hai model có đủ4gold là quan sát mô tả, tăng budget review; không chứng minh ensemble matched-top10 hoặc chính sách chọn model theo query sẽ đạt4/4. Chọn model sau khi nhìn gold từng query sẽ gây thiên lệch đánh giá.

## Thực thi và chi phí

Lineage có8distinctcalls:2inspect+6score;3calls kế thừa được giữ nguyên,5calls mới,0resubmission. Call4B đầu `fc-01M9PWZ5XAGJS6XVJQ3Z1618FE` thu lại đúng savedID; historical `TimeoutError`/clientwait12,047s không xóa. Complete marker và evaluation khớp continuation manifest. Receipt scoring hợp lệ đủ464pairs/116788inputtokens,0output; mỗi model58394inputtokens. Không coi tokenizer inspection là inference generation.

| Chỉ tiêu receipts |4B|8B|
|---|---:|---:|
| Tổng score_seconds /3requests |17,591s|30,848s|
| Containers scoring |2|1|
| Load time theo container |10,836s +11,611s|16,246s|
| Peak allocated VRAM |~7,59GiB|~15,31GiB|

8B score time khoảng1,75lần4B trên232pairs cùng batch1/BF16/L4. Score time gồm tokenization/padding/copy/forward theo worker, không phải GPU compute thuần. Không lấy clientwalltime có coldstart/network để suy throughput; không cộng load_seconds lặp trên receipts warm. CostUSD còn unknown, chưa đối soát rawbilling gồm CPUinspect/startup/idle/lỗi/collect. Bảng resource là receipt evidence, không live app-state audit.

## Ý nghĩa và bước tiếp

Đã xác nhận điểm yếu shortlist0.6B cho query case này có thể cải thiện bằng model lớn hơn mà không đổi pool/top10. Chưa chứng minh sửa được prediction rỗng hoặc final citationF1: gold lọt shortlist vẫn phải được so với đúng source target và evidence; `033345.txt` trước đó chỉ review theo [9] và giữ unresolved, trong khi4B/8B đưa nó vào [11] có ngữ cảnh khác.

Giữ production hiện tại. Nếu tiếp tục, so review trên source targets đã có gains/regressions và thiết kế tập query cases giữ riêng để đánh giá matched0.6B/4B/8B trước khi chọn model mặc định. Không tự dùng gold để routing hoặc tăngtopk, không rerun campaign cũ để áp model mới. Gói này hoàn tất; không có lệnh inference mới được cấp trong nghiệm thu.

Đường evidence chính: `cache/cm4-reranker-targeted-016438-20261213/{input.json,owner.json,execution/}` và `timeoutfix-v1/{manifest.json,run-owner.json,complete.json,evaluation.json,*-collection-*.json,ag-console.log,ag-4b.log,ag-8b.log}`. Source prepared/result và provenance được input pins liên kết; xem [handoff continuation đã thực thi](../cm4_reranker_targeted_timeoutfix_20261213/AG_RUN.md).
