# Binding target và G1 smoke Qwen3.8 — 05/12/2026

**Deploy bootstrap đã hoàn tất theo AG; Codex đã kiểm chỉ đọc các IDs và chuẩn bị G1 hữu hạn. Chưa gọi GPU/load/model hoặc chạy E1/E2 trong lượt Codex này.**

Gói dùng profile/workspace `ducvan122006`, environment `main`, model `Qwen/Qwen3.8-27B-FP8` commit `c3a462cc3d38cf351f3b26cbd763469eeb74ef81`. Giữ image vLLM0.19.1 đã pin, L40S1GPU, input8500/output1024, non-thinking/temperature0. Không redeploy hoặc tự đổi model/runtime/caps nếu load lỗi.

## 1. Deployment và binding đã kiểm

| Role | App | Function ID |
|---|---|---|
| Controller | coliee-qwen38-27b-fp8-l40s | fu-VPDpsilRqZnkym54ljyOXH |
| Embedding có sẵn | coliee-pipeline-v2-embed-m3-opt-v2 | fu-dkUOzKaSt7R5DcfeEgV9Uz |
| Reranker | coliee-cm4-qwen3-reranker-l4 | fu-26OCERK87Az709kFkkOidW |
| CPU | coliee-cm4-configured-qwen38-v1 | fu-fBoOB5rhOR3GRzKdL0snxu |

Codex hydrate metadata của đủ4 targets và controller `inspect_runtime`, không gọi method. IDs khớp AG report; `Qwen.generate`/`inspect_runtime` cùng class function ID. `TARGET_OBSERVATIONS.json` giữ proof chỉ đọc; `TARGET_BINDING.json` là **snapshot mới**, không sửa frozen deployment snapshot hoặc current.json in-place; `allow_provider_execution=false` trong binding.

Phân biệt chứng cứ: function IDs đã quan sát trực tiếp. Source hashes trong binding hiện là **expected local frozen source pins + báo cáo/log deploy của AG**, chưa phải remote source attestation đủ4role. Riêng controller G1 sẽ kiểm `deployment_source_sha256` từ remote inspect trước generation; CPU/helper source readiness và data vẫn cần cho execution E1/E2 sau. Không gọi bản binding hiện tại là sealed inference execution ready.

`AG_DEPLOY_LOG_PROOF.json` lưu hash log AG đã cung cấp, không sửa log. Deploy times AG báo controller8,815s/reranker68,618s/CPU47,444s. Model requests0 ở bootstrap; không suy từ deploy pass rằng weights đã load hoặc model3.8 chạy được trên GPU.

## 2. Vì sao owners còn MISSING

SDK Modal1.5.3 `Dict.from_name(..., create_if_missing=True)` hydrate metadata theo kiểu lazy. CPU recipe khai báo handle nhưng việc deploy không bảo đảm Dict đã được tạo trước lần dùng. Kiểm chỉ đọc xác nhận owners còn missing; riêng điều này không chứng minh code deploy sai.

Không sửa CPU recipe hoặc tự tạo Dict trong lượt Codex. AG G1 runner sẽ explicitly hydrate/create configured owner store nếu thiếu, rồi atomic once grant `g1-controller-smoke:g1-qwen38-ducvan122006-20261205-01`. Không xóa grant cũ, không pop global-cpu-owner, không reset allowance. Nếu global CPU owner đang được giữ trước G1 mới, runner dừng.

## 3. Phạm vi G1 đã đóng

`G1_PLAN.json` chỉ cấp quyền cho đúng smoke plan, không cấp quyền cho case runtime/E1/E2. Run ID `g1-qwen38-ducvan122006-20261205-01`.

| Giới hạn | Giá trị |
|---|---:|
| inspect_runtime | Tối đa1 call, có thể loadGPU/weights |
| generate | Tối đa12 calls, mỗi probe một lần |
| Input generation | Tổng35.761 tokens đã đếm bằng tokenizer3.8 |
| Output generation | Tối đa12.264 tokens (12×1024) |
| Retry tự động | 0 |
| Embedding/reranker/case admissions | 0 |
| Fixed host deadline | Không; poll cùng call ID |
| E1/E2 hoặc legal decision commit | Không |

Các probe: actual current Engine survey-assessment; survey-closure branch; group-source branch fixture; multiword query generation; permit selection; candidate navigation; identity cites_B/cites_other/unresolved; direct candidate-review cites_other/unresolved và một format-only probe ép chuỗi Unicode/quotes/newline chính xác. Nội dung A/B lấy từ case gốc với refs/hash/offset hoặc actual historical payload; xem `INPUT_MANIFEST.json`.

Một số schema được **thu hẹp về action/nhãn cụ thể** để kiểm decoder branch; grouping là manual offered-ref fixture dùng source thật và schema constructor hiện tại. Không gọi chúng là model tự chọn group/identity đúng, không đưa output vào ledger, không dùng nhãn forced làm gold. G1 là protocol smoke, không phải E1 quality benchmark. Instructions được bổ sung nhãn protocol fixture; không gọi prompt đã đổi này là byte-exact original request.

`CURRENT_SURVEY_PACKET.json` lấy từ actual configured worker/Engine.prepare hiện tại (5442tokens,0provider/0admission). Quá trình capture đầu có lỗi script đọc sai key `schema` ở prepared object; đã sửa lấy `manifest.schema` rồi capture local lại, không có inference hoặc corpus/ledger mutation. 12 schema được compile bằng **CPU XGrammar0.1.33 thật**, không coi compile PASS là GPU model PASS.

## 4. Runner và cơ chế không gửi trùng

Production module mới `experiments/cm4_modal_runtime/controller_smoke.py` chạy riêng trên AG local; không cần redeploy GPU/CPU chỉ để thêm runner này. Wrapper auth trước SDK import, kiểm plan/source/artifact pins và model tokenizer trước call.

- Mỗi effect ghi admission trước spawn, lưu call ID trước collect, raw trước validate/receipt.
- Admission không có call ID: unknown, chặn resend. Có call ID: poll/collect đúng call đó, không tạo request thay thế.
- Returned raw hoặc receipt thành công được kiểm lại và reuse, không gửi lại; duplicate call ID giữa các effect bị chặn.
- Remote once fence và per-effect fence không xóa. Chỉ atomic claim per-effect trả True trong invocation hiện tại mới được spawn; cloned/stale local journal không được gửi lại call dù cùng admission/nonce.  Có grant nhưng mất local admission, hoặc remote grant bị mất sau khi effects đã chạy: dừng, không tạo lại quota.
- Runtime inspect xác minh model/revision/image/source/tokenizer/decoder/GPU/caps/sampling và VRAM trước generation. Sai pin/load/schema/length/usage: giữ evidence, dừng; không fallback3.6, đổiGPU hoặc sửa policy để tiếp tục.
- Báo mọi admitted/submitted/invalid/failed/unknown và known token/provider-time floor. Tiền/GPU billed seconds/allocated idle còn unknown cho đến khi AG có telemetry/billing. Không cộng `startup_seconds` lặp lại từ nhiều replies.

Sau generic protocol PASS, wrapper kiểm query sinh nhiều từ và host embedding budget448; nếu thất bại vẫn không gọi lại. `G1_ACCEPTED.json` chỉ xuất hiện sau toàn bộ checks; không suy từ một summary cũ rằng run đã được nghiệm thu khi hiện tại có exception/fence mismatch.

## 5. Nghiệm thu local và giới hạn

Xem `VALIDATION.json`, `DECODER_LOCAL.json`, `READY.json`. Test độc lập của tester dùng fake providers/owners kiểm finite caps, target/runtime/schema checks, invalid/length/duplicateJSON, unknown spawn, saved-call/raw resume và grant protection. Main đã chạy thêm hồi quy profile/tokenizer3.8 và exact plan CPU decoder compile. Không gọi tests giả là actual GPU smoke.

`READY` chỉ là `LOCAL_READY_FOR_AG_G1`; `GPU_READY=false`, `E1_E2_ready=false` trước khi AG chạy. Không đổi current config thành binding động hoặc sửa original deploy preparation/READY. Data/index/base archive của tài khoản mới vẫn chưa được upload/verified trong gói này.

## 6. Lệnh cho AG

Đọc [AG_RUN.md](AG_RUN.md). Gói chỉ chạy G1; không deploy lại, upload corpus, submit case, chạy E1/E2 hoặc sửa production. Trả full journal/summary/raw/runtime VRAM và `G1_ACCEPTED.json` nếu có; fail thì giữ call ID, grant và logs, không reset để chạy lại.

## Review trước bàn giao

Review độc lập phát hiện và tái hiện một P1 ở draft: chỉ once grant theo run chưa ngăn hai bản sao journal cùng spawn lại. Đã sửa fence atomic riêng cho mỗi effect; chỉ claim mới trả True trong invocation hiện tại được spawn. Review đã tái hiện lại và xác nhận caps giữ1/1 trong fixturehai bản sao. Draft11probes giữ riêng ở `draft-11-probes/`, chưa hề submitted; gói cuối12probes thêm format string output rõ ràng.

XGrammar CPU cho enum format probe chấp nhận literal UTF-8 với quotes/newline escape, nhưng từ chối serialization tương đương dùng ASCII `\u00e9`; không tuyên bố grammar chấp nhận mọi biểu diễn JSON hợp lệ. Postcheck GPU so parsed value, không ép model phải ra đúng encoding spelling. Diagnostic lỗi trước khi có run admission được ghi riêng ở `cache/cm4-g1-preflight-errors/<run_id>/`, tránh làm bẩn journal chưa bắt đầu; khi đã admission, mọi lỗi giữ trong journal đó.
