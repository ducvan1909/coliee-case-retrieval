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

Rehearsal runtime thật **PASS** (`cache/span_recovery_rehearsal_result.json`): plan/header mới, import exact source events sau header, mở lại runtime, `prepare(admit=False)` trả request ordinal **4**, **6087 input tokens**; usage vẫn 3 requests/3 actions, ledger vẫn 13 events, known raw cost **$0.001595278**, unknown 0. Source event prefix trước/sau cùng `772ffb1109458d6f80def403f2238e057164dadffcb628bfde36ec6e1c41b104`. Không admission/provider/helper call mới. Script tái kiểm local ở `cache/span_recovery_rehearsal.py`; temp rehearsal đã dọn sau kiểm.

Chỉ bàn giao execute sau campaign con READY và import proof PASS. Kết quả artifact cuối được ghi trong handoff và thư mục campaign con; xem [lệnh AG](CM4_AG_SPAN_RECOVERY.md). Các unit/probe phía trên không thay thế gate này. Code đã commit/push `e898683`; Codex chỉ chuẩn bị/kiểm offline, không inference/deploy; AG tiếp tục run và giám sát.

Chuẩn bị target thật đã hoàn tất **exit 0** (`cache/span-recovery-prepare-resume.log`): 10/10 PLAN/PREFLIGHT, READY và HISTORY_IMPORTED đã seal; status `CAMPAIGN_VALID` / `PREPARED`, 158 source pins khớp. Campaign fingerprint `e7b848662aad995456169232b8930a13d572b7d4828ade5a1373a927b9d39922`; descriptor `e91d2e31db2398a8d24653589939e620b4dd657114356d30dafed4fc64ed527b`; import marker `4644e8383362817268e452eaf73641edcec80c3955d389a90d64b88819af798f`. First prepare session bị ngắt exit 1 sau 4 preflight, không có traceback/cause xác định; lần sau tiếp tục cùng target, giữ các artifact hợp lệ, không lặp inference hoặc reset state. Mọi paid usage vẫn là baseline gốc; prepare mới 0 provider/Modal calls.

**Final target reopen PASS, exit 0:** `cache/cm4-spanfix-10cases-20261210/OFFLINE_REOPEN_VALIDATION.json` và `cache/span-recovery-reopen.log`. Runtime thật mở lại giữ nguyên context/usage/source prefix; preview ordinal4 request ID `9c823667a33c3a37efaedc03c693b7024086ce0976f56f3384a1265a2dd97861`, input **6087**. Ledger vẫn **13 events**, requests/actions **3/3**, raw attempts **3**, known cost **$0.001595278**, unknown 0; **0 new admission/provider/helper calls**. Source event fingerprint trước/sau nguyên vẹn. Review độc lập `inspect_campaign` + `validate_import` + `_ready` PASS, chín case chưa chạy 0 requests. Lỗi sys.path và đường field request ID trong script kiểm cache đã sửa trước lần final PASS; không thay production code/pins và không gửi inference. Campaign con sẵn sàng để AG `resume` theo runbook, chưa chạy inference continuation.
