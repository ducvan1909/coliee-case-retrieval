# P2 nhỏ — schema parity và native source-binding lifecycle

## Cập nhật 27/11/2026 — model run hoàn tất

AG hoàn tất 22/22 requests/7 cặp, decoder chấp nhận 8 schemas có nested anyOf trong những đường thực dùng; không phải mọi branch đều đã thử. Experiment scope/review complete, native full case chưa complete. [Audit kết quả](../../reviews/cm4_citation_p2_results_20261127/REPORT.md) và [validation](../../reviews/cm4_citation_p2_results_20261127/validation.json): provenance/schema/seal PASS, semantic acceptance chưa đủ, full290 giữ chưa chạy.

Q38 grounded positive, Q21 local negative có căn cứ, Q58 unresolved giữ binary control; Q39/Q49/Q52/Q56 assertive negative còn thiếu evidence trong actual payload. Bảy close-query reasons xét citation lại dù prior decisions vẫn hiện diện; candidate_list nhận final-decision prompt mâu thuẫn nhiệm vụ phase. Bước tiếp đề nghị sửa phase/summary và targeted evidence gaps, chưa có production patch/inference mới. Phần bên dưới giữ kế hoạch và checkpoint trước inference theo lịch sử.

Người dùng giao triển khai sau khi chốt P1. Phạm vi: code, kiểm local, prepare và lệnh AG; không inference/deploy bởi Codex và không mở full290.

## Hai thay đổi tách biệt

1. Native args schema giữ5fields nhưng ràng buộc label/ref bằng các nhánh `anyOf`: cites_B/cites_other cần ít nhất1 identity_ref đã offer; unresolved cho rỗng. Target unbound hoặc không có candidate case identity pool chỉ được unresolved. `b_refs=[]` vẫn hợp lệ, không thêm judge/call bắt buộc. Host vẫn kiểm received roles/source hashes/readiness/bound scope. Không tự điền ref hoặc đổi label.
2. P2 dùng prompt version `citation_v2` tường minh trong native InputPolicy/config/registry. Giữ nguyên v2 instructions đã thử, kèm CORE an toàn/provenance và hướng dẫn native scope/readiness/điều hướng ở phase tương ứng. Không gọi đây là so sánh chỉ-schema hoặc chỉ-evidence với P1; native lifecycle/phase guidance khác frozen probe.

P0/P1 `final_fields()` giữ nguyên legacy shape để đọc kiểm các packet đã seal; schema alignment nằm ở native builder version riêng `citation_native_refs_v2`. Historical snapshots/results không sửa; code binding đổi bắt buộc namespace mới. Native duplicate refs vẫn host-rejected; không âm thầm đem policy dedup của P1 sang native.

## Cohort và giới hạn

7 pairs đã biết outcome ở development, lựa chọn theo vấn đề cần kiểm, không phải holdout hoặc bộ binary gold mới:

| Ordinal permit gốc | candidate case | Mục đích kiểm |
|---:|---|---|
|21|070847|Source scope có thể đổi khi đọc vùng query case lân cận|
|38|020605|Liên kết ngữ cảnh mạnh, vẫn chưa adjudicate positive|
|39|008851|query case pointer7 nhưng candidate case kết thúc6; kiểm model sử dụng evidence|
|49|087624|Nguồn trung gian trong quote chain, không cấm BquoteC|
|52|038636|Cùng Hargrave nhưng order/ngữ cảnh khác nhau|
|56|024069|Trùng VISX, Bpara17 về chuyên gia; kiểm đọc đúng pointer|
|58|041791|Một binary negative control có attribution FCA rõ|

Giữ nguyên permit/query/source hash và tất cả hits của candidate case đó từ top5 frozen. Không rerun survey/search/embedding/reranker. Các candidate case khác nằm ngoài phạm vi thí nghiệm, không tự gán negative hoặc coi review xong; đây là scope restriction được khai báo, không thay ranking để báo retrieval tốt hơn.

Fullsnapshot58/290 và original closure/source_gate/anchor_drafts được giữ nguyên. Derived snapshot chỉ chọn7jobs/7pairs, khử các ứng viên ngoài scope ở các jobs đó. **Không giả consumed/deferred cho51permit còn lại.** Native survey `can_finish` phải vẫn false sau thí nghiệm nhỏ.

## Boundary, resume và prediction

Runner dùng chính native loop, thêm optional safe-boundary hook mặc địnhNone để các caller cũ giữ hành vi. Sau khi7queries có conclusion và không in-flight/pending/active action, P2 dừng **trước prepare tiếp theo**, không gọi finish_case_review/stopcomplete và không sửa state.final. Báo `experiment_scope_complete`, `experiment_review_complete` riêng; partial query hoặc candidate case chưa final vẫn được ghi pending, không tạo thành complete thật.

Fullcase_complete luônfalse; result native_final có thểnull ở experiment boundary. Nếu terminal do failure/budget/operator stop thì giữ terminalnative và partial. Requestlimit200 là tổng calls diagnostic đã pin, budget stop terminal, không phải pause. Không có host GPU deadline; poll cùngcall.

Prediction diagnostic dùng citation reducer từ accepted edges, không supported assessment/rerankscore. Lưu targetstatus/hypothesisrevision/Aselectedspans/originalanchor/refs/packet/request/action IDs; span khác anchor chỉ là thông tin để review, không host quyết định driftsemantic. Model vẫn chịu trách nhiệm source identity.

Resume dựng lại từ durableledger; completed scopedresult có seal+snapshot+ledgerfingerprint và không gửi thêmcalls. Unknown/pending không resend. Safeincomplete nonterminal không freeze thành completedresult, có thểresume; source/code/pairset/model/prompt/schema drift bị bác trướcadmission. Giữ đủ usage/errors/retries/traceguard.

## Gates

Local: truth-table label/ref,4realP1emptyrefoutputs, tool/hostargsparity, noBidpool/unbound, b_refs[] valid, immutableversion; native7pairsscripted loop và bound/unbound scope, noassessments, can_finishfalse, queryadvance/idempotentresume/tamper/unknownnoresend, guarddefaultregression; exacttokenrender cho firstpayload và các phase/finalschemas trong đườnglocal.

Actual-model: AG kiểmpin/schema decoderthật vànative receipts, sourcebinding/evidence reads/requests, model labels/reasons và partial. Localmock/protocolPASS không đạt semanticG4. Không autoapprove290 khi7queriesconcluded; reviewer kiểm source target, positive bridge vàcounterevidence. Nếu model tiếp tục bỏphảnchứng thì ghi thất bại, không chồngpromptv3/judge.

Chưa đo retrievalrecall/microF1/P3; giữ knownlabels ngoài modelpayload. Chốtthínghiệm nhỏ hoànthành khác với đưa hệ thống vào runchính.

## Checkpoint triển khai local

**96/96 PASS**, gồm schema/4realP1ref failures, 7-pair native lifecycle với scriptedcontroller và88regression native/guard/runtime/prompt. Bảy query có quyết định bound/unbound/3labels, nativecase không bị fakecomplete, resume/unknown không gửi lặp và checkpointnonterminal vẫnresumable. [Report/validation](../../reviews/cm4_citation_p2_20261126/REPORT.md), [lệnh AG](../../reviews/cm4_citation_p2_20261126/AG_RUN.md).

Namespace `cache/cm4-citation-p2-native-small-20261126`:7pairs/7B/10hits,preview1.323token,0providerrequest/rawdelivery/edge;full58closuregiữnguyên. Tokenizerpin kiểm28scriptedpayloads1.213–6.461input và7finalschemas,outputmẫu tốiđa96token. Codebindingfinal khớptest/preflight;oldP0/P1bytesgiữnguyên. Remote decoder/modelP2chưachạy,khôngsemantic/F1/full290claim.
