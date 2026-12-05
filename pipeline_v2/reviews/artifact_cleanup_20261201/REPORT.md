# Dọn artifact cũ - 01/12/2026

Đã xoá 327 mục / 56,899 file, 8,881,896,060 byte (8.272 GiB). Giải phóng ròng khoảng 8.197 GiB sau khi giữ metadata và hồ sơ dọn.

## Đã xoá

- Cache thử nghiệm trước 26/11/2026 nằm ngoài dependency closure của bundle hiện hành.
- Output Pipeline V1 trong knowledge_base/outputs và knowledge_base/pipeline_v1/outputs.
- M0/M1 v1, navigation v1/v2 và artifact optimization/benchmark đã bị thay thế, ngoài dependency closure hiện hành.
- Thư mục TemporaryDirectory còn sót, MagicMock và Python bytecode cache ngoài snapshot.

Metadata tổng kết ở thư mục gốc của mục bị xoá được giữ chọn lọc trong preserved_metadata (manifest/seal/registry/summary/result/plan/usage). Không giữ toàn bộ raw events, trace và payload của run cũ bị xoá; các tài liệu/review cũ có thể còn trỏ về đường dẫn đã dọn. Không dùng các đường dẫn đó làm namespace resume.

## Giữ lại

Corpus nguồn, M0 v2/M1 v2/navigation v3/passages/full index/vector cache/sparse index, upstream của compatibility index, tokenizer, cache/c3full và cache/gw3; các namespace từ 26/11 trở đi không thuộc temp; checkpoint/gen272/gen88/preemption/accounting/unknown lineage; run 053591 và các báo cáo review.

Giữ tar bundle cũ (~11.6 GiB) vì bundle.build_overlay hiện vẫn yêu cầu tar local để tạo overlay mới. Giữ snapshot Qdrant (~4.7 GiB) và bằng chứng kiểm snapshot. Chúng có ngày cũ nhưng vẫn là dependency hoặc bản phục hồi đang dùng; không coi ngày cũ là đủ lý do để xoá.

## Kiểm tra sau dọn

- 650 file tracked: SHA-256 trước/sau không đổi.
- 46,441 file thuộc dependency hiện hành/base manifest: còn đầy đủ, kích thước không đổi. Không chạy full corpus hash audit.
- 5 upload items của cache/f053591/plan.json: đúng kích thước và SHA-256.
- Tất cả target đã biến mất; metadata giữ lại đúng SHA-256.
- Không sửa code/config/handoff cũ; không inference/deploy/remote mutation. Không cần chạy functional tests cho thao tác filesystem này.

Chi tiết: plan.json, deleted_file_inventory.json, deletion_results.json, protected_before.json, tracked_before.json, preserved_metadata.json và validation.json.
