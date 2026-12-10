# Kiểm sửa survey span và continuation — 10/12/2026

Lỗi đã tái hiện từ ledger 13 events của `cache/cm4-fresh-10cases/cases/01-024310`: producer `live._intervals` trả `[case_id, source_hash, merged_spans]`, diagnostic cũ lại ép `merged_spans[0]` thành số. Hai spans gây `TypeError`; một hoặc ba spans bị bỏ sót. Bản sửa xử lý list-of-spans, union/subtract chính xác, từ chối offsets malformed và lọc đúng query case/source hash. Fetched coverage không trở thành assessed coverage.

## Kiểm local

- 7 tests span mới dùng producer thật: một/hai/ba spans, gaps/union, legacy tuple/pair, malformed và provenance isolation.
- 14 tests hardening, 8 tests merged local runtime, 5 tests unlimited: PASS.
- 3 tests campaign history: chỉ case đầu được inherited và bind descriptor; parent campaign/direct-case bị fence trước runtime; sai target bị chặn.
- 8 tests recovery: chỉ delta code/lineage đã duyệt được chấp nhận; đổi source/model/budget/policy/helper, code ngoài phạm vi, reset fresh, sửa raw files hoặc thêm helper effects đều bị từ chối; copy lặp không nhân đôi.
- 7 tests guard/resume chọn lọc: PASS. Tổng **52 tests chọn lọc PASS**; không phải full-repo regression.
- Review độc lập/probe: replay ledger thật qua diagnostic và `_prime_guard` không lỗi, stop=false/no_progress=0/cycles=1; import prefix temp giữ exact source events `[1:]` và usage, validate chấp nhận suffix mới nhưng chặn file/prefix/parent drift; parent ledger fingerprint và DB bytes không đổi.

Một lượt chạy rộng `test_live`/`test_progress_guard_performance` đã ngắt vì kéo dài, không tính PASS. Các kiểm guard/resume liên quan đã chạy riêng như trên. Lần test long-path đầu dùng sandbox Temp gặp WinError 5; các lượt nêu ở đây đặt TEMP/TMP trong repo cache và PASS.

## Bảo toàn continuation

Campaign cha, READY và event prefix được pin bằng SHA-256 gốc. Module kiểm 10 PLAN/PREFLIGHT/READY và input inventory, source ledger/state/physical attempts, không cho pending/unknown/helpers. Chuẩn bị giữ writer locks campaign cha và cả 10 case. Unique sealed target fence ngăn cấp hai child; child run bị chặn đến khi import proof hoàn tất.

Child header bind plan/code mới; initial observation/full query và config giữ nguyên ngoài run/profile binding, code đã duyệt và lineage. Source events sau header giữ nguyên record/sequence, manifests và ba raw attempts/responses được copy giữ accounting. Chỉ dependency closure mới `campaign.py` và `span_recovery.py` được thêm; code ngoài phạm vi bị chặn. Marker kiểm prefix bất biến nhưng cho phép các request/events mới sau import. Thay đổi production nằm trực tiếp trong core/local runtime; không có wrapper inference hay monkeypatch runtime.

Baseline giữ nguyên: 3 requests/3 actions, 16442 input/829 output/0 reasoning, $0.001595278 known controller cost, 0 retries/unknown/in-flight/helpers. Không cộng baseline hai lần khi tổng hợp parent+child. Thời gian/logs lỗi cha vẫn được giữ và báo riêng.

## Gate artifact thật

Chỉ bàn giao execute sau rehearsal/import/reopen/preview ordinal 4 PASS và campaign con READY. Kết quả artifact cuối được ghi trong handoff và thư mục campaign con; xem [lệnh AG](CM4_AG_SPAN_RECOVERY.md). Các unit/probe phía trên không thay thế gate này. Codex chỉ chuẩn bị/kiểm offline, không inference/deploy; AG tiếp tục run và giám sát.
