# Sửa scaler gọi sai đối tượng — 29/11/2026

**Benchmark gw2 chưa chạy inference: lỗi ở setup autoscaler trước admission đầu tiên.** Đây là lỗi Codex viết ở `exclusive_phase_update`: gọi `update_autoscaler` trên method thay vì instance. Không có số đo tốc độ hoặc thêm chi phí inference từ lần này. AG đã dừng đúng, không bỏ flag/retry/sửa sealed plan.

## Evidence và sửa code

SDK local `modal==1.5.3`: `_functions.py` chặn `Function.update_autoscaler` khi `_is_method`; `cls.py::_Obj.update_autoscaler` là API cho class instance. Signature tồn tại trên Function không đủ chứng minh có thể gọi cho bound method; kiểm trước đây đã thiếu trường hợp này.

Đã sửa **`cm4_gpu_schedule/providers.py`**:

- Giữ chính class instance khi hydrate `encode`/`score`; chỉ lưu instance và method sau khi functionID đúng pin.
- `submit` tiếp tục gọi method.spawn; `update_autoscaler` gọi instance.update_autoscaler. Không dựng instance khác để đổi pool.
- Bác tên phase lạ, pin mismatch dừng trước scaler/RPC. Giữ min0/max1/window2, không đổi model/prompt/retrieval/index/budget hoặc bỏ `--exclusive-services`.

**17scheduler tests PASS +35regression PASS**, [local_tests.log](local_tests.log),[regression_tests.log](regression_tests.log). Ba test mới kiểm instance-vs-method cho cả hai adapters, đúng same-instance/cachedlookup và pinmismatch không update/admit; có test dùng object của SDK thật với hydrate/scaler sideeffect bị chặn local, không gọi remote. Mock method cố ý ném InvalidError nếu code cũ gọi sai nên bắt đúng regression. Kiểm SDK source trực tiếp, không deploy/inference/scalerupdate. Main xử lý patch nhỏ và chạy tests, không claim độc lập finalreview.

## Artifact và namespace

[failure_audit.json](failure_audit.json) và [failed_run_hashes.json](failed_run_hashes.json): gw2 có plan,execution partition,ownerlock; **0RPCadmission,0rawreceipt,0materialized,khôngruns/0001.json**. Parent pins khớp; campaignknownfloor vẫn1.551.092input/41.336output/11.060.740,613223ms,291ctrl/10embed/8rankcharged,2unknown cũ giữ. Không gọi thêm provider để đối soát.

Do providers.py hash đổi, đã prepare namespace mới **`cache/gw3`**, chuyển đúng grant chưasubmit từgw2. Plan/partition/artifact lỗi cũ giữ nguyên bytes; chỉ append retirement và grantlineage sau kiểm0admission/khôngworkerowner. Không biến failed setup thành thành công hoặc reseal plan cũ. Gw1/gw2 đều không dùng lại.

Sample vẫn bốn query58/59/65/229tokens=411input và cùng queryhash; tối đa4embedding+4rerank/0controller,rerankreserved9.830.400,không tăngcap. [preparation.json](preparation.json),[validation.json](validation.json),[preflight_inspect.json](preflight_inspect.json). Local realindex/source/CPUlexical preflight giữ guard/compatibility, không GPU. [AG_RUN hiện hành](AG_RUN.md).

Chưa actual autoscaler call đúng instance hoặc GPUbenchmark; localAPI tests không thay thế phép chạy thật. Gw3 được chuẩn bị để AG chạy lại đúng benchmark ban đầu, không nativefullcase/c3fullresume. Embedding unknown của c3full và cjson1controller vẫn chưa được giải quyết hoặc gửi lại; không mởgold.
