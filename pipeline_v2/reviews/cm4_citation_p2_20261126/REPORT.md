# P2 native nhỏ — triển khai local, chưa inference

> **Checkpoint mới 27/11/2026:** AG đã thực chạy xong 22 requests/7 cặp. [Audit kết quả riêng](../cm4_citation_p2_results_20261127/REPORT.md) chốt protocol cho đường thực dùng, chưa semantic/full290. Nội dung bên dưới là báo cáo chuẩn bị local trước inference, giữ nguyên làm lịch sử.

Theo yêu cầu tiếp tục sau P1, đã triển khai **schema parity và runner native7pairs**. [Kế hoạch](../../docs/plan/CM4_CITATION_P2_NATIVE_SMALL_20261126.md), [lệnh AG](AG_RUN.md). Chưa model/deploy/commit/push hoặc mởfull290 bởi Codex.

## Thay đổi

- Native `citation_contract.native_parameters()` giữ5fields, dùng hai nhánh args `anyOf`: assertive labels cần identity_refs≥1; unresolved cho phép0. Không có Bpool hoặc unbound chỉ offered unresolved. Host validator giữ nguyên source/role/bound/received checks, không tự bổ sung refs/đổi label. `b_refs=[]` vẫn hợp lệ, không bắt entailment.
- Builder dùng ở cả toolparameters và structured schema của final frozen/directnegative. Schema policy=`citation_native_refs_v2` được pin trong nativeconfig/payload. `final_fields()` cũ giữ nguyên cho việc kiểm P0/P1 đã seal; historical model output không sửa.
- Registry/InputPolicy thêm `citation_prompt_version` opt-in. P2 pin existingcitation_v2, thêm CORE và native scope/readiness guidance ở các phase; không thêm promptv3, fieldgiảithích hoặc judge/call bắt buộc. V1/legacycallers giữ defaultversioncũ; không trộn profile khi resume.
- Engine pin promptversion/schema policy theo InputPolicy. Native duplicate refs vẫn bị bác; policy dedup P1 không tự chuyển sang native.
- Native loop thêm `boundary_complete=None` opt-in hook, chỉ gọi khi khônginflight/pending/active và trước compile. DefaultNone giữ luồng cũ; P2hook kết thúc experiment mà không ghi nativecomplete hoặc gọi selectorcũ.

Package mới `experiments/cm4_citation_p2/` import nguyên fullsnapshot58/290, derived7pairs giữ fullclosure/sourcegate. Các pairs Q21→070847,Q38→020605,Q39→008851,Q49→087624,Q52→038636,Q56→024069,Q58→041791 được chọn làm development diagnostic, không gold/expectedlabels trong solver. Chỉ giữ một B/job với tất cả originalhits của B đó; không rerank/search lại.

## Trạng thái và tính trung thực của completion

P2 dừng sau7queriesconcluded ở safe boundary. `experiment_scope_complete` tách khỏi `experiment_review_complete` (đủ7candidatefinals). Unreviewed/unresolved không fake thành negative. `native_case_complete=false`, có thể `native_final=null` bình thường;51permits/283pairs ngoài scope vẫn chưa xử lý, `survey_policy.can_finish` không bị bypass.

Prediction diagnostic từ citationedges, không candidate_states/supportassessment. Packet audit giữ targetstatus/hypothesisrevision/selectedA spans/originalanchor/refs/request/action. Scope byte differences chỉ ghi mô tả; semantic scope drift cần review, không host veto. Positive semantic vẫn do model; outcome-exposed cohort không là holdout.

Safe incomplete nonterminal trả checkpointresumable và không viết completedresult. Completed result có seal/snapshot/ledgerfingerprint, resume không gửi lặp. Raw source/externalfreeze/pairset/code/prompt/tokenizer drift bị bác. Unknown/providerfailure/budget/STOP giữ state thật, không tự restart. Budget200totalrequests đã pin cho7pairs; không hostGPUdeadline.

## Kiểm local và preflight

[Local validation](local_validation.json), [test log](local_tests.log), [token preflight](token_preflight.json), [prepared validation](preflight_validation.json), [review độc lập](independent_review.json). Actual model/remote structured decoder vẫn chưa chạy.

**Bản chốt 96/96 local PASS**, không failures/errors/skips; code binding ổn định. Gồm5alignment +3nativeintegration và88native regression/guard/prompt/runtime tests. Tokenizer/template thật kiểm **28 payload** trên đườngscripted, input **1.213–6.461 token**,7frozenfinals; mẫu outputreason240 tối đa96token. Đây là samplefit, không phải upperbound output thực tế.

Namespace `cache/cm4-citation-p2-native-small-20261126` firstpreview **1.323 token**,7pairs/7B/10hits, **0 controller requests**,0raw delivered/edges. Original closure58/sourcegate giữ nguyên,51permits/283pairs ngoài scope;3namespaceP0/P1 lịch sử kiểm toàn bộ bytes không đổi. Old fullnativepreflight không được resume bằng code binding mới. Implementer hết usage sau bản sửa đầu; Main hoàn tất code/kiểm local, reviewer độc lập đã review cuối và không còn confirmed blocker, không thay model reviewer âm thầm.

Tests kiểm 24 tổ hợp bound/Bpool/label/refs,4realP1emptyidentityoutputs, tool/schema parity, final_fieldslegacyunchanged, unbound/noBpool, b_refs[] và nativehostvalidation. Integration dùng nguồn corpus/frozenretrieval thật với local scriptedcontroller, không coi labels fixture là semanticgold:7queries/7decisions có cảbound/unbound/3labels, closure58giữnguyên, can_finishfalse, nativefinalNone, noassessments/selectorfallback, idempotentimports/resume/tamper/unknownnoresend và checkpointsafeincomplete.

Local tokenizer/template pin thật kiểm payload các phase và7finalschemas từ đườngscripted; sampleoutputreason240 dướicap không chứng minh model tự trả đủ hoặc worker compile nestedanyOf. Model có thể chọn đọc/retain khác và gặp unfit; không hứa mọiturnđềufit từ firstpreview hay scriptedpath.

Một số developmenttests ban đầu bị codebindingguard bác đúng khi source đang được hoàn thiện; sau đó một fixture kỳ vọng assessmentsdict thay vì native snapshot list được sửa. Giữ developmentlogs, không sửa production để thỏa kỳ vọng sai. Final acceptance dựa binding/test receipt chốt riêng.

## Giới hạn và bước AG

Đây là chuẩn bị kiểm native lifecycle, **chưa giải quyết những lỗi suy luận P1**. Bốn missingrefs có schema mới chặn từ output, nhưng điều đó không tạo identitybridge hay positivegold. Decodercompile thật, scopechoice/readiness/readrefs, reasoningcounterevidence và costs phải kiểm bằng AG.

Không làm full290 hoặc P3/metrics trong lần này. Giữ các cải tiến evidence/readiness/provenance/runtime snapshot/progressguard/trace delta trước đó. Nativecode đã đổi nên mọi namespace cũ giữ seal, không resume bằng code mới; P0/P1archiveinspect vớiallow-code-drift chỉ đọc và vẫn kiểmraw/seals.
