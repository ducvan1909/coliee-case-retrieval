# Context nguồn chung cho hai bước reviewer — 05/12/2026

## Quyết định và phạm vi

User yêu cầu dùng cùng bộ context nguồn query writer đã thấy ở bước đọc/gom evidence và bước quyết định query case có viện dẫn candidate case. Search query đi kèm như hướng tìm kiếm, không phải bằng chứng nguồn. Model, corpus, retrieval settings, shortlist, cap và final citation labels giữ nguyên.

Lưu context từ request thực sự tạo search query được chấp nhận, sau projection/compaction; không suy ra từ context nội bộ hoặc tự mở rộng paragraph rồi gắn nhãn đã thấy. Giữ nguyên văn, hash, byte offsets, lineage và origin request. Batch có thể chia sẻ context nhưng phải bind đúng từng need/search query. Group/revise/regeneration cần origin tương ứng.

## Hành vi

1. Capture bộ nguồn của query case tại accepted writer action; kiểm văn bản hiện diện trong actual wire input. Không capture request không thành công hoặc preview chưa nhận.
2. Gắn bộ nguồn với query case hash, need/choice revision, search query hash và origin request.
3. Truyền qua source need/events/runtime projection. Restart phải phục hồi cùng bộ nguồn.
4. Assessment và identity đều hiển thị context nguồn chung và search query, cùng evidence candidate case riêng.
5. Context hiển thị độc lập với selected evidence refs. Không tự gán bound hoặc mở rộng source hypothesis thành toàn paragraph. Cho phép chọn refs nguồn phù hợp để kết luận.
6. Giữ các lượt đọc thêm hiện có; phần mới là evidence bổ sung. Không thay core bằng phần đọc mới.
7. Đếm token trên actual projected wire và schema bằng tokenizer đang pin. Không cắt core để fit; giữ draft/unfit và không tăng cap.

## Compatibility

Engine mặc định legacy. New configured spec v2 bật `query_source_context_policy=writer_source_v1`; configured v1 và fresh v6 giữ reconstruction cũ. Không hotpatch run, owner/grant, checkpoint hoặc source snapshot đã seal. New code cần manifest/bundle mới trước khi deploy; các lệnh lịch sử không áp tính năng mới.

Replay generation có capture/proof riêng; không bật feature bằng cách diễn giải lại lịch sử dưới policy mới. Artifact thiếu bằng chứng context thì báo thiếu, không đoán.

## Nghiệm thu

- Actual wire của assessment/identity giữ đủ nguyên văn bộ nguồn writer, không chỉ có ID/hash.
- Refs context dùng được nhưng chỉ subset được chọn tham gia source hypothesis.
- Batch/group/revision/switch-candidate/restart không lẫn bindings.
- Sai hash/offset/source/query/context bị từ chối; query literal không bị alias.
- Packet vượt cap không mất core hoặc draft và không gọi provider.
- Legacy specs vẫn được reconstruct theo contract của chúng.
- Kiểm semantic và token/call/latency bằng đối chứng AG riêng; local PASS không chứng minh F1 tăng.

## Phân công

Main chịu activation versioned configured/runtime và docs, nghiệm thu. Implementer chịu capture/propagation/review/ref handling cùng regression tests. Tester advanced kiểm độc lập source/display/target invariants và code cuối. Codex chỉ local; AG deploy/inference sau immutable package/allowance riêng.

Xem báo cáo triển khai và kiểm thực tế tại [REPORT](../../reviews/cm4_shared_query_context_20261205/REPORT.md).
