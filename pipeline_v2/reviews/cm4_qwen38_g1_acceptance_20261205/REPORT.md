# Nghiệm thu G1 Qwen3.8 — 05/12/2026

**G1 đã hoàn thành phần GPU/runtime/decoder/protocol** trên deployment và profile đã pin. Successor `g1-qwen38-ducvan122006-20261205-02` có `G1_ACCEPTED.json` với status `PASS_G1_PROTOCOL_WITH_PRESERVED_PREFIX`. Không đổi kết quả FAILED của original run; không suy protocol PASS thành chất lượng pháp lý hoặc migration accepted.

## Kiểm trực tiếp từ artifact

Codex kiểm local, không gọi Modal/GPU/model:

- Cả40 artifact pins trong READY successor khớp source/file hiện tại; plan/tokenizer/input-token counts khớp.
- Hàm verify_predecessor kiểm lại toàn bộ prefix: hash/tập file journal, raw/receipt/request/call binding, runtime/schema và hai host postchecks. Invalid cũ vẫn tái hiện; không sửa lịch sử.
- Sáu effect mới (1inspect+5generate) có admission đúng plan/request/function, receipt success, raw hash đúng; output được validate lại bằng schema và runtime contract.
-16 call IDs khác nhau qua hai run, gồm2inspect+14generate; không tái sử dụng call ID giữa các effect/run.
- Summary tính lại bằng controller_smoke.summarize khớp hoàn toàn successor summary trong acceptance; tổng chi phí và coverage khớp.

| Probe mới | Kết quả | Input | Output | Provider giây |
|---|---|---:|---:|---:|
| identity-cites-B | cites_B, valid |2159|111|20.7623|
| identity-cites-other | cites_other, valid |2159|129|14.7686|
| identity-unresolved | unresolved, valid |2159|109|12.3993|
| direct-cites-other | cites_other, valid |5821|141|17.5296|
| direct-unresolved | unresolved, valid |5821|144|17.6146|

Successor5/5success,0invalid/failed/unknown. Coverage7probe đầu cũ +5probe mới =12protocol probes. Các nhãn trong5probe quan hệ đã được schema ép để kiểm decoder; không coi là model tự nhận diện đúng các nguồn pháp lý.

## Runtime và chi phí

GPU actual evidence khớp Qwen/Qwen3.8-27B-FP8, revision c3a462cc3d38cf351f3b26cbd763469eeb74ef81, L40S, vLLM0.19.1, XGrammar0.1.33, image/tokenizer/source/caps/sampling đã seal. Context12288/output1024, thinkingfalse, temperature0, max_num_seqs1.

Startup mới158.5370giây; client inspect161.6847giây. Peak reserved41,540,386,816bytes (~38.69GiB), free5,606,080,512bytes (~5.22GiB), total47,719,186,432bytes (~44.44GiB). Đây là đo trên cấu hình smoke này, chưa chứng minh dư VRAM cho concurrency/context lớn hơn.

| Phần | Generate | Input | Output | Provider generation giây |
|---|---:|---:|---:|---:|
| Original run, gồm1invalid |9|21960|647|79.6394|
| Successor |5|18119|634|83.0745|
| Tổng |14|40079|1281|162.7139|

Hai inspect báo riêng; không cộng startup lặp từ replies. Cả1historical invalid và lần kiểm lại identity-cites-B đều được tính. GPU billed seconds/allocated idle/money vẫn unknown.

AG báo call graphs SUCCESS, task_id trống và toàn bộ apps đã scale về0tasks; owners có18keys gồm hai grants và16effect fences, không global-cpu-owner. Codex lượt này không đọc lại live Modal state; không biến báo cáo scale-down của AG thành trạng thái live được Codex kiểm độc lập. Nguồn AG: attachment `7f22d05c-070e-416d-a977-a6e299349464/Pasted text.txt`.

## Trạng thái và bước tiếp theo

Gate GPU_READY cho **đúng deployment/pins và phạm vi G1 này** đã có evidence thực. E1/E2 và MIGRATION_ACCEPTED chưa đạt. Không thay READY local/historical để ghi đè lịch sử; kết quả nghiệm thu nằm trong namespace mới này.

Bước tiếp theo theo kế hoạch là **E1 matched packets cho mọi nhiệm vụ**: survey/source+query/grouping, permit/candidate, candidate_review và identity_only, đối chiếu3.6/3.8 trên cùng evidence/instructions/schema/caps. Cần freeze paired inputs/provenance/rubric, actual target bindings, tổng allowance và cost budget trước lệnh AG. G1 forced-label fixtures không thay thế E1. Chưa phát hành lệnh E1 hoặc tự mở E2 trong lượt nghiệm thu này; E2 sau đó phải bắt đầu trước survey.

Không cần sửa code hay deploy lại để nghiệm thu G1. Các gói G1 đã hoàn thành không cần chạy lại.
