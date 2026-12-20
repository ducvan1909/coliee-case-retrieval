# R3.2b.3a · Kiểm tương thích ba runtime

**Gate: BLOCKED_MISSING_MANDATORY_GUARD trên cả ba phiên bản. Không triển khai R3.2b.3b.** Đây là kết quả của phép kiểm bắt buộc, không phải lỗi hash hoặc thiếu quyền đọc worktree. Công cụ audit và bằng chứng đã hoàn tất; pilot vẫn chưa đủ điều kiện vận hành.

Worktree có sẵn `codex/r32b-runtime-compat`, base `56235d5`; kế hoạch đọc từ main `e60e81a`. Đã đọc báo cáo R3.2b.2 tại `2e852b4` và ba báo cáo metadata AG yêu cầu. Không merge nhánh Retrieval thử nghiệm, không mang code runtime đã pin sang ghi đè. Chỉ thêm module `cm4_r32_runtime_compat`, tests, gói báo cáo này và cập nhật điểm vào tài liệu hiện hành.

| Runtime | Query case | Pin Git khớp | Filesystem trước/sau | Native post-fit probe |
|---|---|---|---|---|
| `638ebda3692a0a97057db63a38004526883d7a71` | 024310.txt, 053591.txt | 206/206 mỗi plan | 206/206, không đổi | FAIL |
| `a250c887cd636630c6b33bcf67c2e17d1c06d528` | 016438.txt | 209/209 | 209/209, không đổi | FAIL |
| `fcd2e0ffeab91742978bb5a20b3db72934b0a77c` | 038947.txt, 028250.txt | 213/213 mỗi plan | 213/213, không đổi | FAIL |

Tổng **1.047/1.047** đối chiếu theo plan, có lặp file giữa các plan. Dùng `git ls-tree -r` và `git cat-file --batch` đọc nguyên bytes, không normalize newline. Materialize snapshot source/config tạm đúng Git rồi kiểm filesystem; không tạo lại worktree hoặc checkout campaign. Mỗi phiên bản chạy trong process Python `-I` mới, import thật 126 source modules và kiểm hash theo snapshot, không đổi sys.path trong process đã import runtime. Các helper/tests ngoài manifest.code được liệt kê riêng, vẫn khớp commit nguồn; không gọi đó là pin lịch sử đã được mở rộng. Compile toàn bộ source không lỗi. Chữ ký API/Engine/Ledger/RunIdentity/transport/InputPolicy và inventory lazy tokenizer/recovery/profile nằm trong [MATRIX.json](MATRIX.json).

## Blocker có thể tái hiện

Probe dùng Engine và helper fixture nguyên bản của từng runtime. Chỉ thay tokenizer leaf bằng bộ đếm synthetic và inject final InputPolicy fitter loại `excerpts` khỏi wire; không vá compiler, Engine, Ledger, reply hoặc execute_pending, không chép hàm guard mới vào source cũ. Sau native admission → receipt hợp lệ (`success`, telemetry_error=null) → action commit:

- Canonical manifest có **4 excerpt**.
- Payload sau fit có **0 excerpt**.
- `state.delivered` tăng từ **1 lên 5**, tức thêm **4 ref chưa có trong wire**.

Cả ba runtime đều có cùng phản ví dụ. Guard bắt buộc của R3.2b.2 yêu cầu excerpt bị fit loại không thành evidence đã giao, nên không thể xác nhận ba runtime đạt điều kiện chỉ từ hash/API import. Đây là fault injection bằng dữ liệu tổng hợp; **không khẳng định bốn ref của run thật đã bị giao sai**, không dùng gold/verdict để suy chất lượng. Phép kiểm chứng minh guard không chặn tình huống final fitter làm mất evidence. Mã source cũ giữ nguyên hash trước/sau.

Source audit cũng xác nhận ba phiên bản thiếu `_fit_review_evidence_payload` và các hàm `visible_refs`/`visibility`/`validate_visibility` trong action_contract của nhánh `2e852b4`. Khác tên hàm tự nó không đủ kết luận; native behavioral probe ở trên mới là bằng chứng gate. [PATCH_GUARD_REVIEW.md](PATCH_GUARD_REVIEW.md) phân biệt các bản vá sau từng phiên bản và phần ngoài pilot.

## Kiểm thử và giới hạn

Tester độc lập chạy **5/5 PASS, 0 skip**, 16,828 giây; kiểm raw bytes, file thiếu, CRLF khác LF, path traversal và CLI ba phiên bản với assertion chính xác 4/0/4, receipt thành công, import hashes cùng filesystem trước/sau. Main chạy lại CLI chính thức: exit **2**, top-level BLOCKED, cả ba runtime BLOCKED_MISSING_MANDATORY_GUARD. Test PASS nghĩa công cụ phát hiện đúng blocker, không phải compatibility PASS. [VALIDATION.json](VALIDATION.json) giữ SHA source/input/log và môi trường local.

Các guard matched-receipt/no-resend-UNKNOWN/source-permit chưa được chứng nhận đầy đủ sau blocker quyết định; recovery/profile APIs được inventory nhưng không tuyên bố đầy đủ behavioral equivalence. Các runtime đời đầu không có response_schema_recovery; tính bắt buộc phải dựa history_source của đúng plan, không đánh đồng sự vắng mặt module với lỗi trên mọi query case. Metadata recovery theo từng plan được ghi riêng. Model/tokenizer thực và mọi dependency ngoài source chưa được attestation từ fixture. Commit khớp pin không chứng minh HEAD lịch sử lúc chạy.

Không triển khai controller/registry/ba worker của 3b, không import thêm toàn bộ module pilot/pool vì gate chưa đạt. Không bypass verify_runtime_code, không nâng runtime, sửa header/schema/pins hoặc tự thêm guard vào source đóng băng. Muốn tiếp tục cần quyết định kỹ thuật được duyệt cho guard compatibility hoặc migration/đối chứng mới; không tự chọn một phương án trong đợt này. Các 3b fault/isolation/accounting/5×2 tests chưa chạy và không được tính PASS.

Đã gọi **0 provider, 0 retrieval/rerank thật, 0 prepare/inference/deploy**; không đọc ledger/corpus/gold/score hoặc credential. Metadata đọc chỉ PLAN code/settings/options và báo cáo đã chỉ định. Bàn giao CLI tại [AG_HANDOFF.md](AG_HANDOFF.md); AG có thể kiểm lại offline nhưng không prepare pilot hoặc chạy riêng một phần khi còn thiếu bất kỳ runtime nào.
