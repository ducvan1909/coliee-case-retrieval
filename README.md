# COLIEE Task 1 — Pipeline V2

Hệ thống agentic truy hồi các candidate case được query case viện dẫn hoặc sử dụng, với đánh giá theo nhãn COLIEE. Namespace triển khai là `pipeline_v2/`.

Bắt đầu tại [CM4 hiện hành](pipeline_v2/docs/CM4_CURRENT.md) để xác định run, điểm dừng đã kiểm và tài liệu vận hành có hiệu lực. Đọc [quy ước làm việc](AGENTS.md) trước khi sửa.

- [Kế hoạch tổng thể](pipeline_v2/docs/plan/README.md).
- [Tiến độ theo mốc](pipeline_v2/docs/PROGRESS.md).
- [Bàn giao chi tiết và chuyển máy](CODEX_HANDOFF.md).
- [Quy trình giám sát AG](pipeline_v2/docs/CM4_AG_MONITORING.md).

Luồng hiện hành dùng CM4 local runtime, OpenRouter/Chutes, Qdrant local và Modal helpers. Codex chuẩn bị code và kiểm local. Người dùng hoặc AG thực hiện inference/deploy theo bàn giao.
