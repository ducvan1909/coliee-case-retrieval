# AG — chạy thật một query citation, 27/11/2026

> **Run này đã chạy13calls và lỗi runtime; không chạy/recover lại namespace bên dưới.** Dùng [bản sửa tokenizer/encoding và lệnh mới](../cm4_citation_p3_live_failurefix_20261127/AG_RUN.md). Giữ receipt cũ, cộng đủ chi phí13calls; newrun còn187controllerrequests trong cap cũ.

Người dùng đã chấp nhận giới hạn suy luận P2 và yêu cầu lệnh chạy. **Chạy đúng một job `065831.txt/citation_native_v2`**, không baseline, không20jobs, không thêm vòng local/P2 repair. Codex đã prepare, chưa gửi provider request.

Namespace: `cache/cm4-citation-p3-live-citation-065831-20261127`. `execution_ready=true`, một citation job, paired=false, firstinput4.289, 0admissions/provider. Model/reranker/corpus/phases giữ pins cũ. P2NOT_PASSED_CLOSED là kết quả lịch sử, knownlimit đã chấp nhận và không chặn lượt này.

## Cap đã khóa

| Thành phần | Cap |
|---|---|
| Controller | 200 requests,200 actions,1.700.000 input;8500payload/1024output mỗi call;1.904.800total;0retry |
| Embedding | 16 requests,131.072 input |
| Reranker | 8 batches,19.660.800 reserved input (=8×300×8192), reserve theo actual documents |
| Toàn run | 1job,224requests,21.491.872input,204.800output |

Đây là các trần công việc/token bảo thủ, không dự báo lượng dùng hay giá tiền. Rerank có thể nhiều pairs/case; không dùng giả định50pairs. Query có thể hết cap trước khi complete; báo partial và giữ cost, không tự nâng cap/retry/tạorunthaythế. Không hứa F1 hoặc đủ fullcase từ bounded run.

## Thực thi

Trong `G:\Git\coliee-case-retrieval`, AG kiểm profile `aitestvip1`, controller function `fu-sCh7xIUzGXV26SRHi0gRBi` và reranker `fu-iyM7JdEhLXeZ7H2d7LqDN9` còn đúng pins, local Qdrant/corpus sẵn sàng. Lookup/hydrate chỉ đọc, không deploy/đổi model nếu mismatch. Không cần hỏi lại semantic risk.

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli run --run-dir cache/cm4-citation-p3-live-citation-065831-20261127 --limit 1
```

Chạy nền và đợi cùng tiến trình/call nếu lâu; **không áp host deadline mới hoặc kill GPU call để retry**. Native worker logs/call IDs/admissions ở `jobs/<job_id>/native/`; stdout/stderr được lưu từ trước khi spawn. Unknown/in-flight/liveworker thì inspect cùng job, không gửi lại. Không sửa sealed spec/flags/caps.

Sau khi tiến trình kết thúc:

```powershell
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli inspect --run-dir cache/cm4-citation-p3-live-citation-065831-20261127
```

Báo status/native stop detail/prediction/unresolved coverage, controller+embedding+reranker usage, toàn bộ known/unknown tokens và latency, provider IDs/finish reasons/inputparity/schema/errors. Cộng cả failed/partial; outputscripted của tests không tính provider usage. Chưa mở gold/evaluate trong lượt chạy này. Nếu fail/unknown/partial thì dừng báo receipt, không tự mở modeljudge/promptrepair hoặc chạy thêm baseline.

## Nếu namespace chưa có trên máy AG

Prepare bằng code hiện hành với đúng draft mộtquery và [config đã khóa](runtime_config.json), namespace mới còn trống; đây là local không provider:

```powershell
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli prepare --root . --run-dir cache/cm4-citation-p3-live-citation-065831-20261127 --from-draft cache/cm4-citation-p3-budgetfix-draft-local-v2-20261127 --runtime-config pipeline_v2/reviews/cm4_citation_p3_live_single_20261127/runtime_config.json --arm citation_native_v2
```

Không chạy prepare lại nếu namespace đã có. Không dùng `--limit1` trên một namespace paired khác vì job đầu ở đó là baseline. Lệnhrun ở trên trỏ đúng manifest chỉcitation.
