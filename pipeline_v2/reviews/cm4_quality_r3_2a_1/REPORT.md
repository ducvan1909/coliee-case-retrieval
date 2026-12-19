# R3.2a.1 · Nghiệm thu offline

Đã xử lý bốn blocker bằng adapter và state probe offline, giữ các guard nguồn và quyền đọc. Base `4420be20f681fe87cdf7155ce6acfb8d06c10cad`; kế hoạch main `787116c9e6d4be86664d82e573d384377c03c1cd`. Implementer sửa module; tester độc lập viết và chạy kiểm thử trên bản cuối; Main review diff, chạy regression và nghiệm thu.

| Blocker | Thay đổi | Bằng chứng local |
|---|---|---|
| Branch `action_id=null` | Hai provenance adapter versioned cho M6 journal và compute cache; kiểm producer pins, parent lifecycle, branch request/text/span, wave/cache/hybrid stage seal. Null được giữ trong observation; ID suy ra chỉ là metadata `DERIVED`. Missing field, sai ID khác null hoặc thiếu nguồn bị chặn. M6 journal vẫn phải có đúng ID khác null. | Hai đường fixture, ordered refs, nguyên observation BASELINE ngoài score cho phép; ca âm có reseal để kiểm liên kết thay vì chỉ lỗi checksum. |
| Campaign ID khác ledger run ID | Mapping tường minh kèm RUN/PLAN gốc, source hash, raw ledger hash và continuation lineage; tái dùng validator RUN–PLAN hiện hành. | Hai identity khác nhau vẫn đối soát được; sai mapping/source/lineage bị chặn. |
| Không deepcopy được hash trong RunState | Mỗi phía khởi tạo `RunState(deepcopy(events))`, giữ nguyên recovery validator và hash suffix; so binding trước khi thêm observation. | Hash suffix thật, digest/count bằng nhau, mutation không lan giữa BASELINE/CONTEXT hoặc nguồn. Hai regression recovery hiện hành kiểm authorization consumption và chống tamper/duplicate/reset. |
| Prefix sai ranh giới | Selector v2 tìm đúng request của first search qua event linkage, cắt nguyên bytes trước `request_admitted`, sau successful `complete_source_survey`; replay phải idle và gate approved. | Fixture CRLF giữ nguyên; prefix seq9 trước admission seq10 chỉ là giá trị fixture. Không dùng seq cố định trong selector, không xóa pending/in-flight. |

Không sửa Engine, DualSearch, worker, runtime production hoặc schema lịch sử. Không đổi candidate pool, passage/order, model, chunk, reranker, Top 10 hoặc pins. Không đọc SQLite/score/gold B2 thật; chỉ đọc hai báo cáo JSON AG được yêu cầu và code liên quan. [AG_SOURCE_CONTEXT.json](AG_SOURCE_CONTEXT.json) ghi rõ kết quả AG lịch sử, không phải kết quả chạy lại của Codex.

## Kiểm thử đã thực thi

- Tester độc lập: **28/28 PASS**, 10,647 giây, gồm 17 ca cũ và 11 ca provenance/state mới. Implementer kiểm lại riêng: **28/28 PASS**, 10,454 giây.
- Regression DualSearch, shortlist policy/evidence, merged evaluator và R3.1: **52/52 PASS**, 15,986 giây.
- Recovery transaction regression hiện hành: **2/2 PASS**, 9,190 giây.
- Rehearsal CLI độc lập: **PASS cả hai format**; mỗi format một scope synthetic, hai observations, bốn schema và hai subprocess CLI. Kiểm ordered refs bằng evaluator fixture, BASELINE raw diff rỗng, giữ null, mapping, boundary, recovery/isolation và source immutability. Không có quyền đọc hay receipt thật được tạo.

Lệnh local (PowerShell, từ worktree Retrieval):

```powershell
$python = "E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe"
& $python -X utf8 -B -m unittest discover -s pipeline_v2/experiments/cm4_r32_pool/tests -t . -v
& $python -X utf8 -B -m pipeline_v2.reviews.cm4_quality_r3_2a_1.rehearsal
```

Các module regression và SHA256 source/log cuối được ghi trong [VALIDATION.json](VALIDATION.json); log được lưu tại [validation_logs](validation_logs/), chỉ chuẩn hóa CRLF thành LF, giữ riêng hash log local gốc. Với regression recovery, lần đầu chạy tại worktree dài gặp giới hạn Windows `WinError 206` (trước đó có lỗi thiếu thư mục cache). Lần đạt dùng cwd E ngắn hơn, đưa đường source C lên đầu `sys.path`; log in module path để xác minh đúng code worktree. Không sửa runtime để vượt giới hạn này.

## Giới hạn và bàn giao

Nghiệm thu này chỉ chứng minh fixture/mock. Chưa chạy lại 51 nhóm thật, chưa xác nhận 510 ordered hit refs mỗi phía trên artifact AG hoặc năm prefix thật. Không tính chẩn đoán bỏ guard của đợt trước thành PASS. Hash inventory kiểm tính nhất quán; tính xác thực export vẫn thuộc ranh giới bàn giao nguồn của AG. Fixture mới bật native hash suffix; không tuyên bố fixture đó chứa đủ mọi loại recovery event.

CLI, schema và các nguồn cần export được bàn giao trong [AG_HANDOFF.md](AG_HANDOFF.md); audit producer tại [PRODUCER_AUDIT.md](PRODUCER_AUDIT.md). State v1 vẫn tương thích nhưng chỉ báo `OBSERVED_PREFIX_ONLY`; state v2 chứng minh boundary theo event. Cả hai vẫn `review_ready=false`, không cấp quyền đọc.

**Pilot R3.2b còn `BLOCKED_RUNTIME`.** Cần bridge từ locked B2 vào runtime, continuation/ledger bền vững cho từng nhánh, admission/fitting/visibility receipt thực, guard một search query đã duyệt mỗi query case trước network, accounting kế thừa prefix và crash/resume chống gửi trùng. Xem [RUNTIME_GAPS.md](RUNTIME_GAPS.md). AG có authorization pilot có điều kiện theo main; Codex không tự prepare hoặc inference. Không mở rộng sang 46 nhóm sau hay tích hợp advisory. Dừng sau R3.2a.1.
