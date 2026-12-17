# R2.6 — Evaluator contract trước khi nối nhãn

Base `18327772dac28fac2de27b23b2d8fc40961dd132`, tài liệu main `376df57543b5ec1f3213cf2d5eb870411d07e0f2`. Chỉ prototype offline. Main giữ evaluator; adapter/selector/freeze thuộc implementer, tester_advanced kiểm độc lập. Dữ liệu lịch sử đã được xem ở R2.5 nên đây là tập phát triển đã biết, không phải blind/held-out quality evaluation. Tham số chọn theo nguyên tắc chung và khóa trước R2.6 gold join; không tuyên bố chưa từng biết các gold lịch sử.

## Selection cố định

Branch hybrid giữ nguyên công thức/runtime output. Chỉ đổi dual fusion thành tối đa3variants: rank-RRF k20; bảo đảm10cases mỗi branch; bảo vệ5cases mỗi branch rồi agreement lexical/dense. Không grid search hoặc ngoại lệ ID. Lexical case/pass và cùng index qua hai search-query branches chỉ tính một family lexical; dense là một family khác. Đây là agreement giữa index families, không độc lập thống kê. Config, fallback/ties, code, input và ordered selections phải được khóa trong SELECTION_LOCK trước evaluator.

## Đơn vị và đối chứng

- Cùng run × query case × search query; giữ tất cả86 records. Production5cases/51SQ, E1paired2/21, partial006926/14 báo riêng, không cộng thành mẫu độc lập.
- Kiểm riêng từng stage raw channels → branch output → dual union → pool50 → ordered leads/documents. Exact order, origins, source hash/span/ref và duplicate handling quan trọng như count. Thiếu raw channel list không được suy baseline stage PASS từ việc Top10 khớp.
- Baseline B0 downstream chỉ tái hiện khi đủ actual historical scores/mapping. 13helper mappings từ R2.5 vẫn UNKNOWN trừ khi có evidence mới. Replay synthetic finish inputs không thành original preparation hoặc campaign authorization.

## Metrics sau khóa

POOL_DELTA: mỗi search query/variant và candidate case, membership/rank baseline so với variant, retained/added/displaced, số/source-family leads và exact evidence refs. DISPLACED_CASES giữ từng path ra khỏi pool, bao gồm những candidate case có historical TP, evaluator-only. GOLD_PATHS giữ từng scope-gold×search-query×variant, số paths và union theo query case, gold gains/losses tách biệt; không dùng gold/verdict để chọn.

PASSAGE_COST: số unique ordered scorer documents theo cùng case/hash/span, retained/added/removed refs, byte/char counts khi có actual source và số scores còn thiếu. Không mượn score query khác. Same text khác nguồn vẫn giữ provenance riêng. New candidate case/chưa score = UNKNOWN, không0. Token bổ sung chỉ MEASURED nếu dùng đúng pinned tokenizer có sẵn và đủ actual query/instruction/doc serialization; nếu thiếu ghi UNKNOWN, không dùng chars/4 làm token measurement. Đo local CPU/wall riêng; monetary rerank cost/latency và Review outcome mới UNKNOWN.

Khác biệt evidence của retained cases cần chỉ rõ: case_rank có thể đổi, passage source refs/origins phải giữ đúng vì branch outputs không đổi. New case passage lead chỉ lấy evidence actual raw branch có sẵn; không tạo fallback bằng retrieval mới. Nếu historical fallback không tái dựng được thì UNKNOWN, không bịa passage. Đối chiếu lost baseline Top10 refs/case paths và rủi ro TP cũ; không suy Top10/verdict/F1 mới khi còn any unscored passage.

## Gate và cách đọc

Chỉ đề xuất AG thử rerank riêng sau này khi ít nhất một complete cohort tăng unique pool gold, mọi complete query case không mất B0 pool gold, cap50 đúng và mọi gold path bị đẩy ra được giải trình. Full baseline/coverage/invariants phải PASS, không duyệt trên subset hoặc partial. Gate này chỉ là đủ điều kiện đề xuất, không authorization rerank và không promote runtime. Không đạt thì giữ B0 và dừng R2.6. Không optimize lại selector sau evaluator.

Tách MEASURED (historical bytes/ranks), REPLAYED (baseline reconstruction), SIMULATED (frozen candidate pool variants), MANUALLY_VERIFIED (review có evidence), INFERRED và UNKNOWN. Bốn historical retry thiếu usage không được coi là0 hoặc tiết kiệm. Không inference/retrieval/rerank/deploy/prepare/pins/CLI/production changes.
