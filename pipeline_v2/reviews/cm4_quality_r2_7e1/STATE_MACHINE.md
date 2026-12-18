# R2.7e.1 — state và accounting

Parent không có transition: INTENT gốc vẫn giữ nguyên, cùng reservation và provenance. B là authorization rủi ro riêng, không là PRE_SEND_PROVEN hoặc FAILED_SAFE. Phân loại mặc định R2.7e vẫn qua verifier cũ.

1. Audit + fresh report hợp lệ: REPLACEMENT_AUTHORIZED, chưa claim/gửi. Có admission, submission/call/receipt hoặc active/conflict thì chặn B và ưu tiên đường đối soát/collect.
2. Init: claim parent/attempt ở registry chuẩn, bind child/config/source/report. Child READY thiếu DB hoặc registry mất authority không được tự tạo lại.
3. Trước fence: lỗi chưa tiêu quyền, chỉ resume cùng child/config sau kiểm tra. Fence commit là điểm tiêu quyền, trước local intent và network.
4. Sau fence: orphan/mất row/rollback child, INTENT hoặc UNKNOWN mới đều chặn. Không tự gửi lại kể cả chưa lưu submission. Saved receipt/call được xác thực mới cho collect cùng attempt, không submit.
5. Replacement SUCCESS: receipt đúng vector/binding/call, raw lưu bền vững rồi commit DB. Mới cho23request còn lại và6alias. Một in-flight, retry0; lỗi đầu tiên dừng.
6. Late original: archive receipt và AG evidence riêng với checksum DB; winner giữ replacement. UNKNOWN của replacement không được che bởi original; hash/orphan sai chặn.
7. COMPLETE: selected153logical/124receipts/29alias đầy đủ; original UNKNOWN có thể vẫn tồn tại và unknown usage vẫn báo riêng. Khóa results trước evaluate/gold; không chọn theo score/gold.

## Allowance và usage

B child24requests/1827pairs/242batches/765476raw/1005272padded, gồm replacement89pairs/12batches/25219raw/39735padded. Kế thừa100physical/23alias; không charge lại parent hoặc alias. Original reservation giữ riêng, không trừ thành tiết kiệm hay hạch toán UNKNOWN bằng0.

Selected raw3590028/padded4896535 chỉ là tổng kỳ vọng theo bảng đầu vào; mock kiểm bằng engineered vectors. Historical125intent events không đồng nghĩa125sends đã đo. Nếu original đã gửi, risk envelope125requests/9526pairs/1252batches/3615247raw/4936270padded. Chi phí và latency thiếu evidence vẫn UNKNOWN.

Status gồm parent_original_reservations, parent_interrupted_intents, child_reservations, initial_child_allowance (có per_arm), current_child_remaining, known_raw_tokens, accounted_padded_tokens, unknown_usage, late_original và selected_winner. Late original được trình bày riêng khỏi selected totals.

Registry chuẩn cho cùng OS user/máy, canonical parent key được dùng cả proof/B. Không xóa lock, đổi root/child/config hoặc rollback để cấp lại. Rollback đồng bộ toàn bộ authority và child, hoặc đổi profile/máy, không được hệ thống local tự chứng minh; cần kiểm vận hành bên ngoài.
