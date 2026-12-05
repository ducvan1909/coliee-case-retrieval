# Chuyển cấu hình Modal và controller — 04/12/2026

**Đã triển khai cấu hình/code và kiểm local cho `ducvan122006/main`, Qwen3.8-27B-FP8. Chưa deploy, GPU smoke, E1/E2 hoặc xác nhận chất lượng/adoption.**

Yêu cầu hiện hành cho phép sửa `.env` local và cấu hình model/account. Phân công vẫn giữ: Codex code/local/package; AG/user deploy/inference. Kế hoạch nguồn: [full-controller migration](../../docs/plan/CM4_QWEN38_IDENTITY_ROLE_MIGRATION_20261204.md). Không đổi prompt pháp lý, top-k, embedding/reranker semantics hoặc gold trong lần chuyển này.

## Những gì đã chuyển

| Phần | Kết quả |
|---|---|
| Local auth | `pipeline_v2/.env`: `COLIEE_AUTH_MODE=sdk_profile`, `MODAL_PROFILE=ducvan122006`, `MODAL_ENVIRONMENT=main`, `COLIEE_CONFIG=pipeline_v2/configs/runtime/current.json`; bỏ cặp token tường minh trong env để tránh ưu tiên nhầm tài khoản. Không in/lưu credential vào artifact |
| Runtime entry | `current.json` chọn workspace mới và controller profile3.8; app controller `coliee-qwen38-27b-fp8-l40s`, CPU `coliee-cm4-configured-qwen38-v1`, HF cache3.8 riêng |
| Function IDs | Tất cả default IDs để `null`; không copy IDs `vanmmm400`. Execution phải bind đủ4 deployment receipts theo workspace/environment/app/method/source pins |
| Model | `Qwen/Qwen3.8-27B-FP8`, exact commit `c3a462cc3d38cf351f3b26cbd763469eeb74ef81`; hai tokenizer/template hashes thật được pin, không dùng tokenizer3.6 cho3.8 |
| Whole-controller transport | Configured fresh worker dùng cùng profile trước fit/count/render/freeze/send/receipt cho survey,query,permits,candidates,review,identity và full/repair. Explicit profile thiếu trường hoặc thiếu target không fallback endpoint3.6 |
| Helper query generation | Replay generation và attribution comparison nhận optional frozen configuration riêng, target/profile/decoder-source pin phải khớp, raw3.6 bị reject trong path3.8; producer không kế thừa decoder-source policy3.6 để giả pin3.8 |
| Deployment | Dùng generic `configured_controller/app.py` với frozen snapshot thay vì nhân bản app hardcode cho3.8. Remote load kiểm tokenizer asset hash; thêm `inspect_runtime`/runtime evidence và VRAM allocated/reserved/free/peak để AG đo thật |
| Bundle | Overlayv2 gói đúng tokenizer.json/chat_template.jinja khai báo và đúng hash cho profile3.8. Không gói weights, credential hoặc tokenizer cache tùy ý; v1 không được mở rộng asset allowlist |
| Baseline/rollback | `controller-qwen36.json` và app3.6 lịch sử giữ nguyên; `runtime/qwen36-control.json` chuẩn bị run đối chứng3.6 riêng trên tài khoản mới. Không đổi model giữa run/pending call |

`BASELINE.json` giữ snapshot config/model/helper/policy trước khi chuyển; `HF_MODEL_PINS.json` giữ nguồn và hashes của tokenizer/config chính thức. `CONTROLLER_CALL_INVENTORY.json` phân configured path mới và các literal legacy có chủ đích. Không search/replace mọi chuỗi3.6 hoặc vanmmm400: làm vậy sẽ phá receipt/checkpoint đã seal.

## Kiểm tra hardcode còn lại

- Configured execution mới lấy account/apps/storage/function pins/model/caps từ snapshot, không từ factory `fresh_case.py` lịch sử.
- Import constants3.6 trong transport phục vụ **legacy absent-profile contract**; explicit new profile dùng toàn bộ pins của chính nó, không ghép fallback từng field. Nhánh configured không tự gửi tới `_load_qwen` legacy nếu caller quên target.
- Historical retry/collect/canary, migration receipts và standalone legacy CLI giữ exact historical binding. Không dùng các lệnh đó để kỳ vọng `.env` mới thay model/account của một run cũ.
- Deployment embedding M3 cũ giữ encoding/profile semantics của corpus; app/cache hiện hành trùng target đã chọn. Không re-embed/rebuild index. Embedding trên tài khoản mới phải có receipt/source tương thích trước khi reuse.

## Evidence local và account

- `ACCOUNT_PREFLIGHT.json`: profile/workspace thực `ducvan122006`, environment `main`; chỉ đọc,0RPC model/0remote writes. Embedding app/cache đã tồn tại (`fu-dkUOzKaSt7R5DcfeEgV9Uz` ở lúc kiểm), còn controller3.8/reranker/CPU/input/state/owner stores chưa có. ID quan sát này chưa tự biến thành execution receipt hoặc pin được tin cậy.
- Config/profile/model/tokenizer/receipt/lookup/deployment/bootstrap tests và actual-source helper tests: xem `VALIDATION.json`, `FINAL_TESTS.txt`. Test mới giữ exact8500 accepted/8501 rejected; length output bị reject; wrong model/revision/runtime/target/source-policy bị reject; old3.6 receipt validation vẫn đúng;21 configured synthetic generations dùng tokenizer3.8 và reload không resend.
- `actual-worker-128f41c03cde-results.json`: actual configured worker/Engine/tokenizer với corpus local thật, mọi Modal lookup bị chặn. Qwen3.8 baseline8500/1024/pool50/top10 prepare5442 tokens; alternative target6000/512/pool7/top3 prepare5440 tokens. Cả hai0provider. Lần probe trước bị source pin drift khi file helper đang sửa được giữ riêng, không dùng làm proof bản cuối.
- `SDK_RECIPE_CHECK.json`: import CPU/controller/reranker recipes bằng Modal SDK local thật, `_Client.from_env` bị chặn;0RPC/0deploy. Đây không phải build image/loadGPU.
- `PACKAGE_VALIDATION.json`: exact code/config source và117 overlay members đúng hash, có đúng hai assets3.8; không có `.env`. Manifest `fa41aab58f4331e305d7bfd8ada1b254fc2450b9dae2cdaf8172f2f5f44c0c27`, package `cache/cm4-qwen38-migration/0def8e20a8fceff3b66cb4d6`.

## Runtime và giới hạn cần giữ rõ

Pin runtime ban đầu giữ vLLM0.19.1/image digest cũ, L40S1GPU, context12288, input8500/output1024, temperature0, non-thinking, max_num_seqs1, scaledown60s. Config3.8 chính thức dùng architecture `Qwen3_5ForConditionalGeneration`; tài liệu vLLM có hỗ trợ kiến trúc này. Tuy nhiên processor/runtime compatibility, FP8 kernels, peak VRAM và schema decoder trên L40S **chưa được chạy thật**. Không gọi local PASS là GPU_READY; nếu smoke không tương thích thì chuẩn bị successor runtime có pin riêng, không tự đổi GPU/runtime/fallback3.6.

Nguồn đã kiểm: [model/pins chính thức](https://huggingface.co/Qwen/Qwen3.8-27B-FP8/tree/c3a462cc3d38cf351f3b26cbd763469eeb74ef81), [vLLM Qwen3.8 recipe](https://recipes.vllm.ai/Qwen/Qwen3.8-27B), [supported architectures v0.19.1](https://docs.vllm.ai/en/v0.19.1/models/supported_models/). Giữ sampling theo kế hoạch để không đổi nhiều biến; không lấy khuyến nghị sampling của model card làm lý do tự đổi temperature.

## Trạng thái kế hoạch và bước bàn giao

| Phần | Trạng thái |
|---|---|
| C0 inventory/baseline | Có baseline config và active/legacy call inventory; chưa có dataset/semantic labels cho matched experiment mới |
| C1–C2 account/profile/transport/assets/helpers | Đã triển khai local cho configured execution; legacy giữ pin |
| C3 local validation | Tests + actual worker/SDK recipes local; review độc lập ban đầu dừng vì usage limit agent, Main đã kiểm và hoàn tất phần còn lại, không tuyên bố có full independent review bản cuối |
| C4 preparation | Có immutable code/tokenizer overlay + deployment snapshots + lệnh bootstrap. **Chưa có sealed inference execution hoặc EXPERIMENT_READY** khi chưa có actual targets/GPU smoke/finite E1/E2 packet/case manifest |
| G0/G1 | Chỉ account read-only preflight đã kiểm; deploy/load/schema/VRAM pending AG |
| E1/E2/adoption | Chưa chạy; không tuyên bố3.8 tốt hơn/rẻ hơn3.6 |

Xem [AG_DEPLOY.md](AG_DEPLOY.md) cho lệnh bootstrap deploy có frozen snapshot. Đây là chuẩn bị tài khoản/model, không phải lệnh chạy lại replay cũ hoặc cho inference không giới hạn. Tài khoản mới chưa có input/state volumes; không reuse ID/archive reference/Qdrant snapshot của tài khoản cũ theo suy đoán. Full corpus/index upload/verified restore và binding receipts phải hoàn tất trước admission mới. Owner/grant/state lịch sử trên vanmmm400 giữ nguyên.
