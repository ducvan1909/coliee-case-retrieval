# CM4 — attribution trong source query và retrieval_query thay reason

> **Hiện hành sau decoder/P10:** freshv6/source-bound-v5/policyv3; querydecoder bỏpattern/lengthtrapping, hostnonblank/448tokensgiữ. Surveychỉđóngmộtlần, sauđó khôngresume/revise/groupnguồn. [REPORT triển khai và gatelocal](../../reviews/cm4_decoder_p10_20261204/REPORT.md). Các đoạn P10chỉkếhoạch/token448v5 phía dưới mô tả giai đoạn cũ. Chưa livequality bảnv6.

> Incident04/12: AGđãchạybảntoken448; stage1complete/freshstage2hostfailedsauclosure. Deepcopycatalogrepairvà[paidrecovery](../../reviews/cm4_v5_catalog_recovery_20261204/REPORT.md)giữ29receipt/21cache/caps, khôngđổiquery/retrieval/semanticprompt. Finalqualitychưađo; P10vẫnlàkếhoạch.

> Quyết định mới 04/12/2026: [P10 — pipeline một chiều](CM4_CONSOLIDATION_20261203.md#p10--pipeline-một-chiều-bỏ-resume_source_survey-chốt-04122026-chưa-triển-khai) bỏ `resume_source_survey` trong luồng mới. Revise/group/query generation chỉ thực hiện trước closure; sau closure giữ source/permit đã khóa. Hướng dẫn resume-before-revise/group của runtime đã triển khai bên dưới là lịch sử trước P10. P10 mới là kế hoạch, chưa sửa code/package/deploy/inference.

Ngày chốt: 04/12/2026. **Cập nhật sau yêu cầu triển khai: code/local đã hoàn tất; chưa deploy/inference bản mới.** [Báo cáo triển khai và gói AG](../../reviews/cm4_attribution_query_20261204/REPORT.md). Nội dung thiết kế và tiêu chí dưới đây được giữ để đối chiếu; kết quả retrieval/semantic vẫn chờ AG.

**Quyết định mới sau audit prompt:** retrieval_query dùng cùng cap448 rendered embedding tokens như source, bỏ trần240ký tự; controller1024 giữ. Sửa permit resume/partial và nested quotation scope. Giữ context bổ sung hiện tại và coi đó là các biến thể diagnostic, không đối chứng tách biến. Contract source-bound-v4/policyv2/freshv5. [REPORT/gói hiện hành](../../reviews/cm4_query_token_budget_20261204/REPORT.md) thay gói v4 ở trên.

Kế hoạch này kế thừa [kế hoạch hợp nhất](CM4_CONSOLIDATION_20261203.md), mở rộng P8 và thay yêu cầu giữ reason branch tại D01/D02/D16/D19 cho **luồng mới sẽ triển khai**. Runtime và artifact đã chạy vẫn theo contract cũ. [CM4_CURRENT](../CM4_CURRENT.md) phân biệt trạng thái triển khai với kế hoạch; không dùng tài liệu này làm lệnh chạy.

## 1. Mục tiêu và quyết định đã chốt

1. Nhánh `source`: thêm nguyên văn `a_supports.role='attribution'` đã được model chọn và host xác minh vào canonical source query, bên cạnh proposition, citation và group_member hiện có.
2. Nhánh model diễn đạt: thay đầu ra survey `reason` dành cho `search_needed` bằng **`retrieval_query`**, đồng thời đổi prompt để model viết query tìm quyết định nguồn, thay vì giải thích tại sao cần tìm.
3. Model sinh query ngay trong action survey hiện có (`assess_source_need`/`assess_source_needs` và các đường revise/resolve tương ứng). **Không thêm action sinh query, lượt controller, model call, classifier hay judge.** Không yêu cầu sinh cả reason và retrieval_query cho cùng quyết định search_needed.
4. Hai nhánh chạy cơ chế hybrid/fusion hiện có. Reranker tiếp tục dùng canonical source query; vì source query được thêm attribution nên đầu vào rerank có thể đổi. Không đưa retrieval_query vào reranker trong phạm vi này.
5. Giữ model, corpus/index/chunk, retrieval limits, RRF, pool50 và top10 passages rồi gom án. Không ghép thay đổi header filtering, trọng số fusion, top-k hoặc final identity prompt vào thử nghiệm này.
6. Không hotpatch paid/sealed run. Triển khai mới phải có contract/profile/cache namespace và bundle mới; lịch sử giữ nguyên.

## 2. Căn cứ và giới hạn của audit

Đầu vào: [audit 053591](../../reviews/cm4_053591_independent_deep_20261203/findings.json), [prompt survey](../../experiments/context_manager_v2/prompt_profiles.py), [schema và source binding](../../experiments/context_manager_v2/source_gate.py), [contract reason hiện tại](../../experiments/cm4_modal_runtime/retrieval_policy.py).

- Reason hiện được yêu cầu ngắn, schema giới hạn 240 ký tự, nhưng host dùng nguyên chuỗi accepted decision.reason làm retrieval query. Lý do hợp lệ cho survey chưa chắc đủ nội dung để đứng độc lập khi tìm kiếm.
- Ví dụ thật: `Court cites Justice Lagacé's analysis in a specific Federal Court judgment.` giữ tên thẩm phán nhưng chưa nêu analysis đó là quy tắc gì. Không dùng câu tự viết làm ví dụ nguyên văn án.
- 18/19 nhu cầu không có support; support duy nhất trùng proposition. Chỉ bật attribution trên nguyên input cũ sẽ không tạo đủ đối chứng để kết luận hiệu quả.
- 14/19 nhu cầu có context_complete=false. Không coi đó là 14 reason sai: context_complete còn phụ thuộc paragraph có được giao đầy đủ hay không, trong khi sufficient_for_search có thể đã true cho proposition.
- Trên 15 query đối chứng cố định, dual giữ 504/750 source-pool case-query slots, mất 3 gold slots và thêm 1; hai arms shortlist cùng 2 unique gold. Q10 có top10 là header ngắn. Các lỗi này còn liên quan fusion/cutoff/lead/rerank, không tự chứng minh đổi prompt/query sẽ sửa hết.
- Chưa có bằng chứng nhân quả rằng giới hạn 240 ký tự là nguyên nhân chính hoặc tăng giới hạn sẽ tốt hơn. Chưa có semantic validation cho thay đổi mới.

## 3. Contract nhánh source: thêm attribution

### 3.1. Text đầu vào

| Thành phần | Cách dùng trong source query mới |
|---|---|
| Proposition | Giữ nguyên raw text từ query case, là nội dung chính |
| Support citation | Ghép nguyên văn như hiện tại |
| Support attribution | **Bổ sung ghép nguyên văn** như các support hợp lệ khác |
| Support group_member | Giữ cơ chế ghép proposition thành viên hiện có |
| Nhãn court/party/quoted_source/unknown | Là metadata; không ghép chữ của nhãn vào query |

Host dùng một hàm canonical chung cho producer, validator, native/cloud, token fit, retrieval, rerank và publication. Giữ thứ tự ghép/khử trùng literal đang có; không sort lại, paraphrase hoặc tự kéo rộng cả đoạn. Text đã được bao hàm theo quy tắc literal hiện tại không được ghép lặp; span/ref/provenance của support vẫn phải được lưu dù text không làm query dài thêm.

### 3.2. Chọn và xác minh support

- Model quyết định mảnh nào giúp xác định người nói/authority; host không tự suy attribution từ tên riêng hoặc câu dẫn.
- Giữ giới hạn số supports và phạm vi refs hợp lệ hiện có; không mở thêm quyền đọc/chọn span trong thay đổi này.
- Xác minh query case ID, source hash, offsets, raw bytes, issued ref và source-region binding trước khi dùng. Role hợp lệ không chứng minh quan hệ attribution đúng ngữ nghĩa.
- Query không có attribution support hoặc attribution trùng text đã có phải giữ output canonical tương ứng; mọi khác biệt phải giải thích được.
- Chọn đúng supports là điều kiện đầu vào. Việc thêm role vào hàm ghép không tự làm model chọn đủ supports; phép đo phải kiểm cả chất lượng chọn và tác động ghép.

## 4. Contract sinh retrieval_query thay reason

### 4.1. Tên và phạm vi thay thế

`retrieval_query` là query model diễn đạt từ evidence query case để tìm quyết định nguồn của nhu cầu đã chọn. Đây là model-generated search text, **không phải nguyên văn, gold hoặc bằng chứng chứng minh query case viện dẫn candidate case**.

| Vị trí | Contract luồng mới |
|---|---|
| Survey search_needed | Bắt buộc retrieval_query không rỗng; bỏ yêu cầu reason cho cùng item |
| no_search_needed / need_more_context | Giữ reason/missing_context phục vụ giải thích hoặc đọc tiếp; không bắt sinh retrieval_query |
| reason_code | Giữ vai trò phân loại quyết định, không đổi thành query |
| Attribution metadata, proposition, a_supports | Giữ cấu trúc và provenance; role attribution được dùng thêm ở source branch |
| Final candidate/identity decisions, defer, blocker | Giữ các trường reason đang phục vụ giải thích; không đổi tên hàng loạt |
| Retrieval branch | Dùng tên retrieval_query thay reason trên contract mới, bên cạnh source |

Schema quyết định phải phân nhánh rõ theo decision; chặn search_needed thiếu query hoặc mang cả reason/query theo contract mới, thay vì âm thầm lấy field bất kỳ. Các API revise/choose/repair cũng phải nhận đúng schema tương ứng.

### 4.2. Nội dung model phải sinh

Prompt sinh query phải yêu cầu:

1. Viết một query tiếng Anh có thể dùng độc lập, nêu **nội dung pháp lý cụ thể cần tìm nguồn**, không chỉ tên chủ đề hay lời nhận xét rằng đoạn query case có citation.
2. Giữ điều kiện, ngoại lệ, quan hệ hoặc phân biệt pháp lý quyết định ý nghĩa của proposition.
3. Giữ tên án, citation/pinpoint hoặc người nói khi evidence query case đã thể hiện và chúng hữu ích cho phân biệt nguồn. Không bắt buộc phải có tên án; không đoán phần FRAGMENT_SUPPRESSED từ kiến thức ngoài đoạn đã đọc.
4. Dùng context/supports thực sự đã giao để hiểu proposition. Không thêm doctrine, authority hoặc quan hệ viện dẫn chỉ vì model thấy có vẻ hợp lý.
5. Không viết các câu giải thích tác vụ như “requires source identification” thay cho nội dung pháp lý. Không ép query phải khác nguyên văn bằng mọi giá; paraphrase chỉ có ích nếu giữ đúng nghĩa.
6. Nếu chưa hiểu đủ proposition/speaker/quotation để viết query có căn cứ, dùng đường need_more_context hiện có. Không làm câu mơ hồ nghe có vẻ đầy đủ để được approved.

Prompt đề xuất cho source_survey/source_resolution, phải tích hợp với các chỉ dẫn chọn raw refs hiện có:

> For search_needed, write retrieval_query in the same assessment action. Write a standalone English search query to find the source decision for the selected proposition. State the specific legal rule or reasoning to be sourced, retaining distinguishing conditions and exceptions. Include observed authority names, citations, pinpoints or speaker clues when useful and supported by the delivered query case evidence. Do not guess suppressed text or add unsupported legal content. Do not explain why a search is needed. If the source question is not sufficiently clear, use need_more_context instead. Do not also write reason for search_needed.

Prompt permit_selection phải mô tả đúng hai đầu vào đã khóa: source canonical và retrieval_query được chấp nhận ở survey. Không để chỉ dẫn cũ nói chỉ source được tìm, hoặc yêu cầu model viết issue/query mới trong action search.

### 4.3. Độ dài, token fit và chi phí

- Retrieval_query có cùng cap với một source query:448 token sau render_query instruction và special tokens, dùng tokenizer/profile embedding thật. Không dùng số ký tự thay cho token và không truncate.
- Controller output1024 giữ; trần448 là giới hạn tối đa, không là độ dài cần viết. Prompt cho phép ít batch items hơn khi query dài; response bị cắt không được dùng làm quyết định, recovery/cost giữ.
- Token fit kiểm trên đúng text gửi từng branch với tokenizer/budget thực. Source có thêm attribution cũng phải qua kiểm; vượt cap thì đi đường revise/read/defer hiện có, không truncate hoặc tự bỏ support.
- Không thêm model call theo thiết kế đường thành công. Độ dài prompt/output, số batch items vừa cap và số retry có thể đổi; phải báo số call/token/latency thực. Không bảo đảm chi phí tuyệt đối giữ nguyên.
- Không thêm bước model kiểm chất lượng query trong production. Semantic adequacy do model sinh và đánh giá experiment; host chỉ kiểm contract/provenance/budget.

## 5. Truyền dữ liệu, provenance, nhóm và cache

Luồng mới: **cùng action survey → accepted retrieval_query + raw proposition/supports → đóng survey/permit → khóa hai branch inputs → hybrid từng nhánh → fusion/pool50 → source rerank → top10 → review candidate case**.

- Lưu retrieval_query cùng original successful model action, decision revision, source hash/ref/offsets và prompt/schema/profile versions. Gắn nhãn model-generated; xác minh durable origin bằng action/result thực, không cho current row tự chứng minh xuất xứ.
- Freeze exact text và hash của hai nhánh. Hash nguồn raw và hash text query phải là các trường phân biệt được.
- Query mới phải đi xuyên manager/worker, waves, capacity/accounting, frozen branch inputs, cache seal, native registration, export và evaluator. Query-only candidates/passages không được mất trên đường publication.
- Khi revise proposition, supports hoặc query, kiểm binding và invalidate mọi derived inputs/cache phụ thuộc. Không dùng receipt cũ cho text mới; nếu source đổi thì rerank input cũng đổi.
- Grouping phải giữ đúng nhu cầu nguồn chính và quan hệ các thành viên. Không gộp theo topic để làm query rộng hơn. Query của main chỉ reuse nếu còn mô tả đúng nhu cầu; nếu nhóm đổi semantic target thì cập nhật query trong action group/revise đã có, không thêm action sinh query riêng và không tự nối các reason cũ. Contract group/revise phải ghi nhận accepted model input cho phiên bản nhóm mới.
- Exact-equal branch texts dùng một physical branch/một vote theo cơ chế hiện có; gần giống ngữ nghĩa không bị host tự gộp. Theo dõi chi phí logical branches và physical calls riêng.
- Fingerprint/cache key phải bao phủ canonical source text, retrieval_query, policy/prompt/schema versions và các model/index/reranker bindings liên quan. Thay tên/mục đích field không được reuse cache cũ chỉ vì text tình cờ giống.
- Unknown/pending provider giữ cùng call để collect; không clear owner/grants, reset quota hoặc resend unknown do chuyển profile.

## 6. Compatibility và lịch sử

- Sealed survey/checkpoint/receipt/report cũ giữ decision.reason và policy cũ. Compatibility reader đọc đúng contract cũ khi inspect/replay theo phạm vi được cấp; không ghi ngược lại lịch sử.
- **Không rename reason lịch sử thành retrieval_query rồi gọi đó là output của prompt mới.** Một survey cũ không thể tự có query mới mà không có model generation mới.
- Luồng mới dùng version/profile/policy mới, không fallback retrieval_query thiếu sang reason cũ. Đường native/cloud phải reject version mismatch trước provider.
- Chọn cách version cụ thể và liệt kê readers/writers/migrations trước triển khai; compatibility không mở thêm legacy fresh entrypoint.
- T1 zero-controller cũ chỉ đo old reason inputs. Muốn đo prompt mới cần artifact query mới do AG/user sinh có provenance và cost; không tuyên bố T1 cũ đã đánh giá thay đổi này.

## 7. Phạm vi triển khai dự kiến

| Hạng mục | Điểm cần sửa/kiểm |
|---|---|
| Schema và assessment state | source_gate.py: decision-specific fields, source canonical query, original args, revise/repair/group bindings |
| Prompt/catalog | prompt_profiles.py, live.py, catalog_descriptor.py và catalogs thực sự được emit: hướng dẫn retrieval_query thay reason và mô tả đúng dual inputs |
| Branch policy/provenance | cm4_modal_runtime/retrieval_policy.py và callers: version mới, durable accepted query, branch names/hashes |
| Compute/runtime/cache | dual_search.py, canonical compute modules và native/cloud/waves/publication consumers: parity, fit, accounting, stale cache rejection |
| Prepare/export/evaluation | Spec/profile/manifest/query receipts/telemetry: khóa phiên bản, hiển thị đúng model query và raw source |
| Docs/handoff | Current/runbook chỉ chuyển trạng thái khi implementation/local gates đạt; lệnh AG phải là gói mới có seal |

Đây là điểm vào theo code hiện tại, không phải danh sách file đóng. Khi triển khai phải truy đủ callers/consumers đang dùng reason_query/reason_provenance/branch reason, tránh sửa mỗi producer mà sót validator/cache. Không đổi toàn bộ field reason trong repo.

Với triển khai đáng kể: Main giao implementer code theo ownership cụ thể; tester độc lập kiểm bản code cuối, dùng tester_advanced thay tester nếu trọng tâm là state/cache/recovery. Tối đa hai subagent; không hai agent sửa cùng file. Lượt viết kế hoạch này chưa giao triển khai.

## 8. Kiểm local trước provider

1. Schema/prompt: search_needed chỉ sinh retrieval_query; non-search decisions và final identity reason giữ đúng nghĩa. Cả single/batch, revise, resolve, repair và group qua cùng contract. Không còn prompt mâu thuẫn hoặc hành động viết query lần hai.
2. Source parity: không attribution giữ nguyên; attribution mới ghép đúng raw text; support trùng không lặp; mixed supports/group giữ order và provenance; invalid refs/hash/offset/role bị chặn.
3. Branch parity: native/cloud cùng hai exact inputs và budget. Missing/empty/tampered query, stale revision/group và origin receipt sai bị reject; exact-equal text chỉ một physical branch/vote.
4. Cache/recovery: policy mới không ăn cache cũ; source đổi invalidates rerank; query-only hits còn sau publication; resume giữ same-call/receipts/cost; unknown không resend. Không test bằng sửa sealed artifacts.
5. Actual tokenizer và output schema fit với batch tối đa, nhiều supports và query sát trần; không lấy JSON truncated làm quyết định. Giữ bản recoverable và báo failed/retry usage.
6. Dry-run trace/provider-blocked transport xác nhận không có stage hoặc controller call sinh query bổ sung. Đây là kiểm kiến trúc, chưa chứng minh số lượt thực tế bằng run cũ.

## 9. Đánh giá hai thay đổi riêng và kết hợp

**Mục này là thiết kế đối chứng ban đầu. User sau đó đã chốt coi context/query hiện tại là sửa đổi bổ sung, không phải đối chứng.** Giữ diagnostic các biến thể và fresh integrated, ghi rõ không causal attribution; không quy chênh lệch A/C riêng cho prompt. Không phát sinh model call để tái tạo reason baseline.

### 9.1. Ma trận đối chứng

| Arm | Source query | Nhánh model diễn đạt |
|---|---|---|
| A — baseline | Quy tắc cũ, không ghép attribution | Accepted reason cũ |
| B — attribution only | Thêm attribution hợp lệ | Cùng reason với A |
| C — query only | Cùng source với A | retrieval_query theo prompt mới |
| D — kết hợp | Cùng source với B | Cùng retrieval_query với C |

- A/B giữ cùng proposition/supports, chỉ đổi quy tắc ghép. Chọn input thực sự có attribution support hợp lệ; nhóm không support hoặc text trùng là control.
- A/C so trên cùng need, evidence và source inputs. Query mới phải có model-generation receipt; matched experiment có thể replay assessment với cố định source selection/evidence để chỉ đo phần viết query. Đây là inference experiment riêng, **khác** với việc production không thêm call.
- C/D giữ exact query model sinh. So prompt/reason cũ và mới với cùng model/settings; công bố giới hạn nếu cần sinh lại baseline thay vì reuse sealed reason.
- Ưu tiên needs tại query case[18]/query case[21]/query case[25] của 053591 đã audit, lấy nguyên văn án gốc với hash/spans. Support bổ sung thủ công cho experiment phải có provenance và nhãn riêng, không gán thành lựa chọn model run cũ.
- Fixed-input experiment không đo được việc prompt mới làm model chọn proposition/support khác. Sau đó mới chạy fresh integrated survey/retrieval/review để đánh giá toàn luồng và báo khác biệt đầu vào.

### 9.2. Chất lượng và cost cần báo

- Trước retrieval: query có đứng độc lập, giữ đúng nội dung/điều kiện/ngoại lệ, authority clues có căn cứ, có câu giải thích tác vụ hoặc chi tiết bịa không. Reviewer đọc nguồn gốc; không chỉ đếm keywords.
- Trace đúng gold theo từng authority need: mỗi channel/branch → union → pool50 → passage leads → rerank → top10 → evidence đã đọc → final selection. Báo gold gained/lost và source-pool retention, không chỉ tổng recall hợp.
- Tách candidate coverage khỏi passage/rerank effects; source attribution đổi cả hai. Shared pointwise scores chỉ reuse khi exact query/document/model inputs khớp. Không dùng score của source cũ làm score của source mới.
- Báo header-only slots, hữu ích của body passages, unresolved/false positives/false negatives và unique case P/R/F1 nếu có gold. Không biến query cùng topic hoặc corpus-only model judgment thành gold.
- Báo controller/model requests, prompt/output tokens, embedding từng branch, reranker passages/tokens, latency, retry/failure/unknown, cache reuse và physical shared cost không đếm hai lần. Bao gồm chi phí sinh input experiment và fresh survey.
- Không tune bằng holdout. 053591/021095 là discovery; kết luận tổng quát cần tập độc lập trong phạm vi đánh giá được giao.

## 10. Trình tự và điều kiện hoàn tất

1. Freeze baseline/source spans, liệt kê contract consumers và chọn version/profile mới; bảo toàn worktree/artifacts có sẵn.
2. Triển khai schema + prompt + canonical source + provenance/branch consumers đồng bộ; kiểm local ở mục 8. Chưa chạy provider.
3. Chuẩn bị gói/lệnh AG cho matched experiments và full fresh run có giới hạn rõ; không dùng sealed campaign cũ để áp code mới. Codex chuẩn bị/local checks; AG/user thực hiện inference/deploy theo phân công hiện hành.
4. Báo riêng hai mức: **implementation/local contract đạt** và **semantic/retrieval quality đã hoặc chưa được xác nhận**. Chưa có kết quả remote thì giữ trạng thái chờ đánh giá, không đánh dấu cải thiện từ schema PASS.
5. Chốt bằng evidence từng tầng, cost và regression. Nếu query mới yếu hoặc combined không cải thiện, báo kết quả và nguyên nhân quan sát được; không tự mở vòng tăng cap/top-k/model hoặc sửa gold để đạt.

Trong lượt tạo tài liệu ban đầu không sửa runtime hoặc gọi provider. User sau đó đã yêu cầu triển khai và chuẩn bị lệnh deploy/inference; kết quả cập nhật ở mục 11.

## 11. Triển khai và bàn giao 04/12/2026

- Contract `cm4-source-bound-v3`, policy `retrieval_query_plus_attributed_source_v1`; fresh runtime/spec/launch v4. P9 compact input được giữ. Search-needed dùng query 1–240 ký tự và không có reason; non-search/final reasons giữ. Raw attribution đi qua canonical composer dùng chung producer/validator/fit/rerank. Không thêm call trong production.
- Group/revise/resolve/repair và nested wire refs đã nối; group dùng query mới trong action có sẵn, giữ supports thành viên, ungroup khôi phục query gốc. V3 không tự chia/gộp rồi reuse query của semantic target khác. Vượt cap giữ unresolved cho model xử lý.
- Provenance dựa successful durable action, purpose-version và exact texts được pin trong cache/waves/native/cloud. Historical reason không được nâng thành query mới; old factories/contracts chỉ đọc lịch sử theo phạm vi cũ.
- Kiểm cuối 177 tests: 176 PASS / 1 Windows symlink skip, 0 failure/error. Gồm actual fresh worker, relocated root, grouped source, frozen tokenizer/input và tối đa batch 3 × query240 × 4 supports. Review core độc lập 15 tests và actual Engine/group probes đạt; reviewer hết quota trước vòng chốt backend cuối, Main chốt regression seal bằng test.
- Gói mới gồm đối chứng bốn arm trên 4 fixed needs (query case[18]/query case[21]/query case[25] và control không đổi text), rồi fresh toàn luồng. Query generation của experiment là 4 call riêng có receipt/cost, không gọi đó là survey output production. Supports bổ sung thủ công được gắn nhãn. Hai nhánh A/B giữ old reason; C/D dùng cùng query mới. Rerank chỉ chia sẻ scores giữa exact source/document/model inputs giống nhau.
- Experiment cap: controller4, embedding16, reranker8; fresh giữ controller1109, embedding46, reranker24 cùng token caps đã chốt. Đây là hai scope mới do yêu cầu test/inference lần này, không reset allowance của run cũ. New RUN/once keys riêng, owner/unknown cũ không clear.
- Gói/lệnh và seals ở REPORT/READY; Codex chỉ local prepare, không deploy/upload/submit/collect RPC. Case-level gold chỉ được evaluator offline dùng; target-specific authority gold chưa có, header/useful-body cần review nguồn sau run. Không suy quality từ protocol PASS.
