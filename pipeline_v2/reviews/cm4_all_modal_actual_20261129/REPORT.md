# Cloud CPU rehearsal đã đạt — 29/11/2026

**Chốt gate di chuyển dữ liệu và retrieval sang Linux/Modal: `PASS_CLOUD_RECORDED` cho 4/4 query, không inference mới.** Codex đã đối chiếu result/admission/submission/upload lưu local và kiểm nguồn của 230 passage từ 194 án. Chưa chạy native solver với model trên cloud hoặc nghiệm thu toàn án.

## Kết quả đã xác nhận từ artifacts local

- CPU call `fc-01M8K40BH4KX76AAX9TQFV9QVW`, run `cpu-diskfix-20261129-144108`. Admission, submission, receipt và result cùng run/bundle/call ID; không có model execution được cấp quyền.
- Manifest SHA256 `5ac3a7ee7e9d0cf687f34730998389e3a1de08e2488b44329577978578b81987`, bundle ID `5ac3a7ee7e9d0cf687f34730`, khớp upload và result. Code chạy gate và app khớp bytes đã pin trong manifest.
- 4 item PASS đúng thứ tự, document hash khớp nguyên văn và thứ tự inputs reranker trong gw3; source hash, byte offsets và trích đoạn 230 passage đều khớp nguồn local. Đường dẫn raw embedding chỉ project sang Linux trong memory; raw hash/call binding không thay.
- `provider_calls=0`, `source_mutations=0`, `old_cache_live_consumer_enabled=false`. Không biến cache/replay thành evidence đã được model nhận hoặc xét.
- 112 file gw3 và 3 launch artifact không đổi trong audit. C3full vẫn 870 event / 69 quyết định, prediction hiện có `004268.txt`; active action cuối và M3 embedding `dee22e95cb2544cf84323d88ecb2a2ae` vẫn `started`, token/receipt null. Không resume/resend hoặc reset campaign.

Audit chỉ local, **0 remote call của Codex**: [audit.json](audit.json), [source_hashes.json](source_hashes.json), [source_provenance.json](source_provenance.json). Không đọc gold.

## Thông tin remote do AG báo

Deploy CPU app PASS trong 5,352 giây: app `ap-QlORLRYmTKGLk3tERmm22b`, execute `fu-O4N52KjXa9x8FWLc9H4EeP`, image `im-RbAc0I5lLHXkWzplF6Y4u6`. Upload lần đầu PASS trong 375,723 giây; đủ bốn file, không upload `archive-source.json`.

Qdrant cloud 1.20.0 đã restore từ vector cache và full-verify **415.693 point**, ID/payload/vector/exact count, 0 embedding mới. Snapshot đã lưu 5.054.873.088 byte, SHA256 `d224fa8c2e9f8e9211a5efb2cf9ae9eb22a6c475563e34f0340543937f9e2ad7` tại `coliee-cm4-runtime-state-v1/verified-snapshots/5ac3a7ee7e9d0cf687f34730/collection.snapshot`. Preflight PASS, 46.419 file / 12.348.839.664 byte, 44,924 giây.

AG báo cuối run bốn app không còn task, không còn container, owner Dict rỗng; checkpoint generation 1 reason `rehearsal_complete` giữ preflight/replay. Codex chưa download lại raw remote snapshot/preflight/owner receipt; các số này được ghi rõ là AG-reported trong [ag_reported.json](ag_reported.json). Successful app control flow cũng yêu cầu các gate đó trước khi trả PASS, nhưng không thay bằng chứng raw chưa lấy độc lập.

## Đọc đúng các số thời gian

| Phần | Thời gian / phạm vi |
|---|---:|
| Upload dữ liệu lần đầu | 375,723 giây (AG) |
| Collect quan sát toàn rehearsal | 1.754,865 giây, khoảng 29 phút 15 (AG) |
| Cloud preflight | 44,924 giây (AG) |
| Replay 4 query, gồm khởi tạo/setup/preparation | **21,513 giây** (saved result) |
| Tổng phần query search có timer | **7,549 giây** |
| Trong đó gọi Qdrant dense | 2,311 giây |
| Kiểm dense metadata/vector | 3,080 giây |
| Query vector validation | 1,681 giây |
| Readiness | 0,199 giây |

29 phút gồm scheduling/startup, extraction/hash, restore/verify toàn DB, snapshot và replay. Chưa có đủ mốc để tách chính xác từng phần hoặc gọi đó là CPU busy/billing. Restore batch 0→6400 khoảng 13 phút theo log AG, không phải toàn bộ 29 phút chỉ tìm bốn query. Snapshot đã có để tránh ingest lại, nhưng thời gian restore snapshot ở lần sau **chưa đo**.

Chênh 21,513 − 7,549 = 13,964 giây gồm khởi tạo session/source tools và chuẩn bị/đối chiếu passage; không quy toàn bộ thành init vì chưa có sub-timer. Replay dùng **lexical/BM25 results đã chuẩn bị ở gw3**; `case_bm25_seconds`/`passage_bm25_seconds` trong response là timing lịch sử được giữ lại, không phải phép đo BM25 mới trên cloud.

Không so thẳng cloud 21,5 giây với local 9,1 giây để kết luận nhanh/chậm: local phase benchmark bỏ init, còn cloud replay có init và điều kiện cache/phần cứng khác. Chưa có paired benchmark fresh retrieval hoặc whole-case speedup. Zero-model rehearsal cũng chưa đo helper GPU queue/cold start/idle.

`numerical_differences=[]` trong receipt nghĩa là không có dense differences được gate ghi nhận. Gate vẫn cho phép và normalize sai số fallback case-local BM25 origin score trong 1e-12, không log riêng những sai số đó. Vì vậy không gọi mọi floating-point field bit-identical. Candidate/order/source/spans và ordered document text phải khớp theo gate.

## Chi phí và việc còn lại

Số byte payload giải nén là 12.348.839.664; tổng logical file upload gồm tar padding và manifest là **12.448.197.180 byte**. Cả hai không phải số network wire/billing đã đo. Có thêm snapshot khoảng 5,05 GB và checkpoint trên Volume. Giữ cả hai failed deploy trước, image builds, upload và CPU rehearsal trong accounting; model tokens = 0 không có nghĩa tổng chi phí = 0. Billing, CPU-seconds và peak RAM còn unknown.

Không cần lặp upload, full restore hoặc CPU rehearsal hiện tại chỉ để có thêm PASS. AG_RUN diskfix đã đánh dấu dùng xong. Giữ Input/State Volume và checkpoint/snapshot đã trả chi phí tạo.

Bước tiếp theo là nối runtime cloud vào native execution có reuse dữ liệu/cache, trước khi phát sinh model call:

1. **Cho phép reuse snapshot theo binding dữ liệu.** Code hiện key snapshot bằng bundle ID/full manifest hash, nên một overlay code mới có thể khiến phải restore/verify toàn corpus lại dù data không đổi. Thiết kế key/attestation theo collection, Qdrant version, source/vector/full-manifest binding; chỉ tái dùng snapshot cũ khi chứng minh data tương đương. Đây mới là đề xuất, chưa sửa hoặc deploy trong audit.
2. **Nối live cache/prefetch vào native worker**, giữ permit/closure/revision/source/query/pin checks và chỉ publish evidence khi action hợp lệ. Bốn item hiện chỉ diagnostic, chưa là live cache consumer; native entrypoint hiện vẫn chạy engine tuần tự.
3. **Xử lý explicit protocol cho active unknown c3full.** Không fresh-restart án hoặc xóa action/admission để né unknown. Chuẩn bị continuation/recovery có audit và budget lineage trước; vẫn giữ usage unknown nếu thiếu receipt. Cjson1 unknown không bị xóa.

Chưa cấp launch config native hoặc gửi request mới. Gate migration CPU/retrieval đã đạt; full pipeline với model, chất lượng viện dẫn và tốc độ end-to-end vẫn chưa được nghiệm thu.
