# Policy quyết định tìm nguồn — kế hoạch và triển khai 06/12/2026

## Phạm vi được giao

User yêu cầu ghi kế hoạch chi tiết, triển khai và giao AG thực hiện/đánh giá. Không thêm ví dụ vào prompt. Codex chuẩn bị code, packet, tests, seal và lệnh; AG thực hiện Modal. Giữ Qwen3.8-27B-FP8; không tự deploy/inference từ Codex. Không chạy lại run retired/cancelled, không clear owner hoặc đổi artifacts đã seal.

Mốc1 triển khai và đánh giá policy quyết định nguồn. Mốc2 **làm sau**: retrieval trong query case để tìm context; chỉ cân nhắc sau khi đánh giá mốc1. Không gộp sửa attribution/query identity, tăng outputcap/topk, thay embedding/reranker hoặc auto-stopping runtime vào phép đo này.

## Căn cứ và giả thuyết

Đối chứng đã chạy ở `reviews/cm4_need_diagnostic_acceptance_20261205/REPORT.md`: N10 từ chối tìm vì tên nguồn bị suppress dù còn reporters/legal content; N13 bỏ tìm vì citation đã hiện diện. N13/N15 còn sai attribution/query grounding dù refs đầy đủ. Vì vậy sửa decision policy có cơ sở, nhưng không chứng minh sẽ chữa query-generation/retrieval hoặc COLIEE quality nói chung. Hai N15-U bị length phải giữ là lỗi execution, không chấm thành hiểu sai.

## Mốc1: định nghĩa quyết định

Tách ba câu hỏi: (1)có nhu cầu tìm quyết định nguồn; (2)evidence hiện có đủ để bắt đầu truy hồi; (3)candidate identity/quan hệ viện dẫn đã được xác nhận. Survey xử lý1/2; câu3 thuộc review sau retrieval. Missing identifier không đồng nghĩa unclear target. Citation hiện hữu là đầu mối tìm nguồn, không phải retrieval đã hoàn tất.

| Quyết định | Điều kiện |
|---|---|
| search_needed | Có nhu cầu nguồn; phạm vi tìm đủ rõ; có nội dung pháp lý cụ thể hoặc đầu mối định danh hữu ích để truy hồi. Không cần đoán tên bị suppress hoặc biết trước candidate ID. |
| need_more_context | Evidence còn thiếu ảnh hưởng thực sự đến hiểu mệnh đề, source target, quotation/attribution scope; đọc vùng nguồn có thể giải quyết thiếu sót. |
| no_search_needed | Evidence đã xem của phạm vi chọn hỗ trợ không có nhu cầu tìm quyết định nguồn. Không dùng thay unknown, khó tìm, thiếu tên hoặc đã thấy citation. |

Không ép mọi citation/mệnh đề pháp lý thành search. Không mặc định facts/procedural/party submissions không có nhu cầu: model phải xét vai trò nguồn trong phạm vi đó. Bất định speaker chỉ chặn search khi nó làm mơ hồ target/nội dung cần tìm, không phải mọi bất định đều chặn.

## Hướng dẫn và các trường hiện có

Sửa guidance tại survey/resolution và tool description liên quan, tránh chỉ nối thêm cảnh báo mâu thuẫn. Không có few-shot hay ví dụ trong prompt. Không thêm lượt self-judge hoặc yêu cầu chain-of-thought.

- context_complete: độ đủ context của scope đang đánh giá, không phải đã biết chắc candidate identity. Coverage cơ học/paragraph_complete do host giữ đúng contract.
- sufficient_for_search: đủ evidence để bắt đầu tìm dù context khác còn thiếu. Hướng dẫn model khai báo rõ cho search_needed. Hiện trường này optional và fallback về context_complete; chưa đổi fallback/schemarequired trong mốc đầu.
- missing_context/reason: nêu ngắn phần thiếu, điều bị mơ hồ và vùng nguồn cần đọc. Không tạo ba trường output mới chỉ phục vụ diễn giải.
- Phân biệt chưa giao văn bản với bị suppress ngay trong nguồn. Đọc tiếp vùng liên quan khi có thể giải quyết; không lặp chỉ để khôi phục nội dung vốn đã mất. Nếu target đủ rõ thì tìm với clues hiện có; nếu vẫn mơ hồ sau các vùng liên quan thì unresolved/defer theo contract hiện có, không đổi thành negative.

Host không regex/phân loại reason để ép model đổi decision. Giữ kiểm nguồn/hash/offset/visibility/schema/token budget và provenance. Trường hợp rejected hoặc coerced phải phân biệt proposed/effective decision.

## Kiến trúc triển khai và tương thích

Policy có version và opt-in rõ, baseline/legacy rendered prompts giữ nguyên khi không chọn policy mới. Không sửa seals/READY lịch sử. New frozen request/spec/cache phải bind instruction/policy version và inputhash. Đường thử phải dùng schema/source assessment native và host validator thật; nếu thu hẹp action catalog thì ghi rõ diagnostic restriction giống nhau ở cả hai arm, không gọi là full-agent replay.

Ghi/công bố policy version, exact model/revision/runtime pins, context/span/ref/catalog/schemahash, rendered prompt và token count. Hai arms khác duy nhất guidance policy, không khác context/selector/decoder shape/sampling/cap. Metadata bổ sung phục vụ host không được lộ reviewer label hay gold vào model.

## Kiểm thử local bắt buộc

1. Legacy parity: snapshot rendered prompts/spec khi không opt-in không đổi; positive policy reachability thực sự trong survey/resolution và source assessment tool paths, không chỉ constant tồn tại.
2. Flags: context_complete=false+sufficient_for_search=true được xử lý đúng khi ref/scope hợp lệ; false/omitted giữ fallback cũ; proposed/effective và nguyên nhân chuyển trạng thái được lưu.
3. Negative structural: badref/offset/hash/visibility, queryover448tokens và schema vi phạm vẫn rejected; policy không bypass provenance.
4. Checkpoint/render: freeze/restore/resume cùng policy/inputhash; changedpolicy không reuse request/cache cũ. Không retarget run historical.
5. Model/decoder: pinned Qwen3.8tokenizer/context/output limits và CPU XGrammar trên schema thật; full JSON escaped/unicode và các decisionbranches hợp lệ/không hợp lệ.
6. Orchestrator: dry-run0RPC, read-onlyowner preflight trướcjournal; onceeffects/uncertain noresend; savedcallcollection, invalid accounted, crossrun/receipt tamperfail; missingstore khôngauto-reset/create trong preflight.
7. Output evaluation: unknown/invalid trong denominator; schemaPASS khôngsemanticPASS; labels/rubric/candidateIDs không vào prompt.

## Đối chứng AG và budget

Tập dự kiến12packet nguồn thật,4search-ready,4context-missing,4no-source-need; có regression từ053591 và packet ngoài query case đó để giảm overfit. Reviewer assistant labels không phải goldCOLIEE, chấp nhận unresolved/alternative trước khi chạy. Không chọn theo retrievalgold, không đưa expecteddecision vào model. Nếu bằng chứng chưa đủ một nhóm, không tự bịa snippet/nhãn để đủ số; báo scope thực tế trong manifest.

Khi review packet thực tế: dùng4search-ready,4**context probes**,4no-source-need. Bốn context probes đều chấp nhận search nếu model xác định được target/phạm vi và query có căn cứ; không ép need_more_context vì thiếu tên. Một số antecedents pháp lý vốn đã visible. Có3query cases, C01/C02/C03 là các scope trong cửa sổ trích dẫn giao nhau, không tính là samples độc lập. Phép đo này kiểm tính hợp lý của decision/contextrequest, không tuyên bố có4clear-missingcontext labels. Các tình huống thực sự unresolved cần đánh giá theo rubric, không bịa thêm để cân nhóm.

Đợt1:12packet×2arms=24controller generations và1runtime inspection tối đa,0embedding/reranker/deploy/automaticretry. Baseline và treatment cùng literalpacket/context/selectors/native schema. Không thêm Sforced-search/Uunderstanding ở phép đo này. Temperature0 một lần mỗi arm để tiết kiệm, không diễn giải là statistical evidence tổng quát.

Đợt2 sau review đợt1:4sequence×2arms×tối đa2lượt tiếp theo=16additional generations tối đa, tổng40. Phải native read/assessment transitions với context thật, không inject giả bằng chứng rằng đã đọc. Chỉ xuất execution grant khi được localvalidated và nhận thấy cần kiểm; nếu chưa triển khai thì đánh dấu DEFERRED/NOT_READY, không để stub hoặc trộn budget vào đợt1.

Token budget đo từ exact rendered packets; cap output giữ1024. Prompt delta có inputtoken cost nhưng không thêm call production. Báo request/input/output/providerlatency/startup/wait/hosttime/billingunknown, kể cả invalid/retry/unknown. Không bỏ failedcalls vì không tạo permit.

## Chấm và tiêu chí nghiệm thu

Chấm decision trước khi xem retrieval: giảm suppress-onlyrefusal và citation-presentnosource; vẫn cầncontext khi target mơ hồ; không tăng search ở no-needcontrols; missing_context chỉ ra thiếu gì/ảnhhưởng/vùngđọc. Tách modelproposed, flags explicit/fallback, hosteffective, permit/unresolved cuối. Các trường hợp bất đồng nguồn giữ unresolved và không ép nhãn.

Để chấp nhận pilot: mỗi critical regression không còn quyết định sai đã xác định, không thêm false-search trong clearnegativecontrols, không có structural/provenance regressions hoặc đổi lỗi semantic thành invalid. Nếu mixedresults, báo từngpacket, không sweep prompt nhiều lần sau khi nhìn đáp án. Context requests giảm chưa tự chứng minh tốt nếu bỏ sót cầnđọc; phải chấm adequacy và resolution.

Đợt1 chỉ chứng minh hành vi trên packet; đợt2 mới kiểm việc đọc thêm tạo tiến triển. Chỉ khi có kết quả phù hợp mới đề xuất retrieval cho needs thay đổi và một run tích hợp có owner/budget mới; không tự chạy full-case hàngtrămlượt, không claimF1 hoặc modelupgrade từ packetdiagnostic.

## Mốc2 — tìm context trong query case: LÀM SAU

Chưa triển khai BM25/dense, toolcontextsearch hoặc context_query mới ở mốc1. Chỉ xem xét sau báo cáo decisionpolicy để biết phần còn thiếu do định vị hay ngữ nghĩa.

Phạm vi nếu được giao sau này: model nói rõ thông tin còn thiếu; retrieval tìm **trong toàn văn query case hiện tại**, không corpuscandidatecases. Candidate evidence không được giả thành text vốn có trong query case. Host trả nguồn/hash/spans/refs và lead-in/quotation boundaries liên quan, model quyết định đã giải quyết nhu cầu chưa. Điểm tương đồng không tự chứng minh đúng attribution.

| Tình trạng | Phương pháp cân nhắc sau |
|---|---|
| Đã biết vị trí cần mở rộng | Dùng read hiện có, mở prefix/suffix/neighbor trực tiếp, không bắt buộc retrieval. |
| Tìm citation/tên/cụm literal ở nơi khác | Literal/BM25; giữ đúng source scope. |
| Thiếu nội dung diễn đạt khác, không biết vị trí | Dense hoặc hybrid nếu lexical không đủ; đo chi phí trước. |
| Suppress trong nguồn | Có thể tìm lần xuất hiện khác còn nguyên; không bịa/khôi phục nếu văn bản không có. |

Hai phương án API để so sánh ở mốc2: context_query optional trong need_more_context (cùng action, ít calls) hoặc tool tìm query-casecontext riêng (rõ chức năng nhưng có thêm lượtcontroller). Không lấy nguyên reason/missing_context mặc định làm searchquery và không host tự suy semanticquery bằng regex. Đây sẽ là thay contract riêng, không lén thêm trong policy hiện tại.

Đánh giá mốc2 tách evidence-location recall/precision và model-resolution sau khi giao evidence. Tìm đúng đoạn mà model vẫn sai → không quy choretrieval; không tìm thấyđoạn → không quy hết modelreasoning. Dense có thể dùng vectorpassages sẵn nếu pins/encoding phù hợp, vẫn tính queryembedding+full-documentpreprocessing/index cost nếu cần mới. So read-direct/literal/BM25 trước, không mặc định chạy cảdense cho mọirequest.

## Giao việc và trạng thái

Main: kế hoạch, sourcepackets/rubric, architecture, nghiệm thu. Implementer: opt-inpolicy, nativepacketbench, tests/AGrunner. Tester_advanced: review/test độc lập, không sửa production. AG: runtime/inference/evidence collection+manualevaluation theo rubric, giám sát đầy đủ log và stop theo `docs/CM4_AG_MONITORING.md`.

Mọi gói AG mới có READY/manifest/costbudget, dry-run0RPC và ownerpreflight; owneractive phải dừng, không tự retire/clear. Kết quả triển khai/kiểm local và phạm vi thực sự READY sẽ ghi ở `reviews/cm4_source_need_decision_20261206/REPORT.md`; file kế hoạch này không thay execution grant.
