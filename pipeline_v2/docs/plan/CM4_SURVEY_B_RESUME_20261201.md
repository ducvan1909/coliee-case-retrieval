# Plan cho AG khôi phục Arm B từ reply Request 13

Ngày 01/12/2026. Người dùng yêu cầu **“ktra lại và tạo plan cho ag làm”**. Đây là kế hoạch giao AG triển khai đường continuation, kiểm và chạy đúng phần B còn lại; không phải một bundle hoặc lệnh resume đã tồn tại.

**Checkpoint triển khai tiếp theo:** người dùng giao **“triển khai đi rồi cho ag chạy”**. Codex đã triển khai adapter/worker/service/operator, kiểm177tests và actualBprefix/realEngine/delta restore0provider. Đã prepare bundle `982e108606aa4f65c34ffdb7`, plan `cache/sbr2/plan.json`. Dùng **[AG_RUN đã triển khai](../../reviews/cm4_survey_b_resume_20261201/AG_RUN.md)**, không dùng hướng dẫn còn ở mứcplan bên dưới để tự tạo lại runtime. [REPORT](../../reviews/cm4_survey_b_resume_20261201/REPORT.md) ghi contractv2 portableSQLite, sourceexport và giới hạn kiểm. Chưadeploy/upload/submit/inference; AG thực hiện phần cloud theo lệnh đã chuẩn bị.

## 1. Quyết định và phạm vi

Khôi phục bằng **child riêng có lineage từ B**, không chạy lại B từ đầu. Giữ nguyên source B failed, receipt/model reply 13, events/manifests, grants, chi phí đã tiêu và kết quả A. Chỉ sửa trạng thái navigation thiếu `survey_packet_pending=[]`, thực thi action 13 từ reply đã nhận, rồi mới gọi model cho công việc tiếp theo.

Giữ **global owner của campaign B** suốt child, thêm một successor grant đóng theo source, không xả owner rồi giành lại. Owner trong Dict vẫn mang run ID B cũ; thông tin child đang chạy phải được ghi rõ trong successor grant/result để không hiểu nhầm B cũ đang chạy. Chỉ release global owner sau terminal sạch của child và kiểm đúng owner/grant. Grant lịch sử không bị xóa.

Không thay model, GPU deployment, semantic instructions/labels, source hash/offsets, corpus/snapshot, reranker, chunk, caps, survey options B, policy source survey → retrieval. Không chạy lại A, arm C, fresh allowance khác, model judge, semantic dedup hoặc đổi splitter trong lần này. Không force complete phần chưa assessed.

AG được giao thực hiện các bước trong plan và chạy một successor sau khi gates đạt. Những lệnh/CLI mới ở mục 7 là **giao diện phải triển khai**, chưa được Main tạo hoặc kiểm như lệnh đang sẵn chạy. Không dùng một CLI chưa được triển khai để tự suy ra quyền bỏ gate.

## 2. Đầu vào đã kiểm local

| Mục | Giá trị |
| --- | --- |
| Source run B | `cpu-survey-053591-B-20261201-01` |
| Source CPU call | `fc-01M8RGJBZ7Q3Y9VA8BMD2VTJYP` |
| Source bundle | `adb4c2465cf4a340f922b0b2` |
| Manifest SHA | `adb4c2465cf4a340f922b0b21af3ecdd6e065617b90700c1cd5b3563fa0431b3` |
| Saved B result SHA | `2ab79514634987ba402ccaf6fd592d7bccb6fab13878f65d5effe89e97d69fb9` |
| Terminal review SHA | `95fc35f61e197417da7b23a8c2e6df643ff2ada92cc811fa5fb33cd9a4174387` (83.311 byte) |
| Query | `053591.txt`, raw 13.312 byte, SHA `3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989` |
| Request 13 ID | `91eb9324d81cdc8f9940ac9e4a0f578181746736b290dcae58da56fe8cc67bef` — phải xác nhận lại từ checkpoint |
| Expected source counters | 13 requests, 12 actions, 0 retries, 0 unknown receipts |
| Cost prefix | 79.473 input / 2.222 output; helper calls/reservations/unknown kỳ vọng 0 |
| Expected stage | survey, pending action `assess_source_needs` của request 13; không in-flight/active action/final |
| B options | `mechanical_need_observe_v1`, `multi_span_v1`, `sentence_v1`, group 3, max primary windows 2, assessment cap 3 |
| Child cố định đề xuất | `cpu-survey-053591-B-resume-20261201-01` |

Result/provenance/terminal review và các anchors nguyên văn đã được Main kiểm. Đã tái hiện lỗi chỉ lệch `survey_packet_pending` bằng engine có hash bằng sealed bundle. Bản sửa cộng dồn navigation deltas, giữ context equality guard. Recheck tập trung: **38 tests PASS**; hashes còn khớp bản **158 tests/0 failure-error/2 skip** trước đó. Reviewer `tester_advanced` đã review read-only, chưa thấy defect mới trong fix.

**Chưa có ở local:** full B checkpoint, raw request13 manifest/receipt/effect journal để Main replay nguyên prefix. Vì vậy không mặc định generation 44 hoặc coi synthetic regression là gate actual-source. Generation/tip hash, DB hash, event count/prefix hash và owner JSON phải lấy từ export thực ở bước 3.

Tài liệu đầu vào:

- `pipeline_v2/reviews/cm4_survey_packet_fix_20261201/REPORT.md`, `validation.json`, `repro_before_canonical.json`, `audit_results.json`.
- `cache/sab01/plan.json`, `cache/sab01/B/{launch,admission,submission,result}.json` và `cache/sab01-bundle/` chỉ đọc.
- `pipeline_v2/reviews/cm4_survey_ab_20261201/evaluation/{A,B}/` và `comparison.json` chỉ đọc.
- AG report `C:/Users/ducva/.gemini/antigravity/brain/63910777-413a-494d-aace-9c87f4b3e4dd/cm4_survey_ab_report.md` là chẩn đoán tham khảo; checkpoint/hash mới là gate.

## 3. Bước 1 — export source B, chỉ đọc và 0 model

1. Kiểm profile/workspace `vanmmm400`, environment `main`, source call terminal đúng B/result SHA; không có source input đang chạy hay operator cạnh tranh. Kiểm apps/containers, global owner và grants qua read-only. Không deploy/clear/pop Dict ở bước này.
2. Đọc source `runs/<source_B>/generations/*.json` và `.sha256` trên State Volume. Tip là generation cuối có seal/chain hợp lệ; **không giả định có file HEAD.json**. Kiểm chain liên tục, parent hashes, binding `{bundle_sha256: source_manifest_SHA, run_id: source_B}`. Tip/seal phải ổn định trước và sau export.
3. Restore vào thư mục evidence **mới**, qua `DeltaCheckpoints` với callback commit bị cấm. Chỉ đọc chain/blobs cần cho B; không download full A hoặc base archive nhiều GB. Kiểm inventory/bytes trước khi lấy dữ liệu; không bỏ qua blob/tail thiếu hoặc unsealed tip. Không mở đường sửa source hoặc reingest để cho gate qua.
4. Pin source manifest, cloud spec, ledger DB/prefix, request13 admission/result, canonical/wire/raw reply, manifest file, effect attempt/submitted/returned/raw receipts, helper/cache journals, sealed generation metadata. Kiểm byte/hash của blob, DB schema, cursor và SQL tails. Old absolute paths chỉ là forensic data; resolve nguồn qua pinned relative paths trong root hợp lệ.
5. Lưu `source-contract.json`: source IDs/hashes ở mục 2, actual tip ordinal/hash, chain/prefix/DB/event count, receipt/admission/manifest/payload/schema/raw-reply hashes, source usage/caps, exact global owner và grant B. Ghi baseline A/grant A liên quan để bảo toàn. Owner nonce trong AG report chỉ là giá trị tham khảo; không tự điền thay read-only verification.
6. Tại source gate phải đúng: pending action là request13 success/received; không `action_started` cho request13; không in-flight/active action/final, không unresolved provider effect hoặc token unknown. Helper/cache phải thật sự 0 calls/reservations/unknown, không chỉ nhìn summary 0.

Nếu field/hash/state khác kỳ vọng: lưu evidence và báo cụ thể, không sửa dữ liệu cho khớp; không dùng nhánh recovery tổng quát để vượt gate. Các việc chuẩn bị độc lập như đọc code, tests có thể tiếp tục; provider vẫn tắt.

## 4. Bước 2 — triển khai resume adapter riêng

| File/scope AG được sửa/thêm | Việc phải làm | Tiêu chí |
| --- | --- | --- |
| `experiments/cm4_modal_runtime/survey_b_resume.py` (mới) | Source contract/validation, child spec, import prefix/manifests, repair proof, cumulative accounting. | Chỉ source B và request13 đã pin; không nhận arbitrary source/target hoặc fresh allowance. |
| `agent_harness/ledger.py` | Thêm event repair vận hành version riêng và validator tối thiểu. | Không tạo receipt mới, không thay requests/tokens/actions; schema đóng và chống duplicate. |
| `context_manager_v2/runtime_snapshot.py` nếu cần | Kiểm repair với context đang replay trước khi áp dụng. | Guard không thành bypass; key khác hoặc source khác bị reject cả khi rebuild/restore. |
| `cm4_modal_runtime/native.py`, `runtime.py`, `worker.py` | Dedicated spec/worker branch với seed → repair → execute_pending → checkpoint → provider; bật boundary/cache scheduler, helper accounting và terminal export cho resume. | Không đi qua zero-history fresh assertion; không gọi generic historical continuation/quarantine; không bỏ sót predicates trước đây chỉ có continuation/fresh. |
| `deployments/modal_cm4_runtime/survey_b_resume_service.py` (mới) và dispatch trong CPU `app.py` | Gate source/owner, one-successor claim, child state/checkpoints và lifecycle giữ parent owner. | Không dùng finally/finish của fresh A/B; không pop owner khi failure. |
| `reviews/cm4_survey_b_resume_20261201/run.py` (mới) | Read-only export, local prepare/inspect, upload, one submit, same-call collect, lineage-aware evaluate/compare. | Không nới operator A/B cũ; write-once receipt/admission, không retry spawn. |
| Tests tương ứng | Actual exported B replay + negative/restore/budget/lifecycle fixtures. | Gates ở mục 5 phải đạt trước deploy/model. |

Tái dùng các primitive kiểm hash/restore/one-shot admission từ runtime hiện có. **Không tái dùng nguyên logic `continuation.py`/`recovery.py`/clean-boundary của án cũ:** chúng chứa contract, request và allowance lịch sử khác. Không đổi constants của legacy để biến chúng thành B.

### 4.1. Import và event repair

- Child có run header/code binding mới; prefix semantic/paid events sau header được import nguyên vẹn với nguồn/hash/event-count. Bảo toàn raw reply/receipt/action/schema/source refs; copy frozen manifests nguyên bytes, giữ original B untouched. Kiểm prefix child khớp source, không bỏ bớt failed cost.
- `RunState.apply()` hiện từ chối unknown event; AG phải thêm event riêng có validator, ví dụ `survey_packet_context_repaired_v1`. Không tận dụng side effect `cm_context` của một kind khác để chèn sửa trạng thái.
- Event mới chỉ được mang delta **`cm_auto_query_view: {'survey_packet_pending': []}`** và repair proof đóng. **Cấm full `cm_context`**, key navigation khác, semantic fields, sửa receipt, sửa source_gate, tự tăng revision hoặc xóa final.
- Producer và replay phải kiểm: source/tip/prefix/request13/admission/manifest hashes đúng, before context đúng current replay, after context đúng frozen manifest, và diff duy nhất là pending. Hai old peers đã settled; request13 chưa được chạy action. Không chỉ tin hashes do event tự khai.
- Source contract/hash phải được pin vào child config/run header hoặc binding tương đương đã kiểm, để replay đối chiếu độc lập với repair event. Event không được tự chọn source/proof mới rồi tự xác nhận nó.
- Không append lại `request_result`; **không dùng `request_reconciled`** vì request13 đã success, khác loại unknown receipt mà API đó cho phép. Không dùng pre-provider abort hoặc đổi receipt thành unknown/error để gọi lại model.
- Repair một lần duy nhất, idempotent theo proof khi restore: event đã tồn tại thì xác minh, không append lần hai. Mismatch phải fail, không tự sửa những key khác.

### 4.2. Thực thi pending action trước model

1. Dùng frozen request13/schema/aliases và receipt gốc; context sau repair phải bằng original manifest.
2. Gọi `execute_pending()` đúng một lần; **không gọi `reply()` hoặc `prepare(admit=True)` trước đó**.
3. Kiểm requests/tokens không đổi; actions 12→13, đúng một action_started/action_result cho request13 và action result hợp lệ. Không in-flight/active/pending action còn lại.
4. Received bytes/refs không tăng do repair/action. Assessed/needs thay đổi đúng các spans và quyết định của frozen action, không hardcode rằng cả 421 byte được assessed. Không ghi hoàn tất phần chưa được model đánh giá.
5. `prepare(admit=False)` của bước kế tiếp phải fit actual tokenizer/schema trong cap; preview không tạo admission/cost.
6. Ghi checkpoint **post-action13 durable trước provider mới**. Chỉ mở provider sau khi milestone/proof đã commit và source/owner vẫn khớp. Nếu local action reject/coverage khác kỳ vọng thì giữ evidence, không tự nhờ model sửa bằng request mới để lờ gate.

### 4.3. Helper/cache, owner và kết thúc

- Resume branch không được rơi vào fresh worker zero-history checks hoặc generic continuation tự nạp legacy `gw3`. Helper bindings dành đúng query053591 và code hiện hành; journal/cache mới chỉ sau khi chứng minh source helper calls/reservations/unknown là 0. Không import cache từ A/án khác. Các needs vẫn chỉ được retrieval sau survey closure; không bypass `invalid_current_permit`.
- `worker.py` hiện chỉ truyền `boundary_complete` khi `continuation or fresh_case`. Dedicated resume phải được đưa vào predicate tương ứng, khởi tạo cache scheduler đúng source, export helper usage/cost và terminal survey/query evidence. Nếu chỉ seed/repair rồi bỏ qua boundary thì sau survey có thể không materialize helpers. Không bật nhánh fresh để lách việc này.
- Giữ nguyên exact parent global owner. Successor grant key derive từ source run + tip SHA, không target namespace; thêm once-per-source-B fence để tip/target khác không mint allowance mới. Claim `skip_if_exists=True`; đã có grant phải reject kể cả value giống nhau. Claim không chắc chắn thì giữ claim/evidence, không reset.
- Grant pin source contract/caps, fixed target, child bundle SHA và parent owner/grant. Kiểm lại source tip/owner sau claim trước khi gọi model; child state path phải mới. Một CPU input, max_containers=1, không operator khác.
- Không dùng `fresh_case_service` finally hoặc `survey_ab.finish` cho child. Chỉ release parent global owner khi child `complete/partial` sạch, error null, owner/grant exact expected và không còn in-flight/active action/**pending action**/unknown provider effect/token. Partial source/semantic unresolved được báo thật; không tự đổi thành complete.
- `unknown_cost.latency_ms=true` riêng lẻ không chứng minh call đang unknown; vẫn báo latency null, kiểm uncertainty của call/token/effect riêng. Failure/unknown giữ owner và successor grant; không tự submit successor nữa.

## 5. Bước 3 — tests và gate actual-source trước provider

| Gate | Phải đạt |
| --- | --- |
| Source | Chain/seals stable, ledger/event/receipt/manifest/payload/schema/raw hashes khớp, source13success/12actions/helper0, không in-flight/unknown/final. |
| Replay repair | Before→after chỉ pending[], context bằng frozen manifest; receipt/raw/prefix nguyên vẹn; requests13/actions12/tokens79473/2222 giữ. |
| Pending action | Execute đúng một lần; requests13/actions13, token và received không tăng; coverage/needs theo frozen action; action_started13 tồn tại đúng một, không còn pending action. |
| Durable restore | Checkpoint sau action13 restore lại đúng state/counters/coverage, không re-execute hoặc resend13. |
| Token/schema | Preview request kế không admit, input≤8500, output reserve1024 và context cap hiện hành; refs/offsets/hash/aliases đúng. |
| Survey → retrieval | Test 0-provider trên resume path sau post-action13 gate: fixture đóng survey → boundary/cache/helper-wave route được gọi đúng với remaining helper limits và query053591, không legacy cache; không chỉ test preview trong survey. |
| Negative | Thay bất kỳ key khác, receipt/raw/schema/hash, action13 đã chạy, old peers chưa settled, duplicate repair/grant, source tip/owner đổi, helper unknown đều bị chặn. |
| Accounting | Cumulative=prefix+delta một lần; không nạp baseline A/legacy cache, không cấp lại1109requestmới; atomic owner lifecycle không release failure/pending. |
| Isolation | Nhánh A/B/fresh/legacy cũ vẫn theo guards cũ; không đổi operator/evaluator cũ để nhận child. |

Tests local dùng network/provider bị chặn. Phải có test dùng **exported B prefix thực**, không chỉ fixture 3 paragraph. AG chạy thêm regression phù hợp với các file ledger/runtime/cache/worker mới sửa; Main đã kiểm fix nhưng không đại diện nghiệm thu adapter chưa tồn tại.

## 6. Budget và chi phí phải giữ

| Thành phần | Cumulative ceiling giữ nguyên | Prefix đã dùng | Phần còn lại |
| --- | ---: | ---: | ---: |
| Controller requests | 1.109 | 13 | **1.096** |
| Controller actions | 1.109 | 12 | **1.097 trước pending13**, còn1.096 sau nó |
| Controller input tokens | 9.804.672 | charged79.473 | 9.725.199 |
| Controller total tokens | 11.026.256 | charged81.695 | 10.944.561 |
| Embedding | 23 requests / 261.360 input | 0 | giữ23 / 261.360 |
| Reranker | 24 requests / 74.842.112 reserved tokens | 0 | giữ24 / 74.842.112 |

Mỗi request vẫn payload8500/output1024; retries cap0 giữ nguyên. Xác minh lại charged counters từ exported ledger, không chỉ lấy số báo cáo. Nếu khác thì không dùng bảng này để ép trần.

Child đã import 13 receipts nên `usage()` chứa prefix 79.473/2.222. Export **cumulative B** và **new delta** riêng; không cộng prefix thêm lần hai. Toàn bộ original B failure/CPU/cold-start/host latency được giữ trong lineage. Billing USD chưa biết vẫn chưa biết; không quy 0 model ở gate thành 0 CPU cost.

## 7. Bước 4 — prepare, một continuation và evaluate

Giao diện AG phải triển khai trong module operator mới (các subcommand này **chưa tồn tại hiện tại**):

| Subcommand dự kiến | Phạm vi |
| --- | --- |
| `export-source` | Read-only Modal/source evidence; 0 deploy/model/owner writes. |
| `prepare` | Local build closed contract + bundle overlay + launch config + upload inventory, sau gates actual-source; 0 RPC/model. |
| `inspect` | Pin code/operator/source/contract/caps/upload items, không reseal khi có mismatch. |
| `upload` | Upload inventory mới; dùng base archive/Qdrant snapshot đã có. Không upload old B checkpoint nếu cloud restore đọc trực tiếp original State Volume; evidence nhỏ phải pin đủ nếu cần. |
| `submit` | Exactly one fixed successor, write-once admission trước spawn; không dùng old submit B. |
| `collect` | Poll same saved child call tới terminal, không host deadline/cancel/resend. |
| `evaluate` / `compare` | Lineage-aware offline export/score/compare, không thêm model. |

Sau khi AG triển khai và kiểm:

1. Seal code/config/source proof; ghi exact bundle/source/owner/grant SHA, target/call scope và upload bytes vào AG report. Không tự giữ tên plan/bundle cũ rồi thay nội dung.
2. Chỉ deploy CPU app để thêm dedicated resume stage/service; giữ GPU/model/embedding/reranker deployments. Reuse corpus/index/snapshot; không reingest hoặc cold-start smoke.
3. Upload đúng inventory đã pin rồi submit child một lần. Source validation/repair/action13 gate được kiểm lại trong **cùng CPU input continuation** trước first new provider call; không cần thêm một paid model canary.
4. Admission có mà mất call ID, source/owner đổi hoặc claim uncertain thì giữ artifacts báo rõ, không spawn lần nữa. Có call ID thì chỉ collect đúng call. Job failure/unknown phải giữ owner/grant.
5. Trước terminal clean không release parent owner; terminal clean release theo mục4.3. Sau terminal xuất evidence phục vụ offline evaluation cả partial/failure, rồi dừng; không tự chạy thêm một successor khác.

Operator cũ đòi original run ID và `imported_events=0`, evaluator cũ đòi fresh contract. **Không nới các guard này.** Operator mới phải validate source lineage và imported prefix; không giả child là fresh B.

Artifacts mới ở `pipeline_v2/reviews/cm4_survey_b_resume_20261201/` và cache/state namespace mới. Original `cache/sab01/B/result.json`, `evaluation/B`, `comparison.json` và B failed marker không overwrite. Viết `comparison_recovered.json` riêng: A giữ nguyên, original B failure được liên kết, child/cumulative B/cost/coverage/newcode đều có provenance. Không tạo terminal marker giả để biến original failed B thành completed.

## 8. Tiêu chí hoàn tất giao AG

- Có source contract từ actual B, gate local/cloud chứng minh reply13 dùng lại và chỉ action13 chạy trước model mới; không thay semantic decisions lịch sử.
- Một successor trong quota còn lại; token/request/error/retry/unknown được tính đủ, không doublecount prefix.
- Terminal result/usage/coverage/pending/helper data và refs có hash, có source lineage; errors/partial được báo thật.
- So A với recovered B về survey requests/tokens/coverage/needs và downstream metrics; không coi ít token do thiếu coverage là tiết kiệm. Chấm missing needs phải kiểm nguyên văn, gold B không gán nhãn mọi need.
- Báo observed lifecycle/cold-start riêng; một án đã biết lỗi, B qua recovery nên không gọi là benchmark nhiều án hay fresh-run pair hoàn hảo.
- App/owner/grant cuối được kiểm theo đúng outcome, sau đó dừng. Không mở C/án khác hoặc tiếp tục điều chỉnh mô hình theo gold.
