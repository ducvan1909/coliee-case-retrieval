# R2.4 — Ngân sách passage theo query case, prototype offline

**Kỹ thuật PASS; quality gate KHÔNG ĐẠT, giữ B0.** Cả ba policy ở cả hai chế độ đều không tăng gold duy nhất trên nhóm hoàn chỉnh. Sáu mode bảo toàn toàn bộ seed B4a + P1 và không vượt ngân sách riêng từng query case; sequential giữ budget ở mọi prefix. Foresight cũng không đạt gate, và vốn cần kiến trúc khác. Tradeoff riêng làm mất một gold duy nhất E1, không được dùng qua gate. Không suy kết quả âm này thành chứng minh mọi thuật toán phân bổ đều thất bại.

Base **`4e028aac044b165265a60fce83df80d440f285df`**, nhánh `codex/retrieval-quality`, tài liệu đọc từ main **`ad5f059`**. Không merge main/Review Quality; không chờ AG. Chỉ thêm prototype dưới `reviews/cm4_quality_r2_4/` và cập nhật CM4_CURRENT. Production/B0/DualSearch/CLI/prompt/config/pins/pool/model/reranker/cap runtime không đổi. **Dừng sau R2.4; chưa R3.**

## Audit trước khi chốt policy

[FLOW_AUDIT.md](FLOW_AUDIT.md), `FLOW_TRACE.csv`, `FLOW_CASES.csv`: raw 86 search query xác nhận cả8 hồ sơ chỉ có1 lượt bắt đầu trước Review đầu;78/78 boundary query kế tiếp có Review xen giữa. Code `engine._verify_search_permit` chặn retrieval tiếp khi query còn active. Điểm lượt tương lai chưa có; số lượt/thứ tự tương lai không được runtime contract bảo đảm. Resume hiện hành tái dựng query/hits/delivery qua receipt và RuntimeSnapshot; checkpoint R2.4 chỉ là mô phỏng ngân sách.

Foresight phải thu thập/chờ đủ điểm rồi mới Review, cần đổi queue/permits/luồng và có thể làm chính future search queries thay đổi. Delay counterfactual tính bằng giây UNKNOWN; phải chờ thêm3–14 kết quả sau boundary hiện hành bắt đầu Review. Không lấy event seq làm giây hay dùng lợi ích foresight duyệt sequential. Replay ở đây cố định các search queries/scores lịch sử, chưa chứng minh tape tương lai giữ nguyên khi selection đổi.

## Thiết kế cố định, input isolation và khóa

[DESIGN.md](DESIGN.md) ghi công thức, tie-break, stopping và cap trước khi evaluator đọc nhãn:

- Seed = B4a + P1 nguyên API R2.2, giữ full rows/ref/span/order. Candidate case B0 bị seed loại được phục hồi **nguyên nhóm B0** theo P1, giá bằng số hit; ngoài B0 lấy best single scored hit, ghi source rank/binding và quyền đọc UNKNOWN, không gọi là P1.
- R2.4a dùng demand sát threshold0.985 đã chuẩn hóa trong từng search query; b giữ quota a và ưu tiên case chưa được cấp; c thêm concentration nội query và proximity trong thứ tự nhóm. Không mặc định raw scores giữa queries hiệu chuẩn, không dùng gold/verdict/usage/cohort/ID cụ thể để chọn.
- Sequential step chỉ dùng current B0 + bank cũ, quota floor(available*W/(1+W)), không biết số lượt/score/selection/số dư tương lai, không recall hit đã cấp. Foresight reserve mọi seed rồi phân bổ toàn budget theo W/(1+added_hit_cost); dùng future seeds/points chỉ trong mode này.
- Cap **thử nghiệm**20 hits/search query dùng để đo phân bổ; cap runtime vẫn10. Không vay giữa run × query case hoặc cohort. Budget tính cả hit lặp giữa search queries, không tính bằng số candidate case unique.
- Guard input từ chối dictionary keys hậu Review/nhãn/usage, kể cả metadata lồng; literal source text chứa từ “gold” vẫn giữ nguyên. Adapter chuyển dữ liệu nhiễm thành UNKNOWN, không serialize nhãn hoặc tạo fake fallback/bank. Không phát hiện leakage thực trên raw86; guard được thêm qua fixture trước chấm R2.4.

`SELECTION_LOCK.json` lưu config/code/input/selection checksum. Frozen JSON lớn local `RESULTS/replay2/` được ignore, không ghi đè replay1/artifact cũ. Config checksum `90a7a2de37e2d963a63356a7f560edbc8f8e476426f2ae45d2291726fc53fc8f`; selection checksum `8065173a7fddf5e4b1eb22f41ae2cc4b56f3b47b2a748aa568b72b014a8a5181`. Lock cuối dùng đúng code hash tester đã kiểm; selection checksum trước/sau input guard **giống nhau**, công thức không đổi. Input/query bindings là host attestations tái dựng, không là preparation gốc, quyền đọc hoặc authorization resume campaign.

Comparator B0/B4a + P1/hai biến thể R2.3/B4d lịch sử **khớp bit-for-bit toàn frozen R2.3 selection**, không chỉ tổng: checksum `a31159f7cb5e9266b42547942b0124e25cb6851433dc27aae9d5a7a193643d8d`.86 EVALUATED,0 UNKNOWN,0 MISMATCH. B4d giữ nguyên lịch sử kể cả vượt10 và E1 vượt tổng budget; không cắt bớt rồi gọi là B4d gốc. Khi thiếu evidence, adapter giữ UNKNOWN theo case và mẫu số; evaluator không bù điểm, không duyệt gate bằng phần thiếu.

## So sánh riêng từng cohort

### Production hoàn chỉnh · 5 query case

| Policy | Hits / budget B0 | Cặp | Candidate case unique theo query case | Gold | SQ >10 hits |
|---|---:|---:|---:|---:|---:|
| B0 | 510/510 | 473 | 348 | 7/12 | 0/51 |
| B4a + P1 | 410/510 | 375 | 275 | 7/12 | 0/51 |
| R2.3 tối đa 1 | 434/510 | 399 | 296 | 7/12 | 0/51 |
| R2.3 điền hết | 510/510 | 475 | 359 | 7/12 | 0/51 |
| B4d + P1 lịch sử | 473/510 | 440 | 324 | 9/12 | 16/51 |
| R2.4a tuần tự | 506/510 | 469 | 347 | 7/12 | 0/51 |
| R2.4b tuần tự | 506/510 | 469 | 363 | 7/12 | 0/51 |
| R2.4c tuần tự | 506/510 | 469 | 363 | 7/12 | 0/51 |
| R2.4a foresight | 510/510 | 473 | 342 | 7/12 | 26/51 |
| R2.4b foresight | 510/510 | 473 | 373 | 7/12 | 26/51 |
| R2.4c foresight | 510/510 | 473 | 373 | 7/12 | 26/51 |
| Tradeoff riêng | 410/510 | 375 | 272 | 7/12 | 0/51 |

### E1 ghép cặp · 2 query case

| Policy | Hits / budget B0 | Cặp | Candidate case unique theo query case | Gold | SQ >10 hits |
|---|---:|---:|---:|---:|---:|
| B0 | 210/210 | 203 | 146 | 4/6 | 0/21 |
| B4a + P1 | 166/210 | 160 | 119 | 4/6 | 0/21 |
| R2.3 tối đa 1 | 173/210 | 167 | 125 | 4/6 | 0/21 |
| R2.3 điền hết | 210/210 | 204 | 153 | 4/6 | 0/21 |
| B4d + P1 lịch sử | 245/210 | 238 | 160 | 4/6 | 11/21 |
| R2.4a tuần tự | 208/210 | 201 | 145 | 4/6 | 0/21 |
| R2.4b tuần tự | 208/210 | 201 | 156 | 4/6 | 0/21 |
| R2.4c tuần tự | 208/210 | 201 | 156 | 4/6 | 0/21 |
| R2.4a foresight | 210/210 | 203 | 144 | 4/6 | 14/21 |
| R2.4b foresight | 210/210 | 204 | 163 | 4/6 | 14/21 |
| R2.4c foresight | 210/210 | 204 | 163 | 4/6 | 14/21 |
| Tradeoff riêng | 165/210 | 160 | 120 | 3/6 | 0/21 |

### 006926 partial · audit 14 search query

| Policy | Hits / budget B0 | Cặp | Candidate case unique theo query case | Gold | SQ >10 hits |
|---|---:|---:|---:|---:|---:|
| B0 | 140/140 | 124 | 105 | 3/7 | 0/14 |
| B4a + P1 | 99/140 | 87 | 75 | 3/7 | 0/14 |
| R2.3 tối đa 1 | 107/140 | 95 | 82 | 3/7 | 0/14 |
| R2.3 điền hết | 140/140 | 128 | 113 | 4/7 | 0/14 |
| B4d + P1 lịch sử | 108/140 | 95 | 83 | 3/7 | 2/14 |
| R2.4a tuần tự | 139/140 | 123 | 105 | 3/7 | 0/14 |
| R2.4b tuần tự | 139/140 | 125 | 110 | 3/7 | 0/14 |
| R2.4c tuần tự | 139/140 | 125 | 110 | 3/7 | 0/14 |
| R2.4a foresight | 140/140 | 126 | 111 | 3/7 | 7/14 |
| R2.4b foresight | 140/140 | 126 | 114 | 3/7 | 7/14 |
| R2.4c foresight | 140/140 | 127 | 115 | 3/7 | 7/14 |
| Tradeoff riêng | 98/140 | 87 | 76 | 3/7 | 0/14 |

“Cặp” = candidate case–search query; “unique” cộng số candidate case duy nhất **riêng mỗi query case**, không gộp candidate ID giữa án. Production và E1 chồng query case nên không cộng quality thành một nhóm. `POLICY_COMPARISON.csv`/`PER_QUERY_CASE.csv` giữ mẫu số rõ search query, budget, hits, cặp, unique, gold, TP path và >10; các con số chỉ là membership offline, không là TP/F1 mới.

## Ngân sách từng query case và prefix

| Cohort / query case | B0 budget | Tuần tự a / b / c hits | Foresight a / b / c hits |
|---|---:|---:|---:|
| Production_complete / 024310.txt | 40 | 39 / 39 / 39 | 40 / 40 / 40 |
| Production_complete / 053591.txt | 130 | 129 / 129 / 129 | 130 / 130 / 130 |
| Production_complete / 016438.txt | 60 | 60 / 60 / 60 | 60 / 60 / 60 |
| Production_complete / 038947.txt | 150 | 149 / 149 / 149 | 150 / 150 / 150 |
| Production_complete / 028250.txt | 130 | 129 / 129 / 129 | 130 / 130 / 130 |
| 006926_partial_audit / 006926.txt | 140 | 139 / 139 / 139 | 140 / 140 / 140 |
| E1_complete / 024310.txt | 60 | 59 / 59 / 59 | 60 / 60 / 60 |
| E1_complete / 053591.txt | 150 | 149 / 149 / 149 | 150 / 150 / 150 |

`BUDGET_TRACE.csv` có516 dòng mode–search query: B0 credit, seed, quota/demand/concentration, bank trước/sau, nhóm restore/new, cumulative B0/spent và checkpoint hash. Kiểm prefix theo event_seq thực trong từng case, độc lập thứ tự container JSON. **0 sequential prefix vượt budget**; không vay chéo case/cohort. Mọi final budget của sáu mode <=B0 riêng từng case.

Quan sát tuần tự: không có lượt>10; tổng506/208/139 để dư4/2/1 hit theo cohort. Với công thức quota đã khóa, bank ở các case không bão hòa thường giữ1, nên chưa tạo chuyển ngân sách đủ lớn để cấp>10 trên tape này. R2.4a tuần tự chủ yếu phục hồi nhóm B0, **0 cặp ngoài B0**; b/c đổi độ đa dạng theo novelty nhưng không tăng gold. Không gọi đây là bằng chứng đã phân bổ lại hiệu quả.

Foresight dùng hết510/210/140, có26/51 Production,14/21 E1,7/14 partial lượt>10; cực đại14/15/14. Các prefix có spent>B0 prefix (16/11/9 boundary mỗi biến thể theo cohort) cho thấy vay từ tương lai, được phép trong mô phỏng toàn điểm nhưng không hợp lệ ở sequential. Không thay cap runtime để chạy các outputs này.

## Gold và paths cần giải thích

`GOLD_PATHS.csv` giữ từng gold × search query × policy, full refs B0/seed/selected, refs mất, best score/rank, pool membership và historical TP. `GOLD_SUMMARY.csv` tách unique recovery/loss khỏi path/ref loss.

- **`036378.txt`, Production query case053591:** điểm tốt nhất của path B4d phục hồi tại search query `a9f0b3e1afcf24b99ac55dffb9d01941f3524e91773296e6d9bcf6240b85f21e` là rank19. Sequential cả a/b/c: seed10, bank1 nhưng quota0, không thêm. Foresight a/b cấp2 hits ranks11/12; c cấp2 hits ranks54/51 do proximity/novelty đã chốt, không lấy gold rank19. Các paths rank17/61/69 cũng không được phân bổ đủ/phù hợp thứ tự policy. Đây là kết quả của heuristic, không là thiếu điểm. Không tune sau khi thấy gold; ưu tiên gần threshold của c có thể bỏ điểm cao hơn và chưa chứng minh phù hợp quality.
- **`097343.txt`, Production query case016438:** chỉ có scored path `bd800520c57740c7247ce4eccecdf36dd6bb5c63635c6de0157f11200dfb5810`, best rank14.6/6 seed đủ10, tổng60=B0, không có surplus ở cả case, nên cả hai mode mọi variant không thể thêm mà vẫn bảo toàn seed. B4d lịch sử tiếp cận được nhưng không bảo toàn cùng seed/cap từng lượt, không là chứng cứ vượt gate của sáu mode.
- **`031058.txt`, partial006926:** R2.3 fill từng phục hồi ở search query `fb5d8a974f2ca95d175a1f7682f51eb3c033be1f27991dc7dd4205cbb441f8d3`, rank13, score0.9688562154769897. R2.4 không phục hồi: sequential a dùng quota7 trả các nhóm B0 ranks4–10; b/c dùng6 nhóm B0 ranks4–9 + new rank11. Foresight cả ba chỉ cấp4 nhóm B0 ranks4–7 ở query này. Các paths rank27/33 cũng chưa tới. Partial vì vậy3/7, không còn gain4/7 của R2.3fill; đây là mất cơ hội so prototype khác, không mất gold B0.
- **E1 ngoài pool:** `036378.txt` vắng scored pool cả15 search query của053591; budget/novelty không chế điểm hay ref. `009880.txt` có scored path nhưng không được các policy chọn. Không suy đã xử lý outside-pool chỉ vì tăng số candidate case unique.

Sáu mode không mất unique gold B0 ở bất kỳ case hoàn chỉnh: Production7/12, E1 4/6, partial3/7. Nhưng **b/c mất gold paths/ref dù union giữ nguyên**: Production3 refs của064454/040685/063754; E1 một ref của064454. Foresight a còn mất2 Production refs (040685/063754), E1 không mất; sequential a phục hồi mọi gold B0 ref trong scope. `EVIDENCE_DIFF.csv` ghi mọi ref B0 mất chứ không chỉ unique cases. Giữ seed không đồng nghĩa giữ toàn bộ B0, càng không chứng minh byte sau fit.

TP lịch sử còn selected paths:4/4 Production,2/2 E1; các cite paths tương ứng5 và2 vẫn tiếp cận được. Verdict/TP/F1 sau thay selection chưa biết, không đánh đồng khả năng tiếp cận với chất lượng cuối.

## Mọi lượt đầy và phép đo tradeoff riêng

Query case016438 có6/6 lượt đầy, tổng seed60 và B0budget60; cả sáu mode giữ60hits/58cặp/1 trên4gold. Tradeoff riêng thay6 nhóm một-hit bằng6 nhóm mới, vẫn60hits/58cặp/1 trên4gold nhưng **mất6 seed refs**; tổng hits bằng nhau không là không swap hay không mất evidence. Các ref bị bỏ ở đây không phải gold/TP lịch sử, không giúp thu hồi097343.

Tradeoff toàn scope chỉ áp dụng search query seed=B0=10, trước-delivery giả định; không sửa checkpoint, không recall output sequential đã giao và luôn `eligible_positive_gate=false`. Production bỏ27 seed refs; E1 bỏ15 refs; partial bỏ7 refs. `REMOVED_REFS.csv` ghi từng ref/candidate/source span/rank và nhãn evaluator sau lock.

- E1 query case053591 mất **gold030760.txt** duy nhất ở search query `afbeae1c7e969c0199729c4ee44d8b2c66e7a5f35bbc1d19a5af5b98b8571465`, ref `d24e8785af3b0bca60615cc7af22328b4d2fbea5521bad47e1a54e774aa41632`, rank10, span[9686,10137]. Không còn selected path khác cho case này: E1 giảm4/6→3/6. Đây là FN baseline lịch sử, không thể bỏ qua vì không làm mất TP cũ.
- Partial006926 bỏ cả nhóm2refs của gold021974 ở query `336484c3d6fdedc5e6883557616d75c44e8db843615fd2854ff3cf846dc199bb`, refs `4f6dcbbc041452e5688acc719ee0a1ad4a50cd77f6435de3b6c75cb4c44023a0` và `5fc0814c626882cb5c050bd2b67d9a735c2a0de83c68a7341346f38e10bbb42a`, ranks9/10. Union vẫn3/7 nhờ paths khác; lost evidence không biến mất khỏi báo cáo.

Tradeoff không thêm unique gold, mất seed và làm mất gold E1; không trộn vào gate bảo toàn P1.

## Chi phí, quyền đọc và giới hạn

[COST_LIMITS.md](COST_LIMITS.md), `HISTORICAL_COST_PARTITION.csv`: giữ riêng Review/open navigation của cặp B0 giữ/loại, shared navigation, cặp ngoài B0 với cost UNKNOWN. Không nhân số cặp với phí trung bình hoặc mượn phí từ query khác. Bốn retry lịch sử thiếu usage vẫn UNKNOWN; không tính trùng các policy như lượt chạy mới.

`ADDED_HITS.csv` có source rank/group binding cho từng hit; nguồn file/hash/span resolve được trong mọi hit đã kiểm. `RESTORED_B0` chỉ mô tả ref từng thuộc B0 lịch sử; không cấp delivery/receipt cho request mới. Ngoài B0 ghi read permission UNKNOWN; cột current_request_read_authority cho mọi bổ sung là UNKNOWN_NOT_GRANTED. Bytes sau fit, alias, verdict, chi phí và latency counterfactual vẫn UNKNOWN. Output>10 mô phỏng không được gửi model/runtime hiện hành.

## Kiểm thử và tái hiện

Tester độc lập final **42/42 PASS** trong **1.570s**:11 prototype (10 policy +1 adapter) và31 regression (shortlist_policy10, shortlist_evidence13, dual_search8). Kiểm công thức tính riêng, quota/bank/prefix, đổi suffix không đổi prefix, JSON checkpoint/resume, tamper kể cả rehash sai balance, run/case/variant isolation, nhóm7-hit không vừa quota không bị cắt, zero/empty/full/equal/invalid scores, ties, determinism/no mutation, tradeoff riêng, nested label guard và UNKNOWN adapter giữ mẫu số. Không skip. Không run lại archive/cachebridge có asset thiếu đã biết từ R1/R2; không full-repo suite.

Main kiểm toàn production/config byte-identical với4e028aa, prototype ngoài runtime source closure, AST và diff whitespace. Tester spot-check read-only evaluator/lock/CSV: quality tách run/query case/cohort, prefix thực, tradeoff tách gate, lost refs và cost reconciliation. Không đổi formula sau chấm.

Flow audit60.556s wall/30.438s CPU. Replay cuối106.217/105.625s (đã gồm comparator18.633/18.578s, không cộng lặp). Replay trước guard103.729/102.562s, selection hash giống cuối. Evaluator final 1.730s wall/1.719s CPU; các rerun evaluator chỉ sửa tên mẫu số, thứ tự audit prefix và metadata seed-coverage của comparator, không đổi selection. Một lệnh đọc adhoc ban đầu dùng Windows default encoding bị lỗi, sửa thành UTF-8; không ghi artifact hay gọi provider. Peak memory chưa đo. Tất cả lượt local kể cả test lỗi/đọc lỗi đều0 pipeline provider/helper requests,0 inference tokens/cost mới.

```powershell
# cwd: worktree codex/retrieval-quality
$py = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
& $py -B -m unittest discover -s pipeline_v2/reviews/cm4_quality_r2_4/tests -v
& $py -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_shortlist_policy pipeline_v2.experiments.context_manager_v2.tests.test_shortlist_evidence pipeline_v2.experiments.context_manager_v2.tests.test_dual_search -v
& $py -B pipeline_v2/reviews/cm4_quality_r2_4/flow_audit.py --artifact-root E:/Git/coliee-case-retrieval
& $py -B pipeline_v2/reviews/cm4_quality_r2_4/replay_adapter.py --artifact-root E:/Git/coliee-case-retrieval --output-dir "pipeline_v2/reviews/cm4_quality_r2_4/RESULTS/<new-replay-directory>"
& $py -B pipeline_v2/reviews/cm4_quality_r2_4/evaluate.py --artifact-root E:/Git/coliee-case-retrieval --results-dir "pipeline_v2/reviews/cm4_quality_r2_4/RESULTS/<new-replay-directory>"
```

Lượt cuối thực tế dùng `RESULTS/replay2`. Cần raw DB/audit/corpus local tại đường lịch sử; Git mới không có tài sản lớn này. Lệnh prototype từ chối overwrite frozen outputs. Không sửa snapshot/report lịch sử, không inference/retrieval mới/prepare/deploy/resume/campaign hoặc pins. **Giữ B0, dừng sau R2.4, chưa R3.**
