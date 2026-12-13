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
