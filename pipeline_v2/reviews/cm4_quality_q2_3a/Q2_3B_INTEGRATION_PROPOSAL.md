# Q2.3b · Đề xuất tích hợp, chưa triển khai hoặc được phép vận hành

Q2.3a chỉ chứng minh contract prototype/local. Không phê duyệt production fields, format, token budget hay quyền inference. Trước Q2.3b cần đọc đánh giá độc lập AG khi được giao, quyết định eligibility từng field và kiểm các ca sai chủ thể/uncertainty/conflict. Không đọc tập đó trong đợt này.

## File dự kiến và lý do

| File production | Thay đổi dự kiến nếu được giao Q2.3b | Rủi ro cần kiểm |
|---|---|---|
| Module mới `experiments/context_manager_v2/case_profile_projection.py` | Dựng DTO allowlist; eligibility versioned; selector nguyên field; bounds, uncertainty/conflict, post-fit source binding | Leakage nested/unknown fields; xem explicit thành confirmed identity; mất opposing evidence; stale source/cache |
| `experiments/context_manager_v2/engine.py` | Hook opt-in sau Review evidence fit; dùng baseline authoritative; append rồi re-freeze; nếu thất bại bỏ profile trước bất kỳ evidence/menu nào | Window shrink, đổi grants/menu, hint bị tính là evidence; cache dùng lẫn candidate/request/revision; thay usage/admission count |
| `experiments/context_manager_v2/model_view.py` | Explicit compact-profile representation và source-role/active-candidate alias contract; không dump host; preserve existing M2b.1 blocks/aliases | Alias collision, nhầm nguồn, lộ hash/offset/version qua profile; làm hỏng expansion/receipt provenance |
| `experiments/context_manager_v2/prompt_profiles.py` | Guidance ngắn thống nhất cho observations/uncertainty; registry fingerprint/version mới, không thêm inference request hoặc mở conclude | Đổi phase/pending routing, recovery supplement thiếu guidance, sửa frozen spec cũ |
| `experiments/context_manager_v2/input_compaction.py` | Chỉ nếu explicit DTO cần adapter trong compaction; bảo toàn qua final fitting hoặc bỏ trọn section | Compact DTO bị rewrite sau validate; profile còn nhưng source binding không còn; thay baseline tool contract |
| Config/policy schema tương ứng | Cờ opt-in mặc định OFF; policy/version rõ ràng, không thay model/chunk/reranker | Tự promote PROVISIONAL; campaign cũ dùng runtime khác pins; thay default không có đánh giá |
| `experiments/context_manager_v2/generation_recovery.py` | Chỉ điểm nối nếu cần revalidate hint ở bản request/revision mới; không tái dùng serialized profile cũ | Retry/recovery/continuation mang profile candidate cũ, duplicate request hoặc thay frozen in-flight payload |

Không dự kiến sửa extractor/index/source store Q2.2b, `query_review.conclude`, pending/unresolved gates, citation semantics, evidence tools hoặc release alias legacy. Reuse `action_contract` visibility như consumer read-only; nếu cần sửa receipt/proof semantics phải tách task mới. Không sửa transport formatter/tokenizer để làm profile fit hoặc vượt frozen verifier. Không dùng canonical metadata thay literal final wire.

## Luồng tích hợp được đề xuất

1. Dựng/reuse Host Case Profile theo source hash/version/role, giữ raw evidence/internal refs ở host. Field policy chưa approved thì không gửi.
2. Fit baseline evidence/menu như hiện hành. Lấy request/revision/candidate binding, giữ payload/schema/instructions authoritative.
3. Chọn nguyên field theo need hiện hành, không dựa gold/verdict hoặc value matching. Giữ cả thông tin bác bỏ. Dedup chỉ với full source-line/value/uncertainty đủ ở model-visible evidence đã kiểm; bare inferred value không đủ để bỏ lời cảnh báo uncertainty.
4. Dựng DTO mới, query case một lần/request, current candidate case riêng. Không chia context xuyên request như thể model vẫn nhớ.
5. Fit lại, kiểm nguồn/hash/version/ref/role/request/revision và final visible semantics. Nếu profile làm baseline evidence/menu đổi hoặc vượt cap, quay về baseline, không tăng cap hoặc thêm request.
6. Freeze/admit đúng một request theo cơ chế hiện hành. Profile không tạo receipt, coverage, Source Gate, relation hoặc verdict. Retry của frozen request giữ nguyên payload; request mới re-project với snapshot mới.

Short refs chưa triển khai. Nếu thật sự cần, thiết kế allowlist/ref nhỏ riêng có source/request/revision binding, phân biệt hint cần mở với evidence đã delivery; không mặc định một hint ref thỏa điều kiện conclude. Giữ đường không profile và fallback generic không chứa metadata host.

## Những điểm chưa đủ bằng chứng

- Lịch sử 704 attempts là trước runtime hiện hành; token counterfactual không chứng minh utility hoặc số request tiết kiệm. Frozen transport fingerprint không được sửa tay để replay cho bằng được.
- Không có runtime precision/F1 mới, inference, đối chứng verdict hay dữ liệu quality độc lập trong Q2.3a.
- Prototype active-candidate-only; shared query context hiện tương đương JSON tách role, chưa có multi-candidate/request policy hoặc bằng chứng tiết kiệm query repetition giữa các request.
- Shape/model readability đánh giá bằng fixture/manual inspection, không gọi model. Format rẻ token hơn không mặc nhiên tốt hơn.
- Case_name/aliases và P0 partial là hạn chế extractor cần eligibility bảo thủ; không tự nâng P1, suy court/identity hoặc bỏ conflict để giảm token.

Nếu được giao tích hợp, yêu cầu independent tests trên actual Engine → fit → frozen spec → serialized provider body, sentinel matrix đầy đủ, source/candidate changes, M2b.1 shared text, context sát cap và restoration/frozen-state compatibility. Đánh giá model/campaign/pins/continuation vận hành chỉ do AG/người dùng theo authorization riêng. **Không triển khai Q2.3b trong đợt này.**
