# R3.2b.3 · Xử lý ba bộ pin cho pilot Review

**21/12/2026 · Mở R3.2b.3b offline theo mục 6.13.** Tiếp tục trên `codex/r32b-runtime-compat` từ `4d29e0978d182faca05ad2e196c653efadf1b48b`. Codex và AG đạt 90/90 ca trên ba runtime, gồm ba đối chứng không cài guard. AG xác nhận 20/20 test, không có kiểm tra bắt buộc nào UNKNOWN. Trạng thái BLOCKED_WAITING_AG cố định trong openrouter_cli.py trước khi có đối chiếu độc lập. Giữ nguyên CLI và báo cáo cũ.

Bằng chứng AG tại `pipeline_v2/reviews/cm4_r32b5_ag_verification_20261221/AG_R32B5_VERIFICATION_SUMMARY.json` trên máy kiểm, SHA-256 `abf82637d61f97fa3c747a64029beac459e4cb964371920e4a3a30105eee26db`. Đối chiếu 4/4 checksum đạt. Body đã lưu và refit khớp 1.735/1.735 attempt, gồm 5 prefix với 224 request và 340 lượt ref. Raw HTTP, proof B2 thiếu và pool trước khi cắt vẫn UNKNOWN trong lịch sử. Không suy ra quyền delivery từ refit. Kiểm trực tiếp đường gửi, fitting và recovery bằng HTTP giả trong từng worker, chặn khi thiếu proof bắt buộc. Chưa cấp chứng nhận vận hành.

Đã duyệt ngày 20/12/2026. [Phạm vi pilot hiện hành](CM4_R32B_PILOT_AG.md) giữ nguyên. Gói bằng chứng local tại pipeline_v2/reviews/cm4_r32b2_ag_verification_20261220/ gồm CODE_PIN_AUDIT.json, RUNTIME_READINESS_BLOCKER.json và PROBE_STATUS.json. Cập nhật ngày 21/12 theo [điều kiện mở lại 3b](CM4_R32B5_OPENROUTER_GUARD.md).

## Kết quả kiểm độc lập

Main đọc các PLAN.json theo plan_path từ CODE_PIN_AUDIT.json. Với mỗi khóa manifest.code, tra đường dẫn bằng git ls-tree -r, đọc blob nguyên byte bằng git cat-file --batch và so SHA-256 với giá trị trong plan. Thiếu file tính là sai. Các commit sau là phiên bản khớp nội dung đã pin, chưa chứng minh đây là HEAD lúc chạy hoặc mọi dependency ngoài bảng đều tương thích.

| Query case | Git commit khớp | Khớp mỗi plan | Lệch ở 56235d5 | Lệch ở 2e852b4 |
|---|---|---:|---:|---:|
| 024310.txt, 053591.txt | 638ebda3692a0a97057db63a38004526883d7a71 | 206/206 | 10 | 19 |
| 016438.txt | a250c887cd636630c6b33bcf67c2e17d1c06d528 | 209/209 | 7 | 17 |
| 038947.txt, 028250.txt | fcd2e0ffeab91742978bb5a20b3db72934b0a77c | 213/213 | 0 | 13 |

Tổng 1.047 đối chiếu theo từng plan, có lặp file giữa các plan. Một checkout main không giải quyết ba nhóm đầu. verify_runtime_code kiểm cả assets_root và executing_root. Không chỉ trỏ assets_root sang checkout cũ trong khi process tiếp tục import mã từ nhánh khác.

## Kiến trúc đã duyệt

Giữ một pilot, một registry, một phạm vi 5 nhóm và 10 phiên. Điều phối riêng, dùng process cách ly cho từng bộ pin. Mỗi cặp BASELINE và CONTEXT phải dùng cùng code, model, tokenizer và guard. Báo kết quả theo nhóm phiên bản. Không coi đây là thử nghiệm một phiên bản Review chung trên cả năm query case. Nếu cần runtime đồng nhất, phải thiết kế migration riêng và đánh giá lại đối chứng trước khi thay.

## Prompt Codex Retrieval · Hai checkpoint liên tiếp

Đọc AGENTS.md, CM4_CURRENT.md, báo cáo R3.2b.2 tại 2e852b48914f03f213d6a91f0f5b0da7e833cde7 và các tài liệu liên kết. Dùng worktree hiện có trên codex/r32b-runtime-compat, tiếp tục từ commit R3.2b.5 đã nghiệm thu. Đọc kế hoạch từ main mới nhất. Không merge cả nhánh thử. Chỉ mang sang các module pilot, pool và dependency cần thiết đã rà soát. Không ghi đè file runtime đã pin. Codex dùng fixture/mock, không tạo campaign, prepare hoặc inference thật. Main phân công implementer và tester độc lập. Kiểm cuối, commit, push và bàn giao từng mốc. Worktree có sẵn tại C:/Users/ducva/.codex/worktrees/r32b-runtime-compat/coliee-case-retrieval. Đọc mục 6.10 và hướng dẫn này từ checkout main vì base cũ chưa chứa quyết định mới. Mốc a đã phát hiện lỗi delivery. Chỉ tiếp tục mốc b khi Codex và AG cùng xác nhận điều kiện R3.2b.5 đạt. Nếu phát hiện sai lệch từ AG, xử lý trước bước phụ thuộc.

1. R3.2b.3a kiểm tương thích trước mạng. Tạo công cụ kiểm ma trận đường dẫn, hash, import thực tế và API trên ba phiên bản. Dùng git blob để phát hiện thiếu nguồn và kiểm lại byte trên filesystem khi checkout. Kiểm nhanh trước bước dựng pool tốn RAM, vẫn kiểm lại tại preflight và execute. Tách chi tiết mã điều phối khỏi mã thực thi. Kiểm các import bắc cầu, Engine, Ledger, RunIdentity, transport, tokenizer, InputPolicy, recovery và profile. Liệt kê thay đổi về hành vi và guard của các bản vá sau từng phiên bản, nhất là fcd2e0f. Nếu thiếu bảo vệ bắt buộc hoặc API không tương thích, dừng phần phụ thuộc và báo bằng chứng. Không tự hạ guard hay chuyển sang runtime mới.
2. R3.2b.3b sau khi đạt điều kiện mục 6.13. Tách worker process theo bộ pin, không dùng đổi sys.path trong process đã import. Gắn binding cho source, môi trường, runner bổ sung, assets, plan, prefix và session. Tái dùng tài sản kiểm đúng digest mà không sao chép credential. Giữ kiểm đầy đủ cả hai root. Một registry điều phối duy nhất, chống gửi trùng sau crash hoặc thay worker. Không cấp lại ngân sách, tính prefix một lần, không dùng lẫn state hoặc receipt. Thử cả ba bộ pin qua đường native với transport giả và 5 × 2 phiên. Test sai phiên bản, pin xung đột, sai import, worker đã dừng, in-flight, timeout, đổi plan sau seal, scope thứ hai và mất registry. Không chạy lại lịch sử.

Mỗi mốc lưu CLI, báo cáo, ma trận, giới hạn và lệnh tái hiện trong pipeline_v2/reviews/cm4_quality_r3_2b_3a/ hoặc cm4_quality_r3_2b_3b/. Không commit ledger, corpus hoặc gói vận hành.

## Prompt AG · Khi có bàn giao

Kiểm độc lập ma trận trên cả 5 plan và checkout thực. Giữ nguồn chỉ đọc. Sau mốc a báo kết quả offline, chưa chạy thật. Sau mốc b chỉ prepare mới trong phạm vi đã duyệt nếu mọi điều kiện runtime và guard đạt. Dùng nguyên CLI, không vá config lịch sử hoặc bổ sung pin bằng tay. Thiếu bất kỳ phiên bản nào thì dừng trước network, không chạy riêng một phần. Theo runbook và monitoring. Không mở rộng 46 nhóm sau.

## Prompt AG · Bắt đầu kiểm Review ngay, độc lập với Retrieval

Giữ advisory OFF. Đầu tiên kiểm reference offsets theo đúng source hash, byte UTF-8 và trích đoạn được phép. Ghi riêng lỗi nguồn và lỗi diễn giải. Đánh giá mù 45 gợi ý candidate case theo need, ngữ cảnh đã thấy và nội dung bổ sung. Phân biệt hữu ích, dư và không đủ căn cứ. Không xem verdict, gold hoặc lý do do prototype tự chấm trước khi khóa nhãn. Nhãn do agent suy luận ghi riêng, không gọi là gold hoặc nhãn người chấm. Báo 61 đoạn từng được giao riêng với các đoạn thực sự còn hiển thị. Không tích hợp runtime hoặc tự loại request.

Dùng gói cm4_q313_ag_verification_20261220/ trong pipeline_v2/reviews/ và nguồn tương ứng đã khóa. Xuất sang thư mục mới, giữ nguyên checksum cũ. Tách bảng ánh xạ khỏi dữ liệu chấm mù, ghi từng ID gợi ý, kiểm offsets và lý do đánh giá. Khóa kết quả trước khi nối nhãn. Báo đủ 45 mục, kể cả mục thiếu bằng chứng. Không gọi provider cho audit hoặc phát triển thêm advisory.
