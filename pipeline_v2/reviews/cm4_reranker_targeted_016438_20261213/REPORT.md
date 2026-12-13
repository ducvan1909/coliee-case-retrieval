# Replay 4B/8B cho shortlist query case 016438

Chuẩn bị ngày 13/12/2026 theo yêu cầu người dùng. Đường mới nằm trong `pipeline_v2/experiments/cm4_reranker_targeted/`; dùng các worker Modal comparison 4B/8B hiện có, không sửa runtime hoặc campaign đã pin. [Lệnh và giám sát AG](AG_RUN.md).

## Câu hỏi kiểm tra

Run `selected10-evidencefix-20261213`, query case `016438.txt`, prediction rỗng; evaluate local xác nhận shortlist 52 candidate cases có 1/4 gold, 58 quyết định gồm 45 unresolved và 13 cites_other. Cả bốn gold có passages trong pool trước rerank trên hợp các search queries [7], [9], [11]. Gói giữ ba inputs này, gồm 53/108/71 passages, tổng 232 mỗi model. Không chọn lại passage, không thêm context và không đưa gold vào worker.

Baseline 0.6B lấy scores lịch sử và tái tạo đúng top-10 hit refs trong từng result. Ranks: [7] `097343.txt` 14; [9] `033345.txt` 1, `026334.txt` 16; [11] `033345.txt` 15, `073772.txt` 23, `026334.txt` 27. Union shortlist gold là `033345.txt`, recall 0,25. Top-10 là passages, sau đó mới gộp candidate cases; [9] có 8 candidate cases riêng biệt. Đây là phép đối chứng đổi model trên inputs đã chọn theo lỗi; không đo generalization hoặc final citation F1.

## Ràng buộc

- Canonical cache `cache/cm4-reranker-targeted-016438-20261213/`; prepare local lưu `input.json`, baseline evaluator chỉ đọc gold ở phía local.
- Tái sử dụng exact query/documents/order/source hash/offsets; source prepared/result bytes và worker source pins nằm trong input binding, validation tái dựng từ artifact thật.
- 4B revision `22e683669bc0f0bd69640a1354a6d0aebcfeede5`; 8B revision `77d193c791ed757ca307ee72715aa132723da912`. BF16, batch1, L4, cap8192, không truncate. Hai inspectors gate scoring; receipt kiểm model/revision/code/input/token lengths và scores.
- Tối đa 8 calls gồm 2 inspect + 6 score, 0 retry. Owner/admission ghi trước submit; saved call IDs dùng collect, không submit phần thiếu hoặc fresh lại sau lỗi. PAUSE và 1200s client wait cap giữ unknown trung thực.
- Không có hard USD cap; tokens tối đa bảo thủ 3.801.088 cho 464 scored pairs. Billing gồm startup/idle/error/unknown cần AG đối soát. Chi tiết trong AG_RUN.

## Kiểm và giới hạn

Real prepare/validate và baseline-only evaluation thực hiện local, không gọi model. Kiểm độc lập ở `tests.py` dùng mocks cho failure/unknown/fence/collect/receipt và kiểm artifact thật cho ranks/top10. Xem `VALIDATION.json` để lấy kết quả cuối, không suy số test từ báo cáo giữa chừng.

Read-only Modal app-list không trả output trong phiên chuẩn bị, đã hủy; chưa xác nhận live deployment/function IDs hoặc GPU trong đợt này. AG phải metadata preflight và đối chiếu remote receipts; thiếu deployment hoặc mismatch thì dừng, không tự deploy. Chưa có scores/quality 4B/8B cho query case này.

Codex không chạy inference/deploy. Không đổi model mặc định, không chạy lại baseline0.6B, embedding/retrieval/controller hoặc campaign production; mọi inference mới do AG/người dùng thực hiện theo handoff.
