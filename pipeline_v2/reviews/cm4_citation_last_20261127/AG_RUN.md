# AG — lần thử cuối, sáu cặp, fixed evidence packet

> **Đã hoàn tất và đóng vòng sửa P2:** AG18requests/6finalpairs. [Audit/stop disposition](../cm4_citation_last_results_20261127/REPORT.md). Lệnh dưới giữ làm lịch sử, không yêu cầu chạy lại hoặc tạo namespace retry. Không mở P3/full290 tự động.

[Report](REPORT.md), [preflight](preflight_validation.json), [criteria evaluation](evaluation_criteria.json). Namespace **`cache/cm4-citation-last-auto-20261127`**. Chỉ run này; không deploy/đổi model/caps/prompt/schema hoặc mở P3/full290. Không gửi criteria/expected labels vào controller.

## 1. Kiểm pin và namespace

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -c "from pipeline_v2.agent_harness.modal_qwen import _load_qwen, MODAL_FUNCTION_ID; _load_qwen(); print(MODAL_FUNCTION_ID)"
$lastRun = 'cache/cm4-citation-last-auto-20261127'
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_last.live inspect --run-dir $lastRun
```

Pin với plan: profile `aitestvip1`, app `coliee-qwen36-27b-fp8-l40s`, function `fu-sCh7xIUzGXV26SRHi0gRBi`, model `Qwen/Qwen3.6-27B-FP8`, revision `a56219b8202864dc6d3e565be5ff1eea01f54cb4`, vLLM `0.19.1`. Inspect đầu: 6 pairs, 0 requests, không in-flight/pending/active, no result, ngoài scope 284 pairs. Không dùng code mới resume old P2/P3 run để vượt binding.

## 2. Chạy một pass

```powershell
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_last.live run --run-dir $lastRun
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_last.live inspect --run-dir $lastRun
```

60totalcontrollerrequests là budget terminal đã pin, không pause cap; không tăng hoặc đổi namespace để semantic retry. Poll cùng Modal call khi pending, không fixed host deadline/resend unknown. Nếu ngắt ở safe nonterminal checkpoint, resume cùng namespace/binding; completed result trả cache, không gọi lại. STOP/budget terminal không xóa để tiếp tục. Giữ mọi receipt/usage/error/repair, không sửa seals.

## 3. Báo gì

- Actual calls/tokens/latency/finish_reason/parity/pins và toàn bộ error/repair/unknown, gồm cả calls lỗi; không gọi dừng sớm là tiết kiệm.
- Sáu pairs Q38/Q39/Q49/Q52/Q56/Q58, originalfull58closure; native_case_complete=false/native_final=null đúng phạm vi. Báo experiment_scope_complete và experiment_review_complete riêng; pending không fake negative.
- Fixed packet đã bỏ extra read tools trong review **theo thiết kế**;0reads không là lỗi. Các phase/citation5fields vẫn giữ. Local97PASS/tokenfit không thay model completion/semantic acceptance.
- Actual decision admissions phải có auto literal text cả ở review và frozen final. Kiểm Q49 attribution sau reporter, Q56B[17], Q39 source-end coverage, hashes/offsets/originalArefs/contextspans. Không gán target mới từ neighbor hoặc chọn/bác theo marker index đơn thuần.
- Giữ record/model reason nguyên văn. Host `reason` là canonical projection; `model_reason` và `canonical_summary` tách riêng, unresolved/pending/selected/counts phải khớp accepted records. Không nói model prose đã cải thiện chỉ vì host hiển thị đúng.
- Dùng [criteria](evaluation_criteria.json) ở phần evaluation ngoài model. Q38bridge/Q58control và các ca tranh luận được review theo nguyên văn; không ép binary labels, không gọi ít selects hơn là tốt hơn. So run cũ phải báo khác cả evidence và catalog.

**Dừng vòng sửa P2 nếu model vẫn lặp factual/source-attribution errors trên packet này.** Không tự prompt-v3/judge/context iteration hoặc promote P3/full290. Trả artifacts để review. Binding mismatch/unfit/unknown phải giữ evidence và báo, không tự reprepare đổi treatment.
