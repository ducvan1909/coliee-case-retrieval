# Attribution + retrieval_query — 04/12/2026

Code/local hoàn tất theo yêu cầu triển khai nốt kế hoạch, cùng compact input P9. **Chưa deploy/upload/inference/collect RPC bản mới.** Semantic/retrieval improvement chưa được xác nhận. [READY/seals và gói cụ thể](READY.json), [kiểm cuối](tests.log).

Campaign seal: `cache/cm4-completion/e89c4df3dba08b1c7b708194.json`; cùng bundle `15824948e9b5131f8615ff68` cho hai stages. Comparison package `9d02a5e0806030e3dd080dac-6b1163cbe793`, fresh package `cc9a4a0e6bde17a1712ee48d-4b08b845321e`. Không dùng campaign cũ.

Exact-package gate PASS:168 active code pins,255 code+compatibility pins;17 old receipts hash giữ,2 old sealed collect inspections PASS. Upload overlay/config khoảng22,9MB/gói, không upload lại base archive. [Gate log](package-gate.log), [dry-run entrypoint AG](run-ag-dry-run.log). Fresh source packets của4need có frozen input776/977/1018/779tokens (chưa generation);3source đổi,1control giữ text, rawspans trong READY.

## Code và contract

- `source_query_contract=cm4-source-bound-v3`; policy `retrieval_query_plus_attributed_source_v1`. Fresh runtime/spec/launch v4 dùng đúng policy và compact_catalog_v2. Legacy descriptor v2 giữ cho historical proofs, không đổi artifact cũ hoặc rename reason lịch sử thành query mới.
- Search-needed single/batch/revise/resolve/repair bắt buộc retrieval_query 1–240 ký tự, cấm reason trong cùng item; non-search, defer và final candidate/identity reasons giữ nguyên. Query sinh ngay trong action hiện có. Prompt yêu cầu rule cụ thể, điều kiện/ngoại lệ và authority clues có căn cứ; không đoán masked text. Host không thêm semantic classifier/judge hoặc query-generation call trong production.
- Canonical source composer thêm raw support attribution đã chọn/xác minh, giữ literal order/dedup hiện có. Producer, validator, native/cloud retrieval, embedding fit và reranker dùng cùng source text. Không tự kéo rộng đoạn hoặc thêm metadata label vào query.
- Group có query riêng trong action group hiện có; giữ supports của thành viên. Ungroup/revise khôi phục query gốc. V3 không tự repartition rồi reuse group query có thể sai target; query/source vượt cap giữ unresolved, không truncate.
- Durable provenance kiểm original successful actions, revision, raw supports, group composition. Need/cache/wave/publication pin purpose/version + exact query/source hashes; cache cũ không fallback. Query-only hits giữ qua publication. Ref ngắn khôi phục canonical trước host dispatch; free-text query không bị đổi thành ref.
- RRF, lexical/dense settings, pool50, top10 passages rồi gom án, source-only rerank và model/index/chunk giữ nguyên. Exact-equal texts một physical branch/một vote.

Core files nằm ở context_manager_v2/{source_gate,engine,prompt_profiles,catalog_descriptor,live,model_view,survey_policy,dual_search}.py và cm4_modal_runtime/{retrieval_policy,compute/*,cache_bridge,cloud_wave}.py. Fresh/spec/worker/native/runtime cùng deployment service và handoff/evaluation đã nối. Tests mới: test_retrieval_query_contract, test_retrieval_query_wave, test_query_attribution_compare, test_query_upgrade_campaign.

## Đối chứng và fresh run

Campaign mới có hai scopes độc lập, chạy tuần tự; chỉ deploy CPU một lần trong lần chạy campaign liên tục. Không redeploy Qwen/embedding/reranker. Không reset owner/grant cũ hoặc resend unknown.

| Scope | Nội dung | Giới hạn request |
|---|---|---|
| attribution-query-compare | 4 fixed source needs: A[18], A[21], A[25], một control support đã nằm trong proposition; bốn arm A/B/C/D | controller4, embedding16, reranker8 |
| fresh-case v4 | Survey mới → dual retrieval → review → final prediction | controller1109, embedding46, reranker24 |

Experiment controller cap mỗi request 8500 input/1024 output; query tối đa240 ký tự. Embedding experiment tối đa522720 input tokens; reranker149684224 reserved pair tokens. Fresh giữ token allowances đã chốt522720/149684224 và caps8500/1024. Đây là chi phí/scope mới của yêu cầu thử bản mới, không là reset allowance run cũ.

A/B dùng accepted reason lịch sử; C/D dùng cùng query mới sinh với raw receipt/call ID/prompt hash. B/D thêm attribution raw fixture ghi rõ `manual_experiment_fixture`; không gán chúng thành supports model cũ đã chọn. Ba needs có text khác và control không đổi text. Fixed experiment có 4 model calls riêng và được tính cost; không gọi query này là accepted production survey. Prompt experiment cố định proposition, không đo selection drift của survey mới; fresh v4 đo integrated behavior riêng.

Mọi arm dùng cùng production fusion/passages kernel; score chỉ dùng chung với exact source/query/document/model inputs giống nhau. C/D khác source rerank thì chấm riêng, không dùng score nguồn cũ. Fixed query packets và nguyên văn/spans ở READY; retrieval_query còn null trước AG generation.

Evaluator offline tải case-level gold sau provider output, đếm per channel/branch → union → pool → scored → shortlist, gold gained/lost và pool retention. Fresh evaluator báo final selected/TP/FP/FN/P/R/F1/unresolved/cost. Authority-specific gold chưa có: không coi case-level gold là đáp án đúng của từng need. Header-only/useful-body và semantic adequacy còn chờ review nguồn; không tự thêm judge hoặc sửa gold.

Mỗi generation có admission trước spawn, persisted call ID, raw result và receipt. Unknown admission không resend; invalid/truncated/empty query được tính usage và dừng, không tự thêm generation. Helpers giữ same-call journal. Plan/stage/result seals và exact source recomputation chặn edited/transplanted inputs. Failures/retries và unknown cost giữ trong snapshots; không quy về tiết kiệm hay0cost.

## Kiểm local và giới hạn

- **177 tests: 176 PASS / 1 skip**, 168,480 giây; 0 failure/error. Skip duy nhất: fixture symlink không khả dụng trên Windows volume. [Log](tests.log).
- Actual fresh worker với profile v4/InputPolicy v3 và pinned tokenizer, frozen token parity, copied-root relocation và delta restore đều kiểm; provider bị chặn. New max batch3 × query240 ×4typed supports/item fit input/output caps. Đây là fixture, không bảo đảm mọi model output hoặc xgrammar deployed đã được thử.
- Core independent review:15 new tests và actual Engine source-survey/group probes PASS; hai lỗi group supports và restore query đã sửa. Reviewer còn phát hiện cached result bỏ qua seal; Main đã sửa storage.read và regression PASS trong bộ cuối. Reviewer hết quota trước kiểm độc lập vòng cuối backend nên không ghi final whole-package independent sign-off.
- Four-arm tests dùng nguồn thật, fake provider để kiểm mechanics:4 generations, exact-equal1vote, source-rerank separation, shared physical usage, replay không thêm calls, unknown/invalid generation không resend, changed plan/result reject và offline evaluation.
- Bộ local ban đầu có lỗi tên module/fixture và test offsets; đã sửa và chạy lại. Không có failed/retry provider calls trong lượt Codex này. Không thay model hoặc tăng cutoffs để test đạt.
- READY xác minh package/code pins/current profile, old protected receipts và old sealed collect inspection. Base data hashes được kế thừa; cloud extraction phải kiểm toàn bộ trước provider. Remote owner/service availability chưa refresh local; AG preflight sẽ kiểm và dừng nếu khác, không clear state.

## Lệnh bàn giao cho AG

Tại `G:\Git\coliee-case-retrieval`, dùng module để giữ import path đúng:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_attribution_query_20261204.run_ag
```

Thêm `--dry-run` để chỉ in các bước, không child process/RPC. Lệnh thật kiểm code/seals → preflight → deploy CPU → upload overlay/config → submit một lần → collect → đánh giá comparison; sau đó chạy fresh/evaluate cùng bundle. Nếu đã có saved call thì chỉ collect. Admission chưa có call ID sẽ dừng để giữ unknown. Không dùng campaign f888… hoặc lệnh retry cũ cho code này.

Lệnh kiểm local lại (không provider):

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_attribution_query_20261204.verify_package
```

Không có semantic acceptance trước khi AG trả kết quả mới. Không tune holdout hoặc quy kết attribution/query đã cải thiện từ schema/token PASS.
