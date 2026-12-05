# Sửa decoder query và triển khai P10 — 04/12/2026

Phạm vi: sửa schema sinh `retrieval_query` và đưa luồng mới về một chiều. Không sửa fusion, top-k hoặc quyết định identity trong đợt này. Codex chỉ kiểm local và chuẩn bị gói; không deploy/inference.

## Thay đổi

- Query dùng JSON string thông thường, không còn `pattern: \\S`, `minLength` hoặc `maxLength` trong decoder mới. Host vẫn kiểm query không rỗng và trần448 rendered embedding tokens; output controller1024 giữ nguyên. Không thêm lượt model.
- P10: survey → closure → retrieval/review → finish. Model hoàn thiện source/supports/query/group trước closure. Sau closure, catalog/prompt không gợi ý mở lại survey; dispatch chặn resume, assess/revise/group, chọn lại source và fork consumed source. Closure thứ hai bị chặn kể cả khi phase bị đặt lại.
- Các thao tác đọc evidence A/B, search/defer permits, giữ unresolved/partial và worker restart/same-call vẫn hoạt động. Recovery không mở lại quyền discovery.
- Chặn fresh spec v1–v5 ở native validator và ngay đầu worker, kể cả caller bỏ field nhận diện fresh. Lịch sử vẫn inspect/collect bằng gói seal và policy gốc; không gắn paid checkpoint v5 vào runtime mới.

| Thành phần | Phiên bản mới |
|---|---|
| Source contract | `cm4-source-bound-v5` |
| Retrieval policy/cache purpose | `retrieval_query_plus_attributed_source_v3` |
| Fresh runtime/spec/launch | v6 |
| Experiment | `one-way-survey-decoder-v1` |
| RUN | `cpu-fresh-053591-oneway-decoder-20261204-01` |

Model/corpus/chunk/reranker, pool50/top10 passages và ngân sách controller1109/8500/1024, embedding46/522720, reranker24/149684224 giữ nguyên. Đây là namespace fresh mới để AG chạy sau; không reset grant hoặc chạy tiếp terminal run cũ.

## Kiểm decoder thật

[Probe tái hiện](probe_decoder.py) dùng wheel Windows chính thức XGrammar0.1.33, đúng phiên bản trong raw receipt của run lỗi. Thư viện CPU nằm riêng trong `cache/cm4-decoder-cpu-0.1.33/site`; không thay `.venv`, không tải model weights. [Receipt](decoder-validation.json).

- Schema cũ nhận `R`, chặn query nhiều từ, ngoặc kép, Unicode và xuống dòng.
- Phương án trung gian chỉ bỏ pattern nhưng giữ minLength1 vẫn chặn JSON string chứa escaped quotes/newlines. Vì vậy bản cuối bỏ cả ràng buộc length của decoder; host kiểm nonblank/token budget.
- Schema cuối nhận query nhiều từ, dấu ngoặc kép, Unicode và xuống dòng. Đã compile cả schema action survey thực tế từ Engine với compact input, không chỉ một field rời.
- Decoder cho phép empty/whitespace về cấu trúc; `validate_query_budget` thực sự chặn cả hai trước retrieval. Không thêm giới hạn số ký tự hay heuristic đánh giá ngữ nghĩa.

Đây là kiểm grammar CPU; chưa phải kết quả sinh query bằng model hoặc chứng minh tăng recall/F1.

## Nghiệm thu local và bảo toàn lịch sử

Xem `validation.json`, `independent-review.json` và `READY.json` sau khi chốt. Các nhóm test có thể trùng nhau; không cộng chúng thành số test duy nhất.

- Bản cuối43/43PASS112,289s: P10/schema/provenance/group/token448boundary/waves/profile/actualfreshworker+delta.
- Operator/runtime37tests:35PASS,2skip12,367s; skip gồm symlinkWindows và fixture cache lịch sử đã archive. Không coi skip là kiểm cloud.
- Freshscope/oncefence/samecall/restart26/26PASS89,286s. Directworker từ chối oldfreshv1–v5 kể cả thiếufieldfresh_case, trước tạo thư mục hayeffect.
- [Actual Engine flow](flow-validation.json): tạo lại Engine từ cùng ledger giữ nguyên context/events/usage; search rồi đọc A citation context và B passage attribution không đổi lockedsources/closure/surveyrevision. Có đúng một closure, provider0.
- Reviewer độc lập kiểm compact/full payload, legacy29promptsha và phát hiện hai guard cần bổ sung (strippedoldfreshworker và sourcecontractmới thiếumodel-controlledsurvey). Đã sửa và Main chạy lại43+26tests cùng flow trên bản cuối. Reviewer hết quota trước whole-package signoff cuối; không báo đó là một signoff độc lập hoàn chỉnh.

Đã lưu hash79 file thuộc ba gói cũ và execution receipts tại [protected-old-files.json](protected-old-files.json). Ba gói đều inspect được ở chế độ collect, không yêu cầu current worktree và không cấp quyền execution mới. Independent reviewer đối chiếu prompt legacy với29 saved survey requests của paid run; giữ đúng hash.

Các lần kiểm trung gian có assertion cũ còn đòi tool resume và một lỗi code-pin khi schema đang được sửa. Chỉ bản code cuối cùng cùng các targeted rerun đạt mới là bằng chứng nghiệm thu; không che các lượt lỗi bằng tổng PASS. Không có provider call ở các lượt này.

Hai prepareattempts đang quét lúc guard được bổ sung bị chặn vì source thay đổi; partialpackages được giữ tại [prepare-attempts.json](prepare-attempts.json). Gói cuối `cache/cm4-prepared/8132eb4fb155a43119fbffc7-bc93bb3741a6`, bundle `493e1f7ed64da35b4dcaed37`; upload22.956.299bytes/5files, archiveupload0. [14 active source changes](production-changes.json) có hash trước/sau so với gói recovery.

**PASS_LOCAL_READY_FOR_AG:** [READY](READY.json) kiểm188active source/configpins và79oldprotectedfiles; exact-manifest actualworker preflight [PASS](package-preflight.json),5442/8500inputtokens,0controller/cacheimport/provider. Không có remote preflight/deploy/submit trong lượt Codex này; actual Linux/Modal và chất lượng model là gate AG tiếp theo.

Entrypoint `--dry-run` PASS,6steps inspect/preflight/deploy_cpu/upload/submit/collect; [log](ag-dry-run.log). Chỉ in argv,0remote/childprovider.

## Bàn giao

Chỉ dùng khi `READY.json` có `PASS_LOCAL_READY_FOR_AG`. Tại root repo:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_decoder_p10_20261204.run_ag
```

`--dry-run` chỉ in argv. Lệnh thật kiểm seals → preflight → deploy CPU → upload → submit một fresh run → collect → terminal review/offline evaluation. Không lặp diagnostic bốn arm; query được sinh trong chính action survey mới. Không redeploy model servers. Saved call chỉ collect; admission thiếu call ID chặn gửi lại.

Nếu kết quả partial, script vẫn báo chưa hoàn tất và giữ artifacts. Đợt sửa này không đổi partial thành complete, không tự sửa gold hoặc đánh giá lại nhãn pháp lý bằng heuristic.
