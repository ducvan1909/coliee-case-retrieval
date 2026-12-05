# T1 provider pin mismatch — 03/12/2026

AG đã chạy campaign `85841b920603b513edb7f58d`. T1 qua lỗi relocation nhưng call `fc-01M8XPND3K5H2JD9SQ20AKEK5B` dừng với `Embedding function pin mismatch`; T3 chưa chạy. Lỗi thuộc cấu hình provider của T1, chưa phải bằng chứng về chất lượng retrieval.

## Nguyên nhân và sửa

T1 lấy template `cache/gw3/plan.json` đã xác minh nhưng giữ ID embedding/reranker của tài khoản cũ. `matched_retrieval.py` nay lấy cả hai ID từ execution target hiện hành và lưu target trong plan; plan cũ bị từ chối khi reload. `ModalEmbedding`/`ModalRanking` nhận `environment_name='main'` rõ ràng. Cả hai handle phải hydrate và khớp pin trước journal admission mới.

ID hiện hành: embedding `fu-5YJMAIEtHPiXsplVULkwWM`, reranker `fu-BX3QmPnUofV0hu90kKKeNh`, workspace `vanmmm400` / environment `main`. Model, corpus, chunk, reranker, dual reason+source và top10 passages giữ nguyên.

## Checkpoint cũ và successor

Codex đã đọc remote chỉ để lấy bằng chứng, không deploy, submit provider hay sửa remote. Hai generation thực có SHA `e27715ae478c3e4d317d9f260c6134ff68e1b52ac9360b90674f700d9dba43a2` và `f55d3f4eaa6e02bc50fd493a507e81ae6c4fe8a1e61dccd09708441ae896e132`. Generation 2 giữ admission `3918b810a0c4ef92…`, chưa có submission. Provider source trong sealed overlay cũ có SHA `50caf77c0c58f0f2f03e2f6380b122e09993bd9262c79d6a815bbacd2a9f359b`: lỗi handle xảy ra trước `.spawn()`.

[Snapshot thực](predecessor-state.json), [proof đã kiểm](verified-predecessor-state.json). Không xóa hoặc sửa hai generations, admission, owner hay các grant cũ. Không suy ra CPU cost bằng 0 từ việc chưa gọi provider.

Successor cố định `cpu-matched-053591-pins-20261203-01`, stage `retrieval-compare-pin-retry`, once fence `matched-pin-pre-spawn-once:fc-01M8XPND3K5H2JD9SQ20AKEK5B`. Host và worker kiểm exact predecessor grants, original relocation failure, cả hai failed call/task chains terminal cùng app, exact hai generation và toàn bộ blob inventory, failure acknowledgement, source provider cũ và target mới chưa tồn tại. Kiểm lại trước/sau claim; thay đổi bằng chứng thì dừng, giữ fence.

Giữ reservation cũ **1 embedding request / 51 input tokens**. T1 mới còn **45 / 522.669**, reranker giữ **24 / 149.684.224 reserved tokens**, controller **0**. T3 giữ **46 / 522.720**, controller **1.109**, cap mỗi request **8.500 / 1.024**. Limits khi reload phải khớp grant ngoài plan: reseal tăng quota hoặc xóa prior reservation đều bị từ chối. Same-input restart cần authenticated takeover; terminal restart chỉ trả saved result và giữ owner của stage sau.

[Kiểm capacity trên plan thực](frozen-survey-capacity.json): 15 nhu cầu, 30 query riêng biệt, 2.246 embedding input tokens; prospective reranker reservation 55.296.000, nằm trong allowance. Đây là capacity estimate từ plan, chưa phải usage thực.

## Kiểm thử

- [Focused suite](focused-tests.json): **39/39 PASS**, 0 skip, 7,617 giây; allowance/retry/dual wave/host/profile. Một lệnh trước gọi nhầm tên module test không tồn tại; đã sửa lệnh và chạy suite sạch, không bỏ qua lỗi.
- [Matched engine regression](matched-engine-tests.json): **9/9 PASS**, 24,866 giây; shared rank, saved-call replay, checkpoint fault recovery, staged evaluation và quota preflight. Dùng transport local, không đo chất lượng truy hồi thật.
- [Review độc lập](independent-review.json): checkpoint target **1/1 PASS**; host/successor **7/7 PASS**; năm kiểu budget tamper và tám kiểu predecessor mutation bị chặn. Chưa thấy P1/P2 còn mở trong phạm vi đã review.
- Provider adapter tests dùng adapter thật với SDK handles local: đúng ID/main; sai một trong hai pin thì không admission/spawn. Checkpoint fixture dùng survey từ dữ liệu thật, không tạo quyết định pháp lý mới.

[Validation provenance](validation.json), [source freeze](frozen-code.json). Tất cả inference/deploy của lượt sửa do Codex thực hiện: **0**. Actual Linux/provider execution và chất lượng T1/T3 cần AG chạy gói cuối; không coi protocol PASS là semantic PASS.

## Gói và lệnh bàn giao

Campaign `cache/cm4-completion/f8882edef50de77ef682867e.json`, chung bundle `8379ee69a56742d336c30b26`. [Metadata](prepared-campaign.json), [dry-run đã kiểm](ag-dry-run.jsonl), [lệnh AG](AG_RUN.md).

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_modal_runtime.handoff completion run --plan cache/cm4-completion/f8882edef50de77ef682867e.json
```

Chạy tại root repo. Giữ nguyên failed owner/grants; lệnh tự kiểm proof và chỉ nhả đúng owner khi T1 hoàn tất, rồi mới T3. Gói final đã PASS offline đúng manifest; [READY](READY.json). Không chạy lại campaign `71f970…` hoặc `85841b…` để áp code mới.

## Gate cuối — READY_FOR_AG_PREFLIGHT

[Exact package proof](exact-package-proof.json): **8/8 PASS**, 89,675 giây, 0 skip; actual T1 checkpoint prepare và T3 worker prepare ở copied runtime root, real fresh bindings và real provider adapters với local SDK handles. **165 active code pins / 252 active+compatibility pins** khớp; **17 old execution receipts** giữ nguyên. Cả hai package cùng full manifest SHA `8379ee69a56742d336c30b26b891ba162ae365da26ed57010e3e952b70ed7de0`. Ba lượt kiểm cuối của Main: **39 + 9 + 8 = 56 PASS**, không inference/network trong tests.

Codex đọc remote checkpoint để làm proof nhưng không ghi remote, deploy hay submit mới. AG phải recheck live owners/call/task state tại preflight; local READY không thay thế cloud/semantic validation. Upload mỗi stage 5 files ~22,79 MB, base archive không upload lại.
