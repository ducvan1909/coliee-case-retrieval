# R2.5 — Kết luận

**Giữ B0; dừng phát triển heuristic ngân sách trong đợt này.** Audit offline tái hiện86/86 search queries, đúng full observation/order refs: Production473pairs/510hits, E1203/210, partial124/140. Gold pool→shortlist12/12→7/12,5/6→4/6,7/7→3/7. Partial censored, không final FN/F1. Không sửa runtime hay gọi inference/retrieval.

Ba kết luận chính:

1. **Không chỉ là scorer.** E1 `036378` có raw retrieval nhưng bị cap union/pool loại. `097343` chỉ có header ở need bị masking; `026334` lấy Board narrative tốt hơn holding. `073772` có relevant passage rank23: ranking bottleneck có evidence nhưng chưa chứng minh objective/score sai.
2. **Candidate và evidence là hai lớp.** Unique-best/max@10 không thêm gold hoàn chỉnh; top2/3 tăng evidence hits, mean2/3 mất gold/coverage. `030760` có outer/nested attribution khác nhau; case đã vào Review không chứng minh đúng evidence được nhận. Ba Production và hai E1 gold tới Review nhưng thiếu đủ wire adjudication nên giữ primaryJ, không ép H/I.
3. **Chưa có rule prune hoặc identity đáng promote.** Không exact query duplicates, nhưng44/51 Production và17/21E1 queries không thêm pool gold theo prefix. LOO vẫn chỉ ra paths không thay thế được. Profile200rows có70visiblefields/24bodycues và distractor controls; shared judge/court/year không chứng minh source identity.

[Báo cáo](REPORT.md), [kiến trúc](RETRIEVAL_ARCHITECTURE.md), [root causes](ROOT_CAUSE_MATRIX.csv), [opportunities](OPPORTUNITY_MATRIX.csv), [ba đề xuất tiếp theo](NEXT_EXPERIMENTS.md). Counts “potential” không là measured gain. B0/CLI/pins/model/chunk/reranker/K giữ nguyên; không triển khai đề xuất hoặc R3.

Kiểm độc lập:11fixture +31regression PASS;6354source passages,282gold journeys và per-query baseline verified. Giới hạn:13helper ordered mappings UNKNOWN, semantic controls chưa adjudicate hết, actual wire/truncation thiếu và4historicalretry usage UNKNOWN. Xem [VALIDATION.json](VALIDATION.json); không coi protocol PASS là semantic quality PASS.
