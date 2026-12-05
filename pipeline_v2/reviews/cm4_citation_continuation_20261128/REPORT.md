# P3 continuation và runtime raw capture — 28/11/2026

Theo lệnh “làm đi”, đã triển khai hai phần: lưu raw diagnostic trong P3 runtime và tiếp tục query065831 từ checkpoint đã nhận sang namespace mới. Codex không inference/deploy, không sửa án nguồn/model/P2 reasoning hoặc import action của probe. [AG_RUN.md](AG_RUN.md) là hướng dẫn chạy một job tiếp tục.

## Thay đổi thực tế

- `raw_capture.py` bọc frozen transport ở worker: attempt durable trước RPC, callID trước same-call poll, provider envelope/text/hash trước Base validation. Length vẫn bị từ chối, không parse/dispatch. Lỗi ghi diagnostic raise typed TransportError có knownusage, không làm mất cost trong live.run_loop. Fixed host wait bị chặn; partial/unsealed capture không được coi là hoàn chỉnh.
- `continuation.py` chỉ chấp nhận parent terminal failure vì confirmed knownlength receipt68, không pending/inflight/active/unknown. Pin434parentfiles, probe đã dùng1request và external inherited M3ledger. Copy completed manifests/helper artifacts, giữ source/hash/offsets; kiểm immutable inherited reranker reservation/result và logical embedding prefix để budget không reset khi mở lại.
- Worker tạo Engine bằng constructor thật với identity/config/budget mới, import parent events2..receipt68 trong một transaction. Child có run_created mới và không import terminal run_stopped; receipt68/error/rawnull/cost vẫn giữ. Parent không thay đổi. Sealed seed markers/prefix proof chống import hai lần, verify cả khi child đã có thêm events.
- Engine.prepare thêm opt-in authorization ở đúng guard sau priorerror, defaultNone giữ hành vi cũ. External callback chỉ cấp quyền ở seeded checkpoint đúng receipt68; request tiếp theo làm quyền hết hiệu lực. Không monkeypatch require, không sửa receipt thành success, không dùng batch/semantic repair flags. Đây là thay đổi hạ tầng duy nhất trong child frozen treatment engine.py; các file frozen khác và baseline giữ bytes cũ.
- Accounting trả `components/cost` phần mới, `cumulative_native_components/cost` và inherited riêng. Outer knowncostfloor/reservation chỉ tính phần mới. Lists providerattempts/ledgerlinks cũng tách prefix cũ/new suffix; unknown giữnull và knownfloor riêng. Seed chưa đủ thì failunknown với newknownfloor0, không tính helper cũ thành chi phí mới.

Chi tiết và giới hạn crash: [kế hoạch](../../docs/plan/CM4_CITATION_CONTINUATION_20261128.md). Missing completion marker sau full commit có thể xác nhận prefix rồi seal; marker body tồn tại nhưng thiếu/sai seal thì dừng an toàn, không tự sửa.

## Trạng thái đã giữ

Survey21.403/21.403bytes,29needs/mớisearch1,5accepted decisions/2unresolved,predictionpartial004268,1query9candidates. Activecandidate047054, payload đầu6.717token, tương ứng lượt trước bị cắt. Model sẽ nhận một request mới đã tính budget ở đây; không gọi lại callID cũ hoặc làm lại survey. Actioncites_other của probe không được nhập/commit.

## Budget

| Component | Mới được dùng | Nativeguard gồm phần import |
|---|---:|---:|
| Controller |63requests/63actions,535500input/64512output|131requests/127actions,893464input/971522total|
| Embedding |14requests/114688input|15requests/114785input|
| Reranker |7requests/19103744reservedinput|8requests/19660800reservedinput|

Giữ payload8500/output1024/retry0. Outer reserve một job84requests/19753932input/64512output. Actual history137controller+2embedding+1reranker/765994input/27585output cộng upperbound mới vẫn trong cap gốc224requests/21491872input/204800output. Không hứa complete cả án trong cap còn lại; hết cap báo partial.

## Kiểm đã thực thi

**83/83 tests PASS**,13,420s, [local_unit_tests.log](local_unit_tests.log). Reviewer độc lập chạy17scoped tests nằm trong suite này (4continuation/8raw/5path), đềuPASS; không cộng chúng thành số test mới khác.

Fresh TEMP integration cuối dùng **real frozen Engine constructor + native run_loop + RPC giả/socket bị chặn**: defaultNone vẫn bác priorerror; same-ID receipt bị đổi unknown không được authorize. Đúng1request/action mới → cumulative69/65, freshcost6717input/30output/125ms,1sealedruntimecapture65bytes. Giữ5decisions/fullsurvey/1query9candidates; reopen prepare ready, không thêm call hoặc ledger event. InheritedprefixSHA256 `8b26d3811e7e83ba3bf4c121055aa0da10119de9453b717c57b57e9b1b29297b`. Production binding trước/sau không đổi.

Reviewer còn kiểm SQLite transaction rollback khi insert lỗi và fullcommit/missingmarker recovery không đếm lặp. Một assertion integration ban đầu dùng detached StateView nên mutation giả không có hiệu lực; đã sửa fixture sang RunState thực, rồi chạy lại fresh stage và toàn integration cuối PASS. Đây là lỗi test fixture, không phải lỗi pipeline. Các test scripts nằm trong tests/ để không bị tính như production code binding.

Lệnh unit local, không provider:

```powershell
.venv/Scripts/python.exe -B -X utf8 -m unittest discover -s pipeline_v2/experiments/cm4_citation_p3/tests -v
```

Script integration chỉ dùng spec của **disposable TEMP stage**, không chạy script này trên namespace AG thật vì nó ghi model receipt/action giả:

```powershell
.venv/Scripts/python.exe -I -B -X utf8 pipeline_v2/experiments/cm4_citation_p3/tests/continuation_integration.py --spec <TEMP-child-spec.json>
```

## Namespace AG

`cache/c3c1` được prepare riêng sau khi production đã freeze. [validation.json](validation.json) lưu strictbinding, zero newadmission/cost, checkpoint/caps/frozen diff và historical hashes; validator chỉ dùng trước first run. Baseline145Python/treatment150Python giữ số file; treatment chỉ engine.py đổi guard hạ tầng. Pathguard bao gồm raw/seed artifacts, giữ SHA đầy đủ.

Chưa có provider execution của child, chưa kiểm generation mới hoặc semantic/gold/F1/fullcase completion. Host/evidence improvements trước vẫn được giữ, model vẫn quyết định viện dẫn. Nếu length tái diễn thì runtime có raw diagnostic và dừng, không tự retry/tăng cap/fork thêm.
