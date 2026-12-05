# AG: đo tài nguyên reranker trên vanmmm400

## Bản sửa deserialize sau lượt 08:36 ngày 05/12/2026

Lượt `results-20261205-083623` dừng ở warmup đầu vì client thiếu `torch` để unpickle kiểu `TorchVersion`. Theo báo cáo AG, call `fc-01M91XQMKKMTYGN6E0261SCM34` đã SUCCESS ở worker; giữ nguyên toàn bộ receipt/summary lỗi cũ. Không gọi lại call cũ hoặc ghi đè thư mục đó.

`bench.py` nay ép phiên bản thư viện về string thuần, trả telemetry qua **JSON string** và client dùng `json.loads`; client không cần cài torch. Đã kiểm local 8 tests (gồm serialization boundary và nhận/lưu đủ 4 receipts qua client), CPU validation và Modal CLI help; chưa kiểm GPU sau sửa.

AG chạy **một lượt benchmark mới** bằng khối PowerShell bên dưới, output timestamp mới. Giới hạn vẫn tối đa 8 calls mới, không auto-retry; dừng khi lỗi. Báo riêng lượt lỗi cũ (1 warmup đã submit, chi phí còn chờ chốt theo AG) và lượt mới; không gọi lượt cũ là 0 inference. Kiểm tra app cũ đã stopped trước khi bắt đầu; sau lượt mới vẫn quay về `ducvan122006/main`. Không cần cài torch vào venv local.

Phạm vi: baseline `Qwen3-Reranker-0.6B`, BF16, L4, batch 8. Chỉ benchmark tài nguyên; chưa chạy 4B, retrieval, controller review hoặc thay deployment hiện hành. Script dùng ephemeral `modal run`, cache model cũ mount read-only, không tạo/commit volume, không download weights mới. Nếu revision không có trong cache thì dừng và báo; không tự chuyển model/revision.

## Chuẩn bị input từ lượt chạy cũ

Main đã chuẩn bị `input.json` từ prepared artifacts đã kiểm SHA của 21 request ở run `cpu-query-replay-cpfix-053591-20261204-01`. Hai request có 65 và 76 documents; 141 pairs mỗi pass, tối đa 564 pairs cho warmup + ba lần đo. SHA input: `7a68b7c4901d3aa303d2f184855ae0b1a97985e2afe02836880ce3c983899d3b`.

Lựa chọn một request giữa phân bố và một request dài nhất dùng **max rendered pair UTF-8 bytes làm proxy**, chưa phải xếp theo token chính xác. Không gọi đây là workload có số token dài nhất đã chứng nhận. Script đo lại toàn bộ pair tokens trên worker và ghi trong receipts. `prepare_input.py`/metadata input giữ nguồn và cách chọn. Không dựng văn bản án mới, không lấy preview thay passage gốc; giữ nguyên thứ tự candidate case passages. Schema:

```json
{"requests": [{"query": "exact saved search query", "documents": ["exact saved candidate case passage"]}]}
```

Các chuỗi trong ví dụ chỉ mô tả schema, không được dùng thay input đã chuẩn bị. Mỗi request có 1..200 documents; mỗi rendered pair phải không quá 8192 tokens. Script giữ SHA toàn input và SHA request. Không tự rerun pipeline để lấy input.

## Lệnh PowerShell

Trong lúc benchmark chỉ override biến môi trường phiên. Theo yêu cầu quay về tài khoản hiện tại, khối `finally` sẽ đặt cả active CLI profile và process override thành `ducvan122006/main` dù benchmark có lỗi. Đây là chủ ý quay về tài khoản hiện tại của repo, không khôi phục override cũ `vanmmm400`. Không sửa `.env` repo, không in token hoặc credential.

```powershell
Set-Location G:\Git\coliee-case-retrieval
try {
    if ($env:MODAL_TOKEN_ID -or $env:MODAL_TOKEN_SECRET) {
        throw 'Ambient token overrides detected; stop without printing credentials'
    }
    $env:MODAL_PROFILE = 'vanmmm400'
    $env:MODAL_ENVIRONMENT = 'main'
    .venv/Scripts/python.exe -m modal profile current
    if ($LASTEXITCODE -ne 0) { throw 'Cannot verify Modal profile' }
    $benchOutput = 'pipeline_v2/reviews/cm4_reranker_resources_20261205/results-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
    .venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_reranker_resources_20261205/bench.py --validate pipeline_v2/reviews/cm4_reranker_resources_20261205/input.json --output-dir $benchOutput --require-profile
    if ($LASTEXITCODE -ne 0) { throw 'Input validation failed' }
    .venv/Scripts/python.exe -m modal run pipeline_v2/reviews/cm4_reranker_resources_20261205/bench.py::main --input pipeline_v2/reviews/cm4_reranker_resources_20261205/input.json --output-dir $benchOutput
    if ($LASTEXITCODE -ne 0) { throw 'Benchmark stopped; inspect existing receipts, do not retry automatically' }
}
finally {
    Remove-Item Env:MODAL_PROFILE -ErrorAction SilentlyContinue
    .venv/Scripts/python.exe -m modal profile activate ducvan122006
    if ($LASTEXITCODE -ne 0) { Write-Error 'Could not return active CLI profile to ducvan122006' }
    .venv/Scripts/python.exe -m modal profile current
    $env:MODAL_PROFILE = 'ducvan122006'
    $env:MODAL_ENVIRONMENT = 'main'
    .venv/Scripts/python.exe -m modal profile current
}
```

Không chạy `modal deploy`. Sau khi xong báo active CLI profile `ducvan122006`, process override `ducvan122006/main`, và `.env` repo giữ nguyên. Nếu `activate` hoặc xác minh cuối lỗi thì báo rõ chưa xác nhận quay về tài khoản mới.

## Giới hạn và báo cáo

Tối đa 2 requests × (1 warmup + 3 đo) = 8 calls; không retry. Mọi call, kể cả warmup/lỗi, được ghi admission, submission/call ID nếu có, receipt trước khi tiếp tục. Output directory phải mới; script không overwrite. Lỗi/transport unknown dừng cả benchmark; dùng call ID đã ghi để điều tra, không chạy lại mù.

Một container được tái sử dụng trong cùng app khi còn nóng; đối chiếu `container_id` ở receipts để phát hiện cold load lại. Benchmark giữ idle window 60s như production cũ; billing bao gồm idle, không chỉ CUDA forward. Ghi nhận thời gian build image/queue/startup từ Modal log riêng: `client_elapsed_seconds` gồm transport/queue/startup/compute, không được gọi toàn bộ là inference. Warmup được tính phí và phải báo trong tổng requests/tokens/thời gian.

Từ receipt báo:

- VRAM sau load, trước/sau score, peak allocated/reserved và device free/total, tính bằng bytes rồi quy đổi GiB rõ ràng.
- NVML raw samples theo 100 ms: GPU utilization và memory-controller utilization (%), device memory used. Nếu thiếu samples hoặc có `nvml_errors`, báo thiếu telemetry; không suy utilization từ tỷ lệ thời gian container. NVML có cửa sổ lấy mẫu riêng và có thể bỏ lỡ kernel ngắn; không coi sample cực đại là peak mọi thời điểm.
- `score_seconds` gồm tokenize/padding/copy/forward/telemetry overhead; `forward_gpu_seconds` là CUDA-event time riêng forward, chưa gồm softmax/copy scores về host. CUDA synchronization phục vụ đo có thể tăng overhead so với production.
- Pairs/input/padded tokens, padding, CUDA forward và H2D theo microbatch; score giữ đúng thứ tự documents ban đầu. Không đổi batch/length sorting để làm baseline đẹp hơn.
- Median/range ba lượt đo cho mỗi request, tách warmup, lỗi và startup; lấy metered cost của app benchmark từ Modal billing, không tự suy ra cost bằng forward time hoặc gọi $0 do credits.

Đây là kiểm tài nguyên 0.6B với workload thực đã lưu, không chứng minh chất lượng shortlist hoặc 4B vừa VRAM. Chưa thử input sát cap 8192 nếu dữ liệu thực chỉ dài khoảng 622 tokens; báo rõ phạm vi đó.
