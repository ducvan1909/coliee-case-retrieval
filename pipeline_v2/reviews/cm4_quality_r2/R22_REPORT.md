# R2.2 — B4a + P1, explicit offline API

Đầu vào R2.1 đã nghiệm thu và commit/push riêng **`8be3ccc14bd63b075152c6ee1d8598f87b8af54a`**, cha R1 `b7d58c0`. Chỉ bắt đầu R2.2 sau gate R2.1 **44/44 tests + 86/86 replay PASS**. Hướng dẫn main `9604695`; nhánh `codex/retrieval-quality`, không merge main hoặc Review Quality. Kiểm ngày 16/12/2026 (Asia/Saigon). **Dừng sau R2.2; không triển khai B4d/R2.3/R3.**

## Code và activation

Chỉ sửa thêm `shortlist_policy.py`, tester chỉ sửa `tests/test_shortlist_evidence.py`, Main sở hữu replay/report/CSV và `CM4_CURRENT.md`. Giữ nguyên byte prefix B0 từ R1, không sửa `DualSearch.finish`, model_view, prompt, schema, persistence, model, reranker, chunk hoặc caps.

`select_offline_shortlist(bound_baseline, *, scope, policy='b0')` mặc định trả B0. Chỉ đối số tường minh `policy='b4a_p1'` mới thử B4a + P1. Campaign không gọi API này và vẫn chỉ có B0. Không thêm CLI/config vận hành/version/pins. Metadata scope, digest, score và ref mapping được giữ ở host; không serialize wrapper vào ToolResult/prompt. Không xóa offsets hiện hành phục vụ M2b.1.

Luồng API: kiểm toàn bộ bound B0 và scope trước mọi default/fallback; thứ tự R1 `(-score, case_rank, hit_ref)`; chỉ xét 10 hits B0; giữ 3 passage đầu nếu có, tiếp tục khi score >= 0.985, dừng ở passage đầu < 0.985. Dedup candidate case theo lần xuất hiện đầu, rồi P1 lấy mọi hit của các candidate case này trong B0 gốc, kể cả hit sau điểm dừng. Giữ original ranks, không thêm passage dưới Top 10. Nếu review_limit khác 10 hoặc toàn score hợp lệ trong ranking bằng nhau, giữ chính B0 được truyền, không tự tăng/giảm K. Empty/short input hợp lệ. Mọi score sai vẫn bị từ chối, không lọc hay fallback để chữa input sai.

Tester phát hiện input bound dựng trực tiếp chứa NaN/inf làm fingerprint ném `ValueError` trước validator. R2.2 chuyển hẹp `TypeError`/`ValueError` serialization của host binding thành `HarnessError` chung, không lộ giá trị. Đây là sửa phòng vệ trên helper R2.1, không đổi signature, output hợp lệ hoặc lỗi score của runtime gốc. Không bắt lỗi bao trùm để cho phép tiếp tục.

## Replay selection — REPLAYED đối chiếu raw events và AG frozen selections

| Cohort | Search queries | B0 pairs | B4a + P1 pairs | B0 hits | P1 hits | Diff |
|---|---:|---:|---:|---:|---:|---:|
| Production complete | 51 | 473 | 375 | 510 | 410 | 0 |
| E1 paired complete | 21 | 203 | 160 | 210 | 166 | 0 |
| `006926.txt` partial, audit scope | 14 | 124 | 87 | 140 | 99 | 0 |

**86/86 search query** khớp ordered candidate case và full hit refs của AG B4a_P1. Đồng thời B0/default so toàn observation và ordered candidate case với raw event gốc, không chỉ tổng số lượng. P1 hits bằng sâu toàn bộ B0 hits của từng candidate case còn giữ: không mất score/ref/source/span/origins/preview/technical fields, không đổi thứ tự hoặc rank. Maximum **10 hits/search query**, không nâng caps. `R22_SELECTIONS.csv` chứa full ordered refs/IDs/source ranks và fingerprint từng query; summary chứa hash selection/input. Không ghi đè audit cũ hoặc R1/R2.1 artifacts.

Selection output được ghi và băm trước bước evaluator truy cập gold/verdict/evidence/cost. API chỉ nhận bound B0 và policy; không nhận gold, annotation, verdict, lịch sử TP hay future search query. Inventory audit chứa cả field evaluator nhưng không được đưa vào API. Không tối ưu lại ngưỡng trên mẫu lịch sử này.

## Gold và paths — đánh giá sau selection lock

| Cohort | Gold total | B0 shortlist gold | B4a + P1 shortlist gold |
|---|---:|---:|---:|
| Production complete | 12 | 7 | 7 |
| E1 paired complete | 6 | 4 | 4 |
| Partial `006926` | 7 | 3 | 3 |

Đây là candidate membership/coverage, **không là TP hoặc F1 mới**. `R22_PER_QUERY_CASE.csv` giữ mẫu số theo từng query case; `R22_GOLD_PATHS.csv` ghi từng đường search query có gold B0, phân biệt candidate bị loại với evidence của candidate còn giữ.

Đối chiếu riêng query case `024310.txt`:

| Cohort / candidate case | B0 paths → kept paths | B0 hits → P1 hits | Ghi nhận |
|---|---:|---:|---|
| Production / `064454.txt` | 4 → 3 | 4 → 3 | Bị loại một path; vẫn xuất hiện ở các path khác |
| Production / `092108.txt` | 4 → 4 | 5 → 5 | Giữ toàn evidence B0 của cả bốn paths |
| E1 / `064454.txt` | 5 → 4 | 6 → 5 | Bị loại một path; candidate union vẫn giữ |
| E1 / `092108.txt` | 6 → 6 | 8 → 8 | P1 giữ cả passages B0 sau cutoff |

Path `064454.txt` bị loại ở Production là `915a8a00d39b5e23cec12ee13a54f73ce0310a86a7da9e1a39547d8758d1f84b`; E1 là `349b74a952b5b1fab0af3cffe78c4b421d8dd424a6248aeac7db9437dc622422`. Chi tiết full refs, historical Turn 1 request IDs/spans/cited refs ở `R22_FOCUS.csv`. Không gọi mất cả candidate là bảo toàn passage chỉ vì union gold không đổi.

## Evidence được cấp, bytes được thấy và refs kết luận

P1 chứng minh giữ nguyên **input hits được cấp** của từng candidate case còn giữ trong từng search query. `historical_turn1_b_spans`, request ID và `historical_cited_refs` trong CSV là bằng chứng lịch sử B0 đã ghi, không là request mới của B4a + P1. `hit_ref` khác excerpt ref dùng kết luận; không thay thế hai loại ref cho nhau.

Bytes thực sự thấy sau final fitting của B4a + P1, alias mới, request bổ sung và refs model sẽ dùng để kết luận đều **UNKNOWN**: không chạy counterfactual downstream/inference, không sửa consumer để giả lập result. Tập candidate case thay đổi có thể đổi menu/navigation, thứ tự request, fit và quyết định. Không suy ra mọi TP lịch sử giữ nguyên từ việc hits giữ nguyên; audit AG về byte coverage/8500-token stepdown là mô phỏng riêng, chưa được biến thành nghiệm thu live của API này.

## Chi phí lịch sử và ước lượng

`audit_historical_costs.py` đối chiếu raw SQLite request admission/result và `openrouter_requests/*/response.json`, sau selection lock. Mỗi request thuộc đúng một bucket. Review assessment/identity gán theo candidate case/search query trong context; request mở candidate gán theo ID đã audit; các request navigation chung để riêng. `R22_PAIR_COSTS.csv` giữ từng candidate case/search query, request IDs, tokens, known cost, retry/failure/unknown và đối chiếu chi phí Review AG. Không tính trùng request mở với request Review; mở lại cùng cặp vẫn tính attempt đã trả tiền.

Known historical controller USD (không gồm Modal hoặc Phase 1):

| Bucket | Production | E1 | Partial 006926 |
|---|---:|---:|---:|
| Review của cặp giữ | 0.30327878 | 0.16970145 | 0.07945228 |
| Mở/navigation của cặp giữ | 0.04775489 | 0.02090890 | 0.01035901 |
| Review của cặp loại | 0.06677931 | 0.03613306 | 0.02823736 |
| Mở/navigation của cặp loại | 0.01258526 | 0.00566451 | 0.00455838 |
| Navigation chung, chưa phân bổ cho cặp | 0.02128766 | 0.00911611 | 0.00521840 |
| Tổng đã biết | 0.45168590 | 0.24152402 | 0.12782543 |

| Usage lịch sử trong scope | Production | E1 | Partial |
|---|---:|---:|---:|
| Logical requests / physical attempts | 1453 / 1455 | 667 / 669 | 409 / 409 |
| Retry attempts / HTTP failures | 2 / 2 | 2 / 2 | 0 / 0 |
| Request result ghi lỗi | 3 | 0 | 0 |
| Tool repair flags quan sát được | 0 | 0 | 0 |
| Attempts thiếu cost/input/output usage | 2 | 2 | 0 |
| Input tokens đã biết | 5,559,196 | 3,023,026 | 1,644,795 |
| Output tokens đã biết | 107,554 | 52,513 | 27,045 |

Bốn failed retry attempts thiếu provider usage được giữ **UNKNOWN**, không gán cost/token bằng 0. Vì vậy tổng USD trên là **known subtotal**, không là tổng chi phí đầy đủ. Không có request trong scope thiếu attempt artifact; recorded request outcomes đều có. Raw request nào không gán được vào pair/shared navigation: **0** trong scope; navigation chung vẫn chưa phân bổ cho cặp. Phase 1 ngoài phép phân bổ này; Modal USD **UNKNOWN**. Partial chỉ tính tới event cuối của request trong frozen audit trace; không lấy các thao tác sau audit hoặc search query mới. Cutoff mỗi query case ở `R22_COST_SUMMARY.json`.

Kiểm partition: **2529 logical requests / 2533 physical attempts**, 2287 request IDs gắn cặp không trùng, còn 242 navigation chung. Tổng các bucket khớp scope, hash selection không đổi. Review cost raw so AG per-pair rounded totals sai khác cực đại < 1e-7 USD (làm tròn từng cặp); input/output tokens và known total cohort khớp audit AG khi làm tròn báo cáo. `R22_COST_CHECKS.json` giữ kết quả kiểm.

So với ước lượng AG theo số cặp:

| Cohort | AG B4a_P1 simulated P2 USD | Historical kept Review + opens USD | Historical shared navigation USD |
|---|---:|---:|---:|
| Production | 0.35810 | 0.35103367 | 0.02128766 |
| E1 | 0.19036 | 0.19061034 | 0.00911611 |
| Partial | 0.08968 | 0.08981129 | 0.00521840 |

AG scale chi phí trung bình theo số cặp và cộng delta token của passage. Phân bổ R2.2 dùng chi phí từng request lịch sử, nên phản ánh cặp đắt/rẻ khác nhau và để riêng navigation chung; không phải cùng đại lượng để ép khớp. Không trừ toàn chi phí cặp loại và gọi đó là tiết kiệm. Điểm phân kỳ đầu tiên là thay shortlist sau finish của search query đầu tiên có thay đổi: menu/navigation/fit và các request tiếp theo có thể đổi. Nếu giả định giữ nguyên giá, request của cặp còn lại và toàn navigation chung, chỉ có thể cộng các subtotal lịch sử để minh họa; chưa là dự báo counterfactual. Toàn bộ giá trị là chi phí lịch sử hoặc mô phỏng; **không phải tiết kiệm live**.

## Kiểm thử, giới hạn và lệnh tái hiện

Tester độc lập final **49/49 PASS** trong **5.800 s**, không skip: evidence 13, baseline policy 10, DualSearch 8, navigation 2, query review acceptance 16. Gồm threshold boundary, minimum3, Top10cap, P1 restoration, duplicates, equal-score/custom-K fallback, unknown policy, no invalid-score/scope/binding bypass, determinism, immutability, JSON host restore và fixture resume downstream. Sáu negative subtests NaN/±inf × B0/B4a ban đầu lỗi serializer; implementer sửa hẹp, final full suite PASS. Không helper/reranker/retrieval thật. CPU/memory unittest chưa đo; không claim từ protocol PASS sang semantic quality.

Replay final code: **9.795 s wall / 9.594 s CPU**, 86/86 PASS; lần đầu trước phòng vệ serializer cũng PASS (9.923 s / 8.453 s). Audit cost **87.600 s wall / 42.828 s CPU**; không đo peak memory. Tổng `transport_ms_sum` trong cost CSV là tổng transport từng attempt lịch sử, không phải wall time pipeline. Verify-only partition PASS, không đọc lại ledger toàn bộ. AST scripts/module và diff whitespace PASS.

Archive/cache bridge: R2.1 đã chạy 2 closure tests PASS, cache bridge skip vì `Actual sealed legacy artifacts unavailable`; full archive còn lỗi asset `cache/gw3/plan.json` thiếu đã xác định từ R1. R2.2 không thay import dependencies/source closure helper, không tạo cache hoặc sửa fixture để vượt gate. Không full-repo suite.

```powershell
# cwd: worktree codex/retrieval-quality
$py = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
& $py -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_shortlist_evidence pipeline_v2.experiments.context_manager_v2.tests.test_shortlist_policy pipeline_v2.experiments.context_manager_v2.tests.test_dual_search pipeline_v2.experiments.context_manager_v2.tests.test_candidate_navigation pipeline_v2.experiments.context_manager_v2.tests.test_query_review_acceptance -v
& $py -B pipeline_v2/reviews/cm4_quality_r2/replay_b4a_p1.py --artifact-root E:/Git/coliee-case-retrieval
& $py -B pipeline_v2/reviews/cm4_quality_r2/audit_historical_costs.py --artifact-root E:/Git/coliee-case-retrieval
# Tái kiểm partition đã có, không quét raw artifacts lại:
& $py -B pipeline_v2/reviews/cm4_quality_r2/audit_historical_costs.py --artifact-root E:/Git/coliee-case-retrieval --verify-only
```

API fixture/local, không dùng để chạy campaign:

```python
baseline = select_baseline_shortlist(scored_passages, review_limit=10)
scope = ShortlistScope(run_id, query_case_id, search_query_id, preparation_binding)
bound = bind_baseline_shortlist(baseline, scope=scope, review_limit=10)
unchanged = select_offline_shortlist(bound, scope=scope)  # B0
experimental = select_offline_shortlist(bound, scope=scope, policy='b4a_p1')
```

Raw DB/audit inventories gốc phải tồn tại ở đường dẫn historical, không có trong checkout Git mới. Thiếu original preparation, pre-score insertion order và raw source reader ở host API: chỉ kiểm reconstructed finish/structural binding, không chứng minh nguồn trước bind. Không đưa ledger/corpus lớn vào Git. 0 provider/helper requests, 0 token/cost mới kể cả các lượt test lỗi/retry local; không xóa usage/cost lịch sử. Không prepare, migrate/resume campaign thật, deploy hoặc inference. Module source digest đổi không cấp quyền sửa pins cũ. R3 cần authorization/thiết kế version và resume riêng.
