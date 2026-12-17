# R2.5 — Retrieval Root Cause Audit

**Offline audit hoàn tất; giữ B0.** Base `38ea65c61ae65edfa4af457d5f32f7e5f8ad8b10`, branch `codex/retrieval-quality`, worktree retrieval-quality. Yêu cầu là attachment “Codex — R2.5 Retrieval Root Cause Audit”; không phải implementation heuristic kế tiếp. Main điều phối implementer và tester_advanced độc lập. Chỉ thêm gói audit này và checkpoint CM4_CURRENT; không merge main/Review Quality, không sửa production/CLI/campaign/pins/model/chunk/reranker/caps, không inference/retrieval mới/deploy/R3.

## Phạm vi, reconstruction và mẫu số

Đọc AGENTS, CASE_TERMINOLOGY, CM4_CURRENT, quality overview/code plan, R2.4 plan và toàn bộ bàn giao R1/R2.1/R2.2/R2.3/R2.4. Đối chiếu các AG audits adaptive shortlist, passage preservation và quality funnel lịch sử trong checkout tài liệu main; không dùng profile/reference set mới của AG hoặc code nhánh Review Quality. Trạng thái main hiện có là `ad5f059`; không merge vào branch thí nghiệm.

| Cohort độc lập | Query case / search query | B0 pairs / hits | Gold pool → shortlist | Historical predicted gold |
|---|---:|---:|---:|---:|
| Production hoàn chỉnh | 5 / 51 | 473 / 510 | 12/12 → 7/12 | 4/12 |
| E1 hoàn chỉnh, ghép hai query case | 2 / 21 | 203 / 210 | 5/6 → 4/6 | 2/6 |
| Partial `006926`, đúng frozen audit scope | 1 / 14 | 124 / 140 | 7/7 → 3/7 | CENSORED |

**REPLAYED:** 86/86 full native observation và ordered candidate lists khớp `DualSearch.finish` reconstruction; [BASELINE_DIFF.csv](BASELINE_DIFF.csv) giữ từng query ID, event seq và ordered hit-ref checksum. Đây không chỉ kiểm tổng. Native events SQLite mở `mode=ro`, inventory chỉ làm locator và cross-check. Không dùng extracted inventory như raw oracle. Cả6354 scored passages (3847/1572/935) đối chiếu được canonical source SHA256, UTF-8 byte spans và text. Không sửa frozen snapshot hoặc byte offsets.

[GOLD_JOURNEY.csv](GOLD_JOURNEY.csv) có **282 gold×search-query rows**: Production112, E172, partial98; [ROOT_CAUSE_MATRIX.csv](ROOT_CAUSE_MATRIX.csv) có25 scope×gold rows:12/6/7. Không cộng các cohort thành một tập độc lập: E1 lặp query cases và gold của Production. Partial không là final FN, không suy final precision/recall/F1.

## Runtime thực và lớp mất candidate case

[RETRIEVAL_ARCHITECTURE.md](RETRIEVAL_ARCHITECTURE.md) ghi symbols/lines, historical PLAN/receipt và giới hạn đối chiếu code. Runtime đã có BM25 case/passage và dense passage; không phải thiếu lexical search. RRF chọn **cases** qua branch50/dual pool50, sau đó gom channel-lead passages. Scored passage pool có thể >50. Rerank sort `(-score,case_rank,hit_ref)`, chọn10 **passages** rồi dedup candidate cases; không phải Top10 unique cases.

Điểm sửa cách giải thích quan trọng: E1 `053591 → 036378` **có raw retrieval**. Query `afbeae1c7e969c0199729c4ee44d8b2c66e7a5f35bbc1d19a5af5b98b8571465` đưa source hybrid37/caseBM2516/passageBM2534 vào dual union61, nhưng gold không vào pool50. Một query khác có raw caseBM2542 rồi mất trước hybrid union. Vì thế nguyên nhân primary **D union/filter**, không phải C raw miss và không thể quy cho reranker vốn chưa chấm gold. Raw channel rows lặp từ lexical/hybrid receipts không được đếm thành nhiều independent paths.

Historical Production/E1 PLAN cùng source-bound-v5/retrieval-query-plus-attributed-source-v3, Qwen3-Reranker0.6B revision `e61197ed45024b0ed8a2d74b80b4d909f1255473`. Main không gán deployment git commit từ tên run; PLAN có code hashes, inventory git commit null. Reranker admission documents khớp source multiset86/86; actual ordered document-index/score/ref ánh xạ duy nhất73/86, **13 UNKNOWN do trùng nội dung/điểm**. Không coi khớp multiset là bằng chứng đủ về original preparation order.

## Need và search query quality

[SEARCH_QUERY_QUALITY.csv](SEARCH_QUERY_QUALITY.csv) lưu86 actual retrieval queries, source-bound rerank queries, need IDs, source refs/context và writer request IDs. Manual judgments là **AGENT_ASSESSED**, không phải gold semantic annotations chuẩn. Visible need không chứng minh Survey đã bao phủ mọi citation target; không có đủ bằng chứng gán chắc causeA. Không tạo query từ candidate gold.

Các dạng lỗi/giới hạn có evidence cụ thể:

- `024310` query đầu có retrieval query446chars nhưng actual rerank anchor92chars dừng ở “principles apply: 1.”. `016438 [9]` anchor chỉ nói Board dealt briefly; retrieval query có atrocious/appalling và psychological condition. Thiếu scorer context khác với query generation bỏ sót hoàn toàn.
- `016438 [7]` chỉ còn Tremblay-Lamer/paragraph11 và placeholders; cả retrieved input lẫn scorer input thiếu state-protection proposition. Đây là masking/input problem, không chứng minh scorer sai chỉ vì gold14.
- `053591` có outer Lagacé2008 và nested2007 authority; E1 query outer target bỏ FCJ564 và PRRA/H&C specificity. Need correctness/H&C có nhiều propositions; `[20]` có hai năm/citation targets. Topic relevance không đồng nghĩa cited-source identity.
- `038947` có “that decision does not discuss jurisdiction” nhưng retrieval query lại nhấn jurisdiction: risk attribution shift. `006926` một query thêm “General Court Martial” dù source chỉ nói Court. Query mang nguyên văn “otherwise job impossible”, “second issue”, “supports interpretation” cần surrounding context.
- Không có exact retrieval-query duplicate hoặc need-ID duplicate trong86 lượt; không đồng nghĩa không có redundancy về pháp lý, candidates hoặc passages. So sánh dùng nested `_m6_need.retrieval_query`, không nhầm `args.text`/helper query thành search query của cả hai branches.

Không chạy reformulation/retrieval mới. Mọi nhận định “query tốt hơn” chỉ là giả thuyết kiểm ở bước sau, không phải measured retrieval gain.

## Passage alignment và scorer diagnostics

[PASSAGE_ALIGNMENT.csv](PASSAGE_ALIGNMENT.csv) có468 actual documents/control rows và7 source alternatives; từng alternative giữ source ID/hash/span/excerpt + need linkage, score/rank **UNKNOWN_NOT_SCORED**. Controls gồm rank1/5/10, immediately-above-gold và nearest theo token Jaccard. Token-nearest là lexical proxy, không phải semantic nearest. [RERANKER_DIAGNOSTICS.csv](RERANKER_DIAGNOSTICS.csv) có86 query summaries +447 gold/control comparisons. Các control chưa adjudicate thủ công giữ semantic UNKNOWN, không tự gán relevance label từ score/gold.

| Gold ưu tiên | Observed best path | Diễn giải giới hạn |
|---|---|---|
| `009880` | Production50, E146; passage[2] risk/H&C distinction | Relevant nhưng exact nested2007 quote ở038147 đứng1. PrimaryF medium là ranking bottleneck, không kết luận scorer sai ngữ nghĩa. Source[3–5] diễn giải rõ legal tests hơn. |
| `036378` | Production17; E1 không được chấm | Prod[12] đúng risk/hardship; source[8] correctness không có ở need tương ứng. ProdF medium kèmE/B; E1D high do caps. |
| `026334` | Production16[9]; holding[21]48 | Scorer thấy Board narrative và query rất ngắn; source[21–22] sửa atrocious/appalling test. PrimaryE medium, secondaryB/F, không gọi narrative là holding. |
| `073772` | Production23[10] | Nêu trực tiếp prerequisite refugee finding; controls1/5/10 cũng có cùng rule. F medium; identity/discriminative relevance cần blind adjudication. |
| `097343` | Production14, chỉ header/judge/date | Query proposition bị che; header không là evidence cho state-protection rule. PrimaryE high, secondaryB/G; source[11] là alternative chưa chấm. |
| `030760` | Production5 là intro; direct[23]13. E1 direct[23]13 ở outer need,10 ở nested need | Đã vào Review qua path khác không chứng minh đúng target/evidence. Outer Lagacé2008 chứa nested2007; không lấy năm nested phủ nhận own source. |
| `031058` | Partial13 ở generic tribunal need; CDS[22]33 ở need khác | Có evidence đúng chủ đề nhưng ngoài10. ObservedG; censored, không final FN. Source[22–24] nối CDS/mixed fact-law/reasonableness. |

6354 rows có1297/522/235 passages vượt số unique cases theo từng query, tương ứng Production/E1/partial. Có1358/691/230 **unordered equal-score pairs**, và794/543/136 passages score≥.99; không phải số tied cases hoặc calibrated confidence. Margins tới rank1/5/10/cutoff và lengths ở CSV, không so raw scores giữa search queries như cùng thang calibrated. Ví dụ `073772` score .9953904 vẫn dưới cutoff .9976769; gold low rank chưa đủ xác nhận model error. Source code tokenize full document và reject vượt8192, nhưng thiếu đủ historical per-document token trace để kết luận mọi input không truncation; các trường tương ứng giữ UNKNOWN. Preview không đại diện whole scorer document.

Historical AG targeted reranker audit016438 đã có trước R2.5: exact3inputs/232passages,0.6B1/4gold,4B2/4,8B3/4;8B lại làm mất097343 và033345path trước khi lấy033345 ở path khác. Đây là **INFERRED từ báo cáo/receipts đã có**, không chạy lại và không đủ căn cứ đổi model. Historical464pairs/116788inputtokens,4B17.591s/8B30.848s scoring, USD UNKNOWN; không đưa chi phí này vào R2.5 new calls.

## Fixed diagnostic rankings, không policy tuning

[CANDIDATE_AGGREGATION.csv](CANDIDATE_AGGREGATION.csv) chứa per-SQ metrics, per-query-case union và cohort union; [AGGREGATION_GOLD_DELTA.csv](AGGREGATION_GOLD_DELTA.csv) nêu từng gain/loss@10. K ở đây chỉ là diagnostic cutoffs, runtime vẫn10. `max` và `unique_best` đồng nhất; top2/3 evidence giữ cùng ranking max nhưng thêm passages. Mean top2/3 chỉ tính case đủ2/3 passages; không bù score0 cho case thiếu, lưu eligible/insufficient coverage. Recall toàn gold vẫn thể hiện sự loại khỏi eligible set, không là production counterfactual.

| Cohort | Passage rank gold@5/10/15/20 | Unique-best/max gold@5/10/15/20 | Mean2 | Mean3 |
|---|---|---|---|---|
| Production /12 | 7 / 7 / 8 / 10 | 7 / 7 / 9 / 10 | 5 / 6 / 8 / 8 | 3 / 4 / 4 / 4 |
| E1 /6 | 3 / 4 / 4 / 4 | 3 / 4 / 4 / 4 | 3 / 3 / 3 / 3 | 1 / 1 / 1 / 1 |
| Partial /7 | 2 / 3 / 4 / 5 | 2 / 3 / 5 / 6 | 2 / 4 / 5 / 5 | 1 / 1 / 1 / 1 |

MRR = macro reciprocal rank của **gold đầu tiên mỗi search query**, không average reciprocal rank mọi gold:

| Cohort | Passage | Unique-best/max/top2/top3 | Mean2 | Mean3 |
|---|---:|---:|---:|---:|
| Production51SQ | .252159 | .252799 | .175339 | .076657 |
| E121SQ | .280086 | .281463 | .196609 | .047619 |
| Partial14SQ | .220940 | .221522 | .182823 | .071429 |

Ở10 unique candidates/search query: Production510pairs/510hits với max, top2 cùng510pairs nhưng736hits, top3 819hits; E1210pairs/210 hoặc303/323hits; partial140pairs/140 hoặc185/195hits. B0 là473/203/124pairs và510/210/140hits. **Không thêm gold@10 bằng max/dedup**; thêm supporting evidence có thể tăng Review token dù pairs giữ nguyên. Mean2 mất038147 ở cả Production/E1; partial thêm031867+077882 nhưng mất017299. Mean3 Production thêm026334 nhưng mất064454+092108+038147+033345; E1 mất064454+092108+038147; partial mất017299+034516. Đây là diagnostic eligibility/ranking effects, không approve cách bỏ evidence.

Cross-SQ RRF k60 dùng unique-case ranks, tie caseID, không raw-score calibration và **biết toàn bộ future retrieval**. Chỉ lấy một danh sách cho cả query case: gold@5/10/15/20 Production6/6/7/8 trên12, E12/3/3/3 trên6, partial2/3/3/4 trên7. Không so budget này như10passages cho mỗi search query. Runtime hiện Review xen giữa78/78 boundary; foresight cần đổi queue/permits/resume và có thể thay cả future queries. Không áp RRF vào production.

## Redundancy và chi phí lịch sử

[QUERY_REDUNDANCY.csv](QUERY_REDUNDANCY.csv) có86 per-SQ và493 pairwise rows: exact string/keyword Jaccard/need ID/candidate overlap/passage overlap/marginal pool gain/leave-one-SQ-out. Jaccard dùng exact token sets, không gọi embedding hoặc semantic classifier mới. No exact duplicates không phủ nhận gần trùng pháp lý. Marginal đo theo thứ tự lịch sử, LOO dùng toàn bộ tương lai chỉ để chẩn đoán. Một query không thêm gold vẫn có thể thêm candidate/evidence, tạo alternate path hoặc giúp Review phân biệt nguồn.

| Cohort | SQ không thêm gold pool theo prefix | SQ mà LOO mất gold pool | Known pair-open+Review USD | Phần pair USD ở SQ không thêm gold pool |
|---|---:|---:|---:|---:|
| Production | 44/51 | 3/51 | .43039824216 | .35910923864 |
| E1 | 17/21 | 1/21 | .23240791328 | .18324469504 |
| Partial | 11/14 | 1/14 | .12260702728 | .09013690688 |

[QUERY_COSTS.csv](QUERY_COSTS.csv) join exact cohort/run/query case/search query tới R2.2 historical pair ledger, giữ request IDs ở ledger nguồn, requests/attempts/retry/unknown/tokens/transport sum. Không phân bổ shared navigation tùy ý: shared USD .02128765720/.00911610888/.00521840432 tách riêng; toàn scope historical known lower bound .45168589936/.24152402216/.12782543160. Bốn retry thiếu usage (2Production+2E1) vẫn UNKNOWN, không coi là0. Modal/raw billing còn UNKNOWN. Transport sum không là wall latency hay critical path. Không xem các USD ở query không thêm gold là savings có thể thực hiện: tape và Review thay đổi khi prune, gold chỉ được evaluator đọc sau selection.

LOO pool đặc biệt: Production `009880` chỉ qua `10aaf15ba7c2f7c204f47e9b7351d300a3deba2e85fdd51842ce77a32854c75b`; `073772` qua `d051b707d113bd3fca462629d3d91442ca39aaf4b21cef590a7732298470a923`; `097343` qua `bd800520c57740c7247ce4eccecdf36dd6bb5c63635c6de0157f11200dfb5810`. E1 `009880` chỉ qua nested query `afbeae1c...`; partial `014217` chỉ qua `5f39af0b...`. Vì vậy prune theo “không ra gold shortlist” có thể mất luôn gold pool. Không tạo runtime pruning rule.

## Case profile diagnostic upper bound

[PROFILE_UTILITY.csv](PROFILE_UTILITY.csv):8fields×25scope-gold =200 rows,70fields còn hiện rõ,24query-body cues và199 distractor field records được đối chiếu. `profile_audit.py` chỉ dùng corpus/history cũ, actual rank1/5/10 nongold control cases, không dùng reference set mới. Source hashes, exact candidate field byte span/excerpt, query cue/context spans và distractor spans được kiểm. Không lấy own query header/own judge/date làm candidate target.

Case name/neutral/reporter citations phần lớn masked, không khôi phục từ gold. Court thường Federal Court ở cả gold lẫn distractors nên yếu. Date/year có thể là năm cited/nested authority hoặc administrative decision, khác own judgment date. Parties/docket chỉ có ích nếu query thực sự nhắc target, không suy từ nationalities/facts hay tên của query case. CSV giữ masked/not-established và conflict/subject risk thay vì gán negative chắc chắn.

Teitelbaum cue cho092108 có nguồn trong query body, không có matching judge trong controls đã kiểm, nhưng chưa là chứng minh unique trên cả corpus. Lagacé030760 Production có1 same-field distractor; Tremblay-Lamer097343 có2. Partial Boivin cue phù hợp077882, không phải Bédard031058. Field có trong corpus không tự có trong retrieval hit/actual model wire: pre-Review khả năng đọc header phải qua join/quyền đọc/fit; actual delivery chưa chứng minh thì UNKNOWN. Đây là upper-bound utility diagnostic, **không measured gain hoặc production identity matcher**.

## Root causes và downstream giới hạn

Mỗi scope-gold một primary cause, secondary là giả thuyết, không cộng chồng. [ROOT_CAUSE_MATRIX.csv](ROOT_CAUSE_MATRIX.csv) có evidence refs, confidence, alternative và confirmation needed. Theo taxonomy attachment: Aneed missing, Bquery weak, Craw miss, Dunion/filter, Epassage weak, Frelevant passage ranked low, Gshortlist/aggregation, HReview lacks evidence, Iwrong Review decision, Jinsufficient evidence.

- Production12gold:4TP/NONE;3F (`009880`,`036378`,`073772`, medium);2E (`026334` medium, `097343` high về input header-only);3J downstream (`064454`,`030760`,`033345`). Tám final FNs chia3F+2E+3J, không double-count secondary.
- E16gold:2TP/NONE;1F (`009880`, medium),1D (`036378`, high),2J downstream (`064454`,`030760`). Không lấy raw ranks của E1 thay cho Production hoặc ngược lại.
- Partial7gold:4observedG ngoài10 (`014217`,`031058`,`031867`,`077882`),3J có Review path; tất cả final outcome CENSORED, không gọi final TP/FN.

F ở đây xác nhận **ranking bottleneck trên passage được agent đánh giá liên quan**, chưa chứng minh relevance objective của model sai hoặc alternate passage chắc chắn sẽ sửa. Không đủ bằng chứng gán causeA hoặc loại trừ các need chưa phát hiện. D E1 là measured stage loss; không có scored value để chẩn đoán F cho gold ấy.

Downstream không được nhập nhầm thành retrieval miss: historical AG funnel report ghi `064454` nhận same-principles passage rồi cites_other/unresolved; `030760` Production chỉ thấy intro thay vì[23–24]; E1 chỉ còn nested target; `033345` unresolved với query masking. Đó là bằng chứng/giả thuyết H/I đáng điều tra, **INFERRED từ audit AG đã có**, không tự coi full source hiện đọc là actual wire đã được Review nhận. R2.5 chưa tái dựng và blind-adjudicate toàn bộ wire/exposure nên primaryJ giữ trung thực cho5 scope-gold downstream. Cần exact received/schema-passed request/excerpt và source attribution trước khi nâng H hoặc I. Không sửa verdict/gold lịch sử để làm kết quả tốt hơn.

## Bàn giao, tái lập và nghiệm thu

[OPPORTUNITY_MATRIX.csv](OPPORTUNITY_MATRIX.csv) bao phủ12hướng, potential affected counts không là measured gains và không cộng các hàng. [NEXT_EXPERIMENTS.md](NEXT_EXPERIMENTS.md) chỉ đề xuất3thí nghiệm theo ưu tiên: matched input/evidence, stage-cap raw fusion, blind target-cue/Review exposure. Không thực hiện chúng trong R2.5.

Chạy từ worktree với `.venv/Scripts/python.exe` của checkout tài liệu. Lệnh dưới chỉ đọc local artifacts; `<artifact-root>` là checkout có nguyên corpus/cache lịch sử và inventory absolute locators. Output raw phải fresh vì script từ chối ghi đè evidence pack; corpus/profile outputs trong thư mục audit là bản tái tạo, không seal vận hành.

```powershell
$py = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
$audit = 'pipeline_v2/reviews/cm4_quality_r2_5'
& $py -B "$audit/audit_data.py" --artifact-root <artifact-root> --output-dir "$audit/RESULTS/recheck"
$pack = "$audit/RESULTS/recheck/RESULTS/evidence_pack.json"
& $py -B "$audit/diagnostics.py" --pack $pack --output-dir $audit
& $py -B "$audit/semantic_audit.py" --artifact-root <artifact-root> --pack $pack
& $py -B "$audit/profile_audit.py" --root <artifact-root> --pack $pack
& $py -B "$audit/summarize.py" --pack $pack
& $py -B -m unittest discover -s "$audit/tests" -v
```

`semantic_audit.py` frozen notes khóa ordered run/query case/search query/rerank-query SHA trong SEMANTIC_LOCK; đổi tape/order bị từ chối để không gắn sai judgment. Profile có script/output riêng. Raw pack lớn và các draft được ignore; [DATA_MANIFEST.json](DATA_MANIFEST.json) lưu checksum/locator/code hashes. Chạy audit_data lại không làm CSV numeric deterministic trở thành exact walltime/hash manifest giống nhau: timing/output absolute path khác phải ghi riêng. Không dùng output làm checkpoint/campaign authorization.

Evidence labels: **MEASURED** = historical values/bytes đọc được; **REPLAYED** = tái tạo từ frozen tape, kể cả fixed ranking diagnostics; **SIMULATED** = counterfactual nếu thay selection/flow, chưa actual delivery/verdict; **AGENT_ASSESSED** = đánh giá ngữ nghĩa thủ công; **INFERRED** = suy từ bằng chứng gián tiếp/audit đã có; **UNKNOWN** = không đủ dữ liệu. CSV có thể tách raw status và semantic status. Không đổi nhãn REPLAYED/SIMULATED thành production quality PASS.

Kiểm cuối: **11/11 fixture tests R2.5 PASS**, **31/31 regression shortlist/evidence/DualSearch PASS**, independent tester xác nhận86raw baseline,6354source rows,282journeys,447scorer controls,48case-union summaries,475passage excerpts,200profile rows và cost joins. [VALIDATION.json](VALIDATION.json) lưu checks/hash/giới hạn. Regression giữ invalid-score refusal, binding, deterministic ties, Top10-before-dedup và provenance. Test protocol không chứng minh semantic citation quality.

Raw extraction draft đầu có21E1 UNKNOWN do Windows long path, không phải data missing; đã sửa local reader extended path rồi final86/86known, không xóa mẫu. Draft giữ local ignored. Final raw extraction wall86.628s/CPU28.03125s; không có isolated reliable timing tổng cho mọi draft/interactive read, ghi UNKNOWN thay vì coi free. R2.5 runtime provider/helper calls **0**, new retrieval/rerank/inference0, runtime tokens0, runtime monetary cost0; chat/agent usage không phải pipeline inference usage. Hệ thống có một lần từ chối tool approval do credits; tiếp tục sau yêu cầu người dùng và tool hoạt động lại, không bypass gate. Các agent resume checkpoint, không chạy lại inference hoặc snapshots.

**Giới hạn:** mẫu nhỏ/non-independent; frozen future queries có tính phản hồi Review;13helper ordered mappings UNKNOWN; per-document truncation và actual wire exposure chưa đầy đủ; semantic controls chưa adjudicate toàn bộ, case-profile upper bound chưa thử matcher/held-out;4retry usage và raw billing UNKNOWN. Không suy gain production/F1 hoặc approve model/pool/K mới. Commit/push branch audit và dừng sau R2.5.
