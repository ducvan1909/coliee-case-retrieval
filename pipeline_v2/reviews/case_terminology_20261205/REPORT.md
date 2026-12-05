# Đổi thuật ngữ vai trò án — 05/12/2026

Theo yêu cầu người dùng, dùng **query case** cho án đầu vào và **candidate case** cho án ứng viên trong mọi trao đổi và cách diễn đạt của pipeline. Quy ước bắt buộc ở `AGENTS.md`; định nghĩa và bảng khóa tương thích ở [CASE_TERMINOLOGY](../../docs/CASE_TERMINOLOGY.md).

## Thay đổi

- Đổi prompt, mô tả/hướng dẫn tool, errors và comments ở harness, M4/M5/M6, context managers, citation probe, query regeneration và uncapped probe.
- Đổi cách diễn đạt ở 37 tài liệu thiết kế/hướng dẫn; cập nhật các điểm vào README, CM4_CURRENT, PROGRESS và CODEX_HANDOFF. Nhãn sơ đồ dùng tên mới; các heading đã đổi có anchor tương thích.
- Giữ schema/state keys và enum lịch sử cần replay/restore, gồm `a_refs`, `b_refs`, `cites_B` và side values. Không thực hiện migration schema hoặc thay sealed run pins. Các tên kỹ thuật này không phải cách gọi vai trò trong lời giải thích.
- Giữ nguyên corpus, source text/hash/offsets, receipts, artifacts đã seal và báo cáo kết quả lịch sử. Giữ đúng nhãn nhánh thí nghiệm, cấu hình, engine/trial và bước triển khai. Không deploy, gọi provider hay chạy inference.

## Kiểm tra local

Các nhóm sau chạy bằng `.venv/Scripts/python.exe`: **518 tests, 516 passed, 2 skipped**.

| Nhóm | Lệnh sau `-m unittest` | Kết quả |
| --- | --- | --- |
| CM4 | `discover -s pipeline_v2/experiments/context_manager_v2/tests -t . -q` | 435 tests, OK, 2 skips |
| Thuật ngữ và khóa tương thích | `pipeline_v2.tests.test_case_terminology -q` | 4 passed |
| Harness và M4/M5/M6 | `pipeline_v2.tests.test_m4_tools pipeline_v2.tests.test_m4_harness pipeline_v2.tests.test_m5_assessment pipeline_v2.tests.test_m6_live pipeline_v2.tests.test_m6_adaptive -q` | 51 passed |
| Citation probe và query generation | `pipeline_v2.experiments.cm4_citation_probe.tests.test_probe pipeline_v2.experiments.cm4_modal_runtime.tests.test_query_replay_generation pipeline_v2.experiments.cm4_modal_runtime.tests.test_query_attribution_compare -q` | 28 passed |

37 tài liệu đã kiểm giữ nguyên đích liên kết ngoài, đường dẫn/hash inline, nội dung số và số code fences; review độc lập kiểm lại các nhãn thí nghiệm/cấu hình/bước và Mermaid IDs. AST parse 115 file thuộc phạm vi implementer và 9 source files bổ sung đạt. Lần discovery đầu thiếu `-t .` có 3 lỗi relative import; lần chạy đúng package ở bảng trên đã đạt.

## Regression mở rộng còn lỗi

Không tính hai nhóm sau vào các nhóm đạt phía trên và chưa đối chiếu với baseline sạch:

- `pipeline_v2.tests.test_m6_v15_regression`: 5 tests, 6 errors; `_registry` tại `m6.py` truy cập `AdaptiveHarness.m3` không có trong harness của fixture.
- `pipeline_v2.experiments.uncapped_probe.tests.test_cm4_evaluator`: 6 tests, 6 errors; fixture `RunState` có action event thiếu `request_id`, bị ledger reducer từ chối. Test riêng của `test_survey_evaluator` đạt, không nằm trong tổng 518 phía trên.

Không sửa production logic hoặc nới validator để làm các fixture này qua trong đợt đổi thuật ngữ. Các lỗi được ghi là trạng thái checkout hiện tại, không khẳng định đã có từ trước khi chưa kiểm baseline.
