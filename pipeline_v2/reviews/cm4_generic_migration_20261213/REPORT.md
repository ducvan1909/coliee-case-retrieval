# Generic continuation — nghiệm thu local ngày 13/12/2026

Triển khai theo [kế hoạch](../../docs/plan/CM4_CONTINUATION_SIMPLIFICATION.md). Codex chỉ sửa code, kiểm offline; không gọi inference/deploy, không thay pins hoặc fence của run vận hành.

## Đường chức năng

`python -m pipeline_v2.run migrate --run <name>` đọc tập query case đã seal, phân loại prefix terminal, query case đang xử lý và phần chưa bắt đầu. Checkpoint, số event, usage và target identity được suy từ dữ liệu. Policy trong `pipeline_v2/configs/runtime/continuation-compatibility.json` chỉ cho phép các cặp digest Python cụ thể; model, corpus, config, options và helper identity phải giữ nguyên. Checkpoint hash chỉ nằm trong descriptor giao dịch.

Run có pins khớp trả lệnh resume; run đã terminal trả kết quả hiện có. Unknown outcome, action/helper chưa settle, terminal failure, nhiều query case đang dở, provenance thiếu, hash sai và ledger có WAL/journal chưa settle đều bị chặn. Chi phí lịch sử unknown được giữ riêng, không diễn giải thành outcome unknown hoặc thành không tốn phí.

Giao dịch giữ writer locks, journal intent trước publish, import events sau header, prepare không admission rồi mở lại và prepare lần nữa. Fence/READY dùng descriptor identity. Retry sau crash phục hồi cùng target; target đã chạy thêm không bị replay journal cũ. Legacy descriptors và các bypass sự cố cũ giữ phạm vi cũ.

Journal copy mới lưu locator, size, digest thay BLOB payload. Payload tạo mới trong giao dịch vẫn được lưu bền. Tối ưu này áp dụng cho generic migrate; không viết lại journal hoặc snapshot lịch sử.

## Bằng chứng ban đầu

Fixture nguồn `selected10-contextfix-v3-20261212`, query case `016438.txt`: 27 events, 8 requests, 3 retries, 5 actions, 44.299 input / 1.897 output tokens. Observed transport 66.865,7615 ms; provider latency của cả 8 requests unknown. Hai query case trước COMPLETE, thứ tự toàn bộ 10 query case giữ nguyên.

Inventory nguồn của continuation cũ có 2.836 files / 1.323.259.283 bytes. Journal lịch sử trên đĩa có 1.322.409.984 bytes tại lần kiểm này; khác số dung lượng SQLite chính trong kế hoạch vì tính cả file phụ. Đây là baseline dung lượng, không phải phép đo thời gian copy cũ.

Review độc lập: 56 tests PASS, 1 skip, 149,396 giây; sau guard WAL/header cuối, 15 migration tests PASS, 96,103 giây. Main chạy lại 42 tests train/legacy boundary/journal ngoài sandbox: PASS, 19,707 giây. Lượt sandbox trước có 16 lỗi WinError 5 tại atomic replace của Windows temp; không tính là PASS. Một class legacy cache reopen bị skip vì không tìm thấy artifact có pins phù hợp, không dùng skip làm bằng chứng runtime reopen.

Kiểm riêng bằng engine thật, scripted tools local: reply thành công → action → prepare không admission → mở lại → cùng request ID/payload, usage và số event giữ nguyên: 1 test PASS. Main 3,085 giây, reviewer độc lập 2,722 giây. Không gọi model hoặc helpers.

## Fixture thật — bản copy trước tối ưu tham chiếu

[Số đo và source pins](BASELINE_COPY.json) ghi snapshot runtime của lần rehearsal đầu. Target là `cache/cm4-runs/migration-offline-event27-20261213/`; kết quả đầy đủ cùng sidecar nằm ở `OFFLINE_FIXTURE_REPORT.json` trong target. Không có `MIGRATION_READY.json`, không fence nguồn và không cho phép inference trên target này.

Actual preflight, import, hai lần mở `runner.runtime` thật và hai lần `prepare(admit=False)` PASS. Request 9 cả hai lần là `73d9cf4ccebf23e4dcb1989f1e092eef1e4d26fad905aa14d4939f268f268548`. Usage vẫn 8 requests / 3 retries / 5 actions, 44.299 input / 1.897 output tokens và 8 provider latencies unknown. Source fence bytes và seal không đổi, 0 admission/provider/helper mới.

Classify 52,181 giây; materialize và reopen 1.536,773 giây. Copy 2.826 files / 1.311.086.904 bytes; target tăng 1.324.654.582 bytes, journal 10.395.648 bytes. Payload sealed mới trong journal 8.230.503 bytes; file copy không nằm trong BLOB. Phép đo này chưa instrument I/O hoặc số lần hash, không dùng nó làm baseline byte đọc/ghi của bước tối ưu sau.

Khởi tạo runtime còn kiểm corpus độc lập: mỗi `SparseSession` mở lại full lexical seal khoảng 4 GB, raw sources 7.708 query/candidate case files và sparse indexes. Ba lần mở runtime trong rehearsal lặp chi phí đó. Tái sử dụng xác minh continuation không tự bỏ các gate corpus này.

## Runtime vận hành

Đọc raw STATUS ngày 13/12/2026: `selected10-evidencefix-20261213` đã đi qua ba query case COMPLETE và BLOCKED ở query case `038947.txt` do terminal incomplete / response_rejected. Đây không phải checkpoint event 27. Không dùng rehearsal để cho phép resume run đó, không sửa terminal outcome hoặc chạy lại các query case đã inference. Cần bàn giao điều tra riêng cho lỗi ấy.

## Giới hạn

Functional tests transaction dùng runtime giả để chặn mọi submission. Workflow/protocol PASS không chứng minh chất lượng viện dẫn hoặc COLIEE F1.

## Đợt tham chiếu và xác minh trong phiên khóa

Thêm `case_artifacts.py` để đọc query case terminal từ physical owner qua managed relative locator và inventory. PLAN, RESULT, ledger, usage và native terminal outcome phải khớp; missing/tampered source không được coi là query case chưa chạy. Các tham chiếu được làm phẳng về physical owner; reference target không tạo payload terminal mới. Active query case vẫn dùng copy cho work mutable và caller cần file vật lý. Các bản sao lịch sử đã seal giữ nguyên.

`verification.py` giữ phiên xác minh trong SQLite writer lease thật. Một lần full import validation được truyền từ named-run xuống runner/runtime; các lớp kiểm lại identity metadata, PLAN, pins, fence, READY và immutable event prefix. Hết khóa, khác process/thread/target/query case hoặc identity đổi đều bị chặn. Entry point độc lập vẫn xác minh đầy đủ. Không cache bền và không thay corpus validation của SparseSession.

Journal ghi locator cho copy và file `progress.json` atomic nhỏ, đọc tiến độ không quét BLOB. CLI xuất guard/caps và các đường evidence cùng dependency closure cần giữ; output chi phí bỏ mảng rows dài, giữ tổng request/token/cost/unknown và đường receipts. Baseline cost của mọi query case được đọc từ durable receipts, không mặc định summary RESULT là audit đầy đủ.

Main chạy bản tích hợp cuối: **81 tests PASS, 413,216 giây**, gồm 15 migration, 10 reader (có nested Windows path >260 và process độc lập), continuation generic lần hai, reference→reference/copy, 10 verification, scripted real-engine sequence và 42 tests legacy/train/journal/boundary. Thêm **2 audit negative tests PASS**: native failure không bị RESULT complete che và compact cost giữ unknown/reservation. AST 22 production/review modules PASS, diff whitespace kiểm với `cr-at-eol` PASS.

Reviewer độc lập đã kiểm reader 9 tests, verification 10 tests và real-engine sequence trước integration. Sau đó cả implementer và reviewer dừng vì provider usage limit; Main hoàn thiện/kiểm bản cuối, không thay model. Không tuyên bố review độc lập đầy đủ cho diff integration cuối.

## Đo paired copy/reference — snapshot `ce70b99`

Cả hai lần dùng cùng fixture event 27 và code snapshot `ce70b99`, không sửa source/fence, không tạo READY và không có inference. Chạy copy trước rồi reference, mỗi mode một mẫu, không flush OS cache; ở đầu lần copy còn có kiểm thử synthetic độc lập chạy đồng thời. Vì vậy thời gian là quan sát trên máy này, không phải speedup bảo đảm hoặc phép đo cold-cache có kiểm soát. Bản vá sau phép đo sửa bước khóa thư mục query case chưa bắt đầu và thêm nhãn phạm vi accounting; không thay materialize, reader hoặc verification đã đo.

| Đại lượng | Copy | Reference |
|---|---:|---:|
| Tổng wall time | 2.029,756 s | 753,760 s |
| Classify | 193,767 s | 50,412 s |
| Descriptor | 54,443 s | 81,262 s |
| Materialize + reopen | 1.771,271 s | 619,333 s |
| Payload copy | 2.826 files / 1.311.086.904 B | 28 files / 1.376.158 B |
| Target tăng | 1.323.412.375 B | 15.359.881 B |
| Journal tăng | 9.540.075 B | 8.577.520 B |
| Windows process logical read | 29.387.247.554 B | 31.113.837.100 B |
| Windows process logical write | 4.418.816.806 B | 3.023.325.102 B |
| Hash calls được instrument | 36.704 | 36.730 |
| Hash bytes được instrument | 8.664.779.504 B | 8.737.686.983 B |

Reference target giảm khoảng **98,84%**, payload copy giảm khoảng **99,90%**. Journal generic ở cả hai mode đã bỏ BLOB của file copy; journal historical khoảng 1,32 GB không được sửa/xóa. Reference không tạo bản payload terminal mới trong child; physical owner và các bản sao lịch sử giữ nguyên. Journal payload mới của reference vẫn 8.507.284 B vì descriptor, PLAN và các artifact tạo trong giao dịch phải bền.

Logical write giảm khoảng 31,58%; logical read và số hash calls **không giảm** trong phép so này. Reference cần seal inventory và kiểm terminal ledger; corpus validation vẫn lặp. Không tuyên bố tối ưu toàn bộ đọc I/O đã đạt. Windows counters bao gồm SQLite và I/O process, không phải traffic vật lý ổ đĩa. Hash instrumentation gồm `storage.digest`, `plan.digest` và source SHA-256 trong `copy_from`, không bao gồm mọi hàm hash của corpus hoặc SQLite.

Trong materialize, thời gian copy inclusive là 1.140,905 s so với 3,206 s; preflight 110,943 s so với 115,698 s; import validation wrapper 157,802 s so với 198,884 s. Wrapper được gọi 4 lần mỗi mode; code/session unit tests phân biệt một full validation với các guard dùng lại kết quả. Không có phép đo isolated trước/sau cho riêng verification token; hai mode paired đều đã bật token. Per-artifact hash counts/bytes, timings và OS counters đầy đủ nằm tại `OFFLINE_FIXTURE_REPORT.json` trong hai target `migration-paired-copy-20261213` và `migration-paired-reference-20261213`; dữ liệu lớn giữ ngoài Git.

Cả hai preview/reopen cho cùng request 9 `73d9cf4ccebf23e4dcb1989f1e092eef1e4d26fad905aa14d4939f268f268548`, 27 events và usage 8 requests/3 retries/5 actions, 44.299 input/1.897 output tokens. Provider latency của 8 requests vẫn unknown. Trạng thái này chỉ là rehearsal, không cấp quyền chạy target benchmark hoặc vượt terminal failure của run vận hành.

Phạm vi audit tự động là durable receipts của selected named run: **622 physical controller requests, known USD 0,20699788480**, một unknown cost request/reserved USD 0,0069021696. Không được gọi con số này là toàn bộ chi phí lịch sử. [Handoff nguồn](../../docs/CM4_AG_EVIDENCE_CONTINUATION.md) còn giữ baseline rộng 635 physical requests/known USD 0,21273831480, gồm 13 requests/known USD 0,005740430 của đợt cũ được giữ riêng, cùng bảy embedding calls lịch sử và Modal billing unknown. Các artifact/handoff ấy không bị xóa hoặc reset. Generic migrate không suy chi phí của campaign ngoài selected RUN từ văn bản; CLI nêu `accounting_scope=selected_named_run_durable_receipts`. So sánh before/after audit trong paired chỉ áp dụng cùng phạm vi này, không chứng minh đã tái dựng mọi chi phí bên ngoài lineage được seal.

## Kết quả chốt

[PAIRED_VALIDATION.json](PAIRED_VALIDATION.json) ghi **PASS_PAIRED_OFFLINE** từ tiến trình Python độc lập. Evaluation rows của copy và reference đều bằng source, gồm predictions, shortlist metrics và trạng thái của toàn bộ 10 query case; hai query case terminal được chấm gold, tám query case còn lại chưa terminal. PLAN/RESULT terminal khớp hash nguồn, reference child không có thư mục payload terminal. Usage/cost audits trước/sau cùng scope bằng nhau, request 9 và usage active bằng nhau; source fence giữ nguyên. Không suy diễn thành quality/F1 tốt hơn.

Main bổ sung regression phát hiện migrate tạo lock file trong thư mục query case chưa bắt đầu, làm prepare về sau từ chối thư mục không rỗng. Đã tái hiện FAIL trước sửa. Bản sửa bỏ tạo case lock khi chưa có PLAN, chặn work không có PLAN để đối soát, vẫn giữ root writer lock và locks của query case đã khởi tạo. **22 tests liên quan PASS, 218,990 giây**, gồm cả status/evaluate reference từ subprocess độc lập. Sau thêm nhãn scope: **6 targeted tests PASS, 20,418 giây**. Compatibility policy exact digest đã refresh và kiểm khớp code hiện tại; AST và diff check PASS.

Code đã commit/push `ce70b99`, bản vá boundary/accounting `e83af75` lên `origin/main`. Báo cáo/measurement summary được lưu ở đợt commit nghiệm thu tiếp theo. Không sửa các artifact đã seal để áp code mới; các target benchmark tiếp tục không được vận hành. Lỗi terminal của query case `038947.txt` nằm ngoài scope đợt này và vẫn cần điều tra riêng.
