# CM4 · Bảng cải tiến theo nhánh

Kiểm ngày 24/12/2026, main c019266. Bảng ghi theo commit. Có code trên nhánh chưa chứng minh cấu hình chạy đã bật tính năng. Chỉ ghi đã tích hợp production khi xác minh được cả phiên bản và đường thực thi. Dấu chưa xác minh không có nghĩa tính năng thất bại.

| Cải tiến | Nhánh và mốc triển khai | Kiểm thử hoặc replay | Đo thực tế | Production |
|---|---|---|---|---|
| Compact Survey E1 | compact-survey, 82d7619 | 70/70 nhu cầu lịch sử, 6/6 readiness | Hai query case chạy đủ tại 34dd508 | Thử nghiệm riêng |
| M1 kiểm giới hạn request | codex/review-efficiency-m1, 53761fc | 32 test, 10.000 đối chiếu, fixture 535 request | Chưa đo tác động live | Chưa có đường M1 tại main c019266 |
| M2b.1 gộp evidence | codex/review-efficiency-m2b1, def38da | 704 attempts, giảm 0,75% token local | Chưa đo live | Chưa xác minh |
| Case Profile | codex/review-quality, 5bcc30c và a667941 | Kiểm mode và resume, mặc định OFF | Chưa chứng minh F1 | Chưa xác minh bật |
| Context reranking | codex/retrieval-quality, a5fa871 và các mốc B2 retrieval | 51 search query đối chiếu | 8/12 ở shortlist, pilot Review chỉ truy vấn đầu | Thử nghiệm riêng |
| Runner B2 và B3 | codex/r32b-runtime-compat 563de0f, codex/r36b3-runner da0daf7 | Kiểm mock và fixture | Cần báo cáo nghiệm thu riêng | Offline |
| Công cụ P1.2 | codex/p11-context-profiling, 58383f0 | 25/31 điểm hợp lệ | Chỉ benchmark fixture | Offline |
| P1.2c–d đối chứng M1 | codex/p12-m1-paired; C0 d2ec85b, C1 f4412a7 | 41 test, 10.000 đối chiếu, smoke Review/Survey PASS; [handoff](../../reviews/cm4_p12_m1_paired/AG_HANDOFF.md) | Chờ AG đo fixture P1.2d | Chưa tích hợp |

## Đối chiếu M1

Đã kiểm cả định nghĩa và nơi gọi request_budget_limits ở runtime_snapshot.py và controller_budget.py. Có ở 53761fc, codex/review-quality 6a4cea5 và codex/retrieval-quality 2e852b4. Không thấy symbol ở main c019266, compact-survey bfcc9b7, codex/pipeline-runtime-quality 8c97cfd, công cụ 58383f0 và runner 563de0f, da0daf7. Kết quả này không loại trừ triển khai tương đương tên khác.

Khi nhận checkpoint mới, Main cập nhật dòng tương ứng cùng CM4_CURRENT.md. Ghi SHA, trạng thái mặc định, dữ liệu kiểm, bằng chứng chạy và phạm vi tác động. Đối chiếu code thực tế và pins trước khi kết luận nhánh thừa hưởng cải tiến.
