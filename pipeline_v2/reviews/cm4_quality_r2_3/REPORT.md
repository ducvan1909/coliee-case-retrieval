# R2.3 — Mở rộng shortlist có giới hạn, prototype offline

**Kết luận: KHÔNG ĐẠT gate để đề xuất thử tiếp; giữ B0.** Cả hai biến thể bảo toàn seed B4a + P1, không vượt 10 hits và không mất gold B0 theo từng query case hoàn chỉnh, nhưng **không tăng gold duy nhất so với B0 trên Production hoặc E1 hoàn chỉnh**. Partial điền hết chỗ thêm được `031058.txt`; không dùng partial để vượt gate. Đây là kết quả thăm dò trên dữ liệu đã biết, không là phép đo F1 hoặc tiết kiệm live.

Nhánh `codex/retrieval-quality`, base **`33bf8dfc5a2ea0821e8811eacec63d91eae8484f`**; hướng dẫn đọc từ main **`be9ece7`**. Không merge main/Review Quality. Đã đọc AGENTS, CM4_CURRENT, CASE_TERMINOLOGY, R1/R2.1/R2.2 và hai audit AG. Chỉ thêm prototype dưới `reviews/cm4_quality_r2_3/` cùng cập nhật CM4_CURRENT. Production/B0/DualSearch/CLI/prompt/config/pins/pool/model/reranker/caps giữ nguyên. **Dừng sau R2.3, chưa R3.**

## Thiết kế cố định và dữ liệu trước Review

- Seed dùng nguyên API R2.2 `select_offline_shortlist(..., policy='b4a_p1')`; minimum 3, threshold 0.985, maximum 10, fallback B0 gốc giữ nguyên.
- `BoundScoredPool` là input riêng: full scored pool từ raw event cùng run, query case, search query và preparation binding tái dựng. Kiểm source/hash/span/open_ref, score hữu hạn đúng kiểu, sort R1, nguyên toàn ranking và Top 10 so B0, source rank và giới hạn 50 candidate case. R1 có full ranking ở host diagnostics, nhưng chỉ Top 10 hits là evidence B0; diagnostics không tự cấp quyền đưa ref ngoài Top 10 vào model.
- Chỗ trống = 10 trừ số hit seed. Duyệt từ hạng 11 theo `(-score, case_rank, hit_ref)`. Chỉ thêm candidate case chưa từng có trong B0 của chính search query; lấy đúng passage đứng cao nhất của mỗi candidate case mới. Không lấy lại candidate case B0 đã bị B4a loại.
- Hai biến thể cố định: `add_one` thêm tối đa 1 khi còn chỗ; `fill_slots` thêm tới hết chỗ hoặc hết candidate case mới hợp lệ. Không loại hit seed, không tối ưu threshold theo gold.
- `ExpansionSelection.seed` giữ nguyên toàn bộ output R2.2; `new_hits` là bản copy nguyên row đã chấm, `new_hit_source_ranks` tách riêng, không tạo preview, hit ref, rank hiển thị, receipt hoặc quyền đọc. Không gắn output prototype vào ToolResult.
- Policy chỉ dùng score/rank/ref/nguồn trước Review, không nhận cohort, gold, verdict, lịch sử TP hoặc search query tương lai. Adapter giữ cohort chỉ để evaluator phân nhóm. Label/verdict/usage không xuất hiện trong frozen selection.

B4d chỉ đọc **kết quả lịch sử đã khóa của AG**, không triển khai hay cắt bớt B4d: chọn 5–18 candidate case duy nhất theo threshold 0.995 từ full scored pool rồi P1 giữ B0 hits của case đã chọn bên cạnh passage best của case mới. Các refs, scores, spans và full-pool ranks được kiểm lại với raw pool; không đổi tên biến thể trimmed thành B4d.

## Reconstruction và selection lock

Adapter mở SQLite `mode=ro`, giữ 86 search query đúng scope cũ, so sâu B0 observation/candidates với raw events và B4a + P1 ordered candidates/refs với R2.2 đã khóa. **86 EVALUATED, 0 UNKNOWN, 0 MISMATCH**. Các tổng baseline và seed khớp chính xác. Thiếu score/ref/span/binding hoặc source DB thì adapter giữ record ở UNKNOWN và mẫu số; không bịa score/hit hay chạy retrieval. Baseline mismatch chặn kết luận so sánh.

Config/script/input hashes và selection checksum được ghi vào lock trước khi evaluator đọc gold/verdict/usage. Frozen JSON lớn chỉ lưu local `RESULTS/replay1/` (Git ignore); [SELECTION_LOCK.json](SELECTION_LOCK.json) theo dõi checksum, timings và scope. Script từ chối ghi đè frozen outputs. Đây là lock thí nghiệm offline, không là campaign manifest/pins/seal hay quyền vận hành.

- Config checksum: `25f6cd693d27b682f8c9c3b4036c6bb0fca28b3bd6faa26af69b7772e0abe138`
- Selection checksum: `a31159f7cb5e9266b42547942b0124e25cb6851433dc27aae9d5a7a193643d8d`

Binding là xác nhận của host trên preparation tái dựng; thiếu original preparation/query/documents và pre-score insertion order. Không tuyên bố tái lập toàn bộ production retrieval hay cryptographic attribution trước bind. Các score/ranks/refs trong phạm vi event đủ chứng cứ được giữ nguyên.

## Kết quả so sánh

### Production hoàn chỉnh · 5 query case

| Policy | Cặp theo search query | Hits | Candidate case duy nhất theo query case | Gold | SQ vượt 10 hits |
|---|---:|---:|---:|---:|---:|
| B0 | 473 | 510 | 348 | 7/12 | 0/51 |
| B4a + P1 | 375 | 410 | 275 | 7/12 | 0/51 |
| B4d + P1 lịch sử | 440 | 473 | 324 | 9/12 | 16/51 |
| Mở rộng tối đa 1 | 399 | 434 | 296 | 7/12 | 0/51 |
| Điền hết chỗ trống | 475 | 510 | 359 | 7/12 | 0/51 |

### E1 ghép cặp · 2 query case

| Policy | Cặp theo search query | Hits | Candidate case duy nhất theo query case | Gold | SQ vượt 10 hits |
|---|---:|---:|---:|---:|---:|
| B0 | 203 | 210 | 146 | 4/6 | 0/21 |
| B4a + P1 | 160 | 166 | 119 | 4/6 | 0/21 |
| B4d + P1 lịch sử | 238 | 245 | 160 | 4/6 | 11/21 |
| Mở rộng tối đa 1 | 167 | 173 | 125 | 4/6 | 0/21 |
| Điền hết chỗ trống | 204 | 210 | 153 | 4/6 | 0/21 |

### 006926 partial · 1 query case

| Policy | Cặp theo search query | Hits | Candidate case duy nhất theo query case | Gold | SQ vượt 10 hits |
|---|---:|---:|---:|---:|---:|
| B0 | 124 | 140 | 105 | 3/7 | 0/14 |
| B4a + P1 | 87 | 99 | 75 | 3/7 | 0/14 |
| B4d + P1 lịch sử | 95 | 108 | 83 | 3/7 | 2/14 |
| Mở rộng tối đa 1 | 95 | 107 | 82 | 3/7 | 0/14 |
| Điền hết chỗ trống | 128 | 140 | 113 | 4/7 | 0/14 |

“Cặp” là candidate case–search query được giao theo policy; cùng candidate case trong nhiều search query tạo nhiều cặp. Cột unique cộng số candidate case duy nhất **riêng từng query case**, không khử trùng ID qua query case khác. Production và E1 chồng hai query case nên giữ riêng mọi metric, không cộng thành nhóm bảy án.

| Cohort / query case | B0 unique | Seed unique | Tối đa 1 unique | Điền hết unique | Gold của điền hết |
|---|---:|---:|---:|---:|---:|
| Production_complete / 024310.txt | 27 | 10 | 14 | 24 | 2/2 |
| Production_complete / 053591.txt | 101 | 90 | 94 | 106 | 2/4 |
| Production_complete / 016438.txt | 52 | 52 | 52 | 52 | 1/4 |
| Production_complete / 038947.txt | 86 | 62 | 68 | 92 | 1/1 |
| Production_complete / 028250.txt | 82 | 61 | 68 | 85 | 1/1 |
| 006926_partial_audit / 006926.txt | 105 | 75 | 82 | 113 | 4/7 |
| E1_complete / 024310.txt | 34 | 21 | 25 | 42 | 2/2 |
| E1_complete / 053591.txt | 112 | 98 | 100 | 111 | 2/4 |

## Gold phục hồi, mất và đường search query

`GOLD_PATHS.csv` giữ từng gold × search query × policy với best ref/rank/score, case-union/rerank-pool membership, selected refs và nguyên nhân. `GOLD_SUMMARY.csv` tách gold duy nhất theo query case khỏi số paths.

- **Không có gold duy nhất bị mất** so B0 trong hai biến thể ở mọi query case. Production giữ 7/12, E1 4/6. Cả hai không thêm gold duy nhất hoàn chỉnh, nên gate không đạt dù các invariant kỹ thuật PASS.
- **Partial `006926.txt` → `031058.txt`**, chỉ `fill_slots`: search query `fb5d8a974f2ca95d175a1f7682f51eb3c033be1f27991dc7dd4205cbb441f8d3`, source rank **13**, score **0.9688562154769897**, hit ref `6f23ff6315443c49226417358632b6d088d5613b60f2b87537e02012d9408c60`. Seed có 7 chỗ trống. Hai candidate case mới đứng trước là `088553.txt` rank11 và `082264.txt` rank12; `add_one` dừng ở rank11 nên không phục hồi gold này. Gold partial tăng 3/7 → 4/7; verdict và chi phí cặp mới UNKNOWN.
- **E1 `053591.txt` → `030760.txt`**, `fill_slots` thêm một path ở search query `25584a2ff10555bb510f76903f79c1bd3999b91c072031937316002df274d221`, rank **13**, score **0.957912266254425**, ref `d24e8785af3b0bca60615cc7af22328b4d2fbea5521bad47e1a54e774aa41632`. Candidate case đã có trong B0 ở search query khác, nên **không là gold duy nhất được phục hồi**. Tổng gold paths E1 13 B0 → 12 seed → 13 fill; unique vẫn 4/6.
- **B4d lịch sử phục hồi `036378.txt`** cho Production `053591.txt` tại search query `a9f0b3e1afcf24b99ac55dffb9d01941f3524e91773296e6d9bcf6240b85f21e`, best rank **19**; seed đã đủ 10 hits, B4d P1 có 19 hits ở query này. Các path khác có rank17/61 cũng không còn chỗ; path rank69 có 4 chỗ nhưng đứng sau các candidate case mới ưu tiên hơn. Không bỏ seed để lấy chỗ.
- **B4d lịch sử phục hồi `097343.txt`** cho Production `016438.txt` tại search query `bd800520c57740c7247ce4eccecdf36dd6bb5c63635c6de0157f11200dfb5810`, best rank **14**; seed đủ 10, B4d P1 có 17 hits. Cả 6 search query của query case này không còn chỗ. Đây là cơ hội bị chặn bởi cap, không phải thất bại validation.

Các gold hoàn chỉnh chưa có trong B0 vẫn không đến Review: Production `009880.txt` (chỉ có một scored path không còn chỗ), `036378.txt` (như trên), `026334.txt` (hai scored paths không còn chỗ), `073772.txt` và `097343.txt` (mỗi án một scored path không còn chỗ). E1 `009880.txt` có một scored path không còn chỗ, còn `036378.txt` **ngoài scored pool của cả 15 search query**. Không tạo điểm cho các trường hợp ngoài pool.

Bị loại **ngay trong Top 10** là trường hợp riêng: seed bỏ paths gold `064454.txt` rank5 ở Production search query `915a8a00…`, `040685.txt` rank10 ở `1fa7db6b…`, `063754.txt` rank8 ở `0cb11352…`, và `064454.txt` rank4 ở E1 `349b74a9…`. Cả hai biến thể loại toàn bộ candidate case từng có trong B0 của cùng query nên không lấy lại những paths này, kể cả có 7 chỗ trống. Gold union vẫn giữ qua paths khác. Full IDs và refs ở CSV, không coi union không đổi là mọi B0 path đều được giữ.

## Evidence, chỗ trống và downstream

`EVIDENCE_DIFF.csv` có **172/172** dòng variant–search query giữ sâu nguyên seed, không reorder hay sửa bất kỳ field/ref nào; không cap violation. `NEW_HITS.csv` tách từng hit mới, full source rank/hash/span, source resolution và quyền đọc.

| Cohort | SQ hết chỗ | Phân bố free slots (slots:số SQ) | Chỗ trống tổng | Add-one / fill additions |
|---|---:|---|---:|---:|
| Production | 27/51 | 0:27, 1:4, 2:6, 3:1, 4:2, 5:1, 6:2, 7:8 | 100 | 24 / 100 |
| E1 | 14/21 | 0:14, 4:1, 5:1, 7:5 | 44 | 7 / 44 |
| Partial 006926 | 6/14 | 0:6, 1:1, 3:1, 4:1, 6:2, 7:3 | 41 | 8 / 41 |

`HEADROOM.csv` giữ từng query hết chỗ, kể cả B4d tìm thêm gold: 6 Production search queries có gold trong B4d nhưng ngoài B0 dù seed đã đầy, gồm các paths mới của `036378.txt` và `097343.txt`; các path còn lại là gold đã có ở query khác. Không suy từ tổng chỗ trống rằng có thể chuyển budget giữa search queries.

Mọi new hit đã chọn resolve được file nguồn local đúng SHA-256, span nằm trong raw bytes và decode UTF-8 không rỗng (theo từng variant: Production24/100, E1 7/44, partial8/41). Điều này chỉ chứng minh **nguồn resolve được**, không cấp quyền đọc. `read_authority=UNKNOWN_NOT_GRANTED`, bytes thực thấy sau fit và verdict đều UNKNOWN. Không có receipt/delivery/coverage mới. Giữ seed không chứng minh sau thay menu/navigation/fit, model vẫn thấy cùng byte hoặc đưa ra cùng kết luận.

TP lịch sử còn ít nhất một selected candidate path: **4/4 Production**, **2/2 E1**, partial 0 TP; full `PER_QUERY_CASE.csv` còn ghi các paths từng có `cites_B`. Đây là khả năng tiếp cận theo membership, không là TP mới hay bảo đảm TP cũ sẽ giữ nguyên.

## Chi phí và giới hạn

Xem [COST_LIMITS.md](COST_LIMITS.md) và `HISTORICAL_COST_PARTITION.csv`. Phân bổ request ID R2.2 giữ riêng Review, mở candidate, navigation chung, cặp loại, retry và UNKNOWN. Không suy USD cho cặp mới từ số cặp hoặc dùng chi phí một candidate case ở search query khác. Không đo latency/inference mới, F1 hay tiết kiệm live.

## Kiểm thử và tái hiện

Tester độc lập: **9/9 prototype PASS** (0.272 s), **31/31 regression PASS** (0.178 s: shortlist_policy10, shortlist_evidence13, dual_search8). Fixture kiểm cap10, ties, highest-hit-only, trùng text khác ref, loại mọi case B0, bảo toàn seed/rank/fields, no mutation, determinism, empty/short/exhausted pool, score lỗi, sai nguồn/query/binding/rank, pool50, missing data và fallback R2.2. Adapter fixture giữ UNKNOWN trong mẫu số, không đưa gold/prediction vào selection, không tạo output thay thế và chặn overwrite. Một fixture preview ban đầu sai độ dài UTF-8 đã sửa trong test; không sửa production để vượt test. Không skip trong các lệnh này; archive/cache bridge không chạy lại, các giới hạn asset cũ R1/R2 vẫn còn.

Tester còn spot-check độc lập locked JSON/CSV: 86/86 evaluated, 0 cap/seed/B0-exclusion violations, gold deltas và gate tách cohort/partial đúng, B4d lịch sử không trimmed, chi phí mới UNKNOWN. Main kiểm production/config byte-unchanged từ base, source closure không gồm prototype, AST và diff whitespace.

Replay selector: **20.710 s wall / 19.656 s CPU**. Evaluator final: **0.896 s wall / 0.891 s CPU**; lần evaluator trước sửa nhãn nguyên nhân B4d (không đổi selection/metric) 0.870/0.875 s. Không đo peak memory. Mọi lượt test/replay kể cả fixture lỗi đều 0 pipeline provider/helper requests, 0 token/cost/retry inference mới. Bốn retry lịch sử vẫn UNKNOWN như phần cost, không xóa hay gán 0.

```powershell
# cwd: worktree codex/retrieval-quality
$py = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
& $py -B -m unittest discover -s pipeline_v2/reviews/cm4_quality_r2_3/tests -v
& $py -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_shortlist_policy pipeline_v2.experiments.context_manager_v2.tests.test_shortlist_evidence pipeline_v2.experiments.context_manager_v2.tests.test_dual_search -v
& $py -B pipeline_v2/reviews/cm4_quality_r2_3/replay_adapter.py --artifact-root E:/Git/coliee-case-retrieval --output-dir pipeline_v2/reviews/cm4_quality_r2_3/RESULTS/<new-replay-directory>
& $py -B pipeline_v2/reviews/cm4_quality_r2_3/evaluate.py --artifact-root E:/Git/coliee-case-retrieval --results-dir pipeline_v2/reviews/cm4_quality_r2_3/RESULTS/<new-replay-directory>
```

Lượt thực tế dùng `RESULTS/replay1`. Cần raw event DB/audit/corpus local tại đường lịch sử; Git checkout mới không chứa các tài sản này. Frozen selection lớn được ignore, CSV/lock đủ nhỏ được commit. Không sửa snapshot/audit/report lịch sử; không inference, retrieval mới, prepare, deploy hoặc resume campaign. **Giữ B0, dừng sau R2.3.**
