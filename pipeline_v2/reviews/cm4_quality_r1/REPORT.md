# R1 — Retrieval Quality Baseline Reconstruction và Shortlist Policy Interface

Ngày kiểm: 16/12/2026 (Asia/Saigon). **LOCAL ACCEPTED trong phạm vi fixture và reconstructed finish replay**; chưa có đối chứng live của toàn runtime. Nhánh `codex/retrieval-quality`, base cố định `f9c1ce48657b69310db10ee5475dcdac61e7fac2`; tài liệu giao việc đọc tại main `fb9ce12`. Không merge main hoặc lấy code Review Quality. **Dừng sau R1.**

## Thay đổi

- `shortlist_policy.py`: hàm thuần `select_baseline_shortlist(scored_passages, *, review_limit)` chỉ nhận passages đã được runtime kiểm score trong cùng search query. Trả `ranked_passages`, `hits`, `candidate_case_ids` và `evidence_hit_refs_by_candidate`. Candidate Selection và Passage Evidence Selection có đầu ra riêng, cùng truy nguyên tới scored passage; chưa có adaptive policy hoặc cơ chế cấp thêm evidence.
- `dual_search.py`: chỉ nối policy vào materialize hits/candidates của `finish`. Validation preparation binding/version/limits và scores giữ nguyên vị trí trước policy. Giữ exact numeric types và finite-score rejection; không fallback cho input lỗi.
- `tests/test_shortlist_policy.py`: đối chứng độc lập với source Git base và fixture. Main thêm script replay, diff theo từng search query và summary nhỏ trong thư mục này; cập nhật `CM4_CURRENT.md` trên nhánh thử.

Không đổi K=10, pool=50, giá trị khởi tạo được truyền, model, reranker, chunk, caps, schema, version preparation hay CLI. Không lưu metadata policy vào ToolResult/checkpoint. Policy copy dữ liệu đầu vào; `finish` vẫn copy preparation. Việc này thêm một bản copy passage trong bộ nhớ; chưa benchmark throughput live và không tuyên bố tiết kiệm CPU.

## Trace contract và nguồn dữ liệu

| Bước | Trường/logic có sẵn | R1 và giới hạn bằng chứng |
|---|---|---|
| prepare | canonical source/hash/span → branches → RRF `case_order` → `pool_limit` → passage leads/documents | Code không đổi; fixture kiểm source-bound query, provenance, fusion/dedup, fallback/missing và counters |
| preparation binding | `cm4-dual-prepared-v1`, fingerprint toàn preparation, review/pool limits | Validation/exception precedence giữ nguyên; fixture kiểm tamper và rebind |
| score → ranking | exact int/float finite; `(-score, case_rank, hit_ref)` | Không ép kiểu, không loại âm thầm score lỗi; ties giữ nguyên sort ổn định |
| passage evidence | slice `review_limit` passages, rank từ 1, preview/open_ref/hash/span/origins | Giữ mọi trường; evidence map chỉ refs trong hits của cùng search query |
| candidate selection | first occurrence dedup từ hits sau cutoff | Không dedup trước slice; không bổ sung passage dưới cutoff |
| diagnostics | branches/case_union/case_rrf/rerank_pool/missing_passage/scored_passages | Giữ toàn thứ tự và trường; chỉ loại preview khỏi scored_passages như base |
| consumer | engine/query_review lưu hits; passage_review nhóm theo candidate case, lấy source hash/span/refs | Output contract không đổi; navigation/acceptance fixture có reopen/resume không replay retrieval |
| packaging/resume | recursive AST `cm4_modal_runtime.source_closure` | Import tĩnh tự đưa module mới vào closure. Không sửa pins/manifest hoặc cho phép resume run cũ bằng code mới |

Hai audit AG được đọc để xác định scope và kiểm tra chéo: `cm4_adaptive_shortlist_offline_20261216` (REPORT, BASELINE_DIFF, POLICY_SELECTIONS, GOLD_DELTA, prototype) và `cm4_quality_funnel_audit_20261216/RESULTS/extracted_runs.json`. Oracle lịch sử là **raw `events.sqlite3` mở read-only**, không chỉ kết quả prototype. Script kiểm IDs/event seq, ordered refs/scores từ audit với event gốc; hash inventory/funnel và source base nằm trong `REPLAY_SUMMARY.json`. Không sửa audit hoặc event.

## Baseline equivalence — REPLAYED đối chiếu MEASURED events

| Nhóm | Search queries | Cặp lịch sử | Cặp replay | Sai khác |
|---|---:|---:|---:|---:|
| Production hoàn chỉnh (5 query case) | 51 | 473 | 473 | 0 |
| E1 hoàn chỉnh ghép cặp (2 query case) | 21 | 203 | 203 | 0 |
| `006926.txt` partial, đúng phạm vi audit | 14 | 124 | 124 | 0 |
| Tổng phạm vi kiểm | 86 | 800 | 800 | 0 |

Đối soát **từng search query**: source base cố định → code R1, toàn observation với raw event (gồm ordered hits, rank/score/preview/provenance và scored_passages), ordered candidate case từ ToolResult lịch sử và immutability. Mỗi dòng `BASELINE_DIFF.csv` giữ nguyên run/query/search-query ID, event seq cùng hash ordered hit refs, ordered candidates và observation; diff `NONE` trên 86/86 dòng. Không gộp precursor `038947` hoặc thử model khác vào Production; không tính phần partial sau audit nếu runtime đã đi tiếp.

**Phạm vi tái dựng:** không có original prepared binding, query/documents hoặc thứ tự passages trước rerank. Script tạo preparation tổng hợp từ scored_passages và preview của hits lịch sử rồi ký fingerprint fixture, không dùng để vận hành. Source base và R1 đều chạy `finish` trên cùng preparation tái dựng. Nhờ vậy chứng minh equivalence của materialize/ranking trong dữ liệu đủ chứng cứ; **không tuyên bố khớp toàn bộ production prepare/retrieval hoặc resume campaign thật**. Retrieval không chạy mới và code upstream không đổi. Các trường defaults khác của ToolResult kiểm sâu trên fixture; historical replay đối chiếu observation/candidates có chứng cứ.

Replay: wall **57.056 s**, CPU **19.984 s**, peak working set **224,702,464 bytes** (~214.3 MiB), một lần chạy trên máy local; không phải latency của provider. Các lần kiểm local đều 0 provider/helper requests, 0 token mới, 0 retry/unknown và 0 cost mới; usage/cost lịch sử không được tính lại hay xóa.

## Khác biệt prototype AG

Prototype `_sort_scored_passages` lọc missing/non-finite score rồi tiếp tục, ép `float(score)`, ép `int(case_rank)`, ép `str(hit_ref)` và có default cho trường thiếu. Runtime base từ chối score sai và dùng nguyên kiểu/khóa sort. R1 **bảo toàn runtime**, không nhập logic lọc/coercion/fallback prototype. Score subclass cũng không được runtime chấp nhận do kiểm `type(score)` chính xác. Lịch sử đã replay không có input score sai nên khác biệt này không tạo diff trên 86 search query. Một số CSV AG rút gọn refs để hiển thị; script R1 so full refs từ event, không lấy chuỗi rút gọn làm oracle.

## Kiểm thử local

Tester độc lập chạy final bốn module bằng một lệnh: **36/36 PASS**, wall **5.161 s**, 0 lỗi/skip: shortlist policy 10, dual search 8, candidate navigation 2, query review acceptance 16. Oracle nạp nguyên source `git show` tại base cố định; so đầy đủ ToolResult dataclass và type/message lỗi. Gồm ties/all-equal, empty/short/custom K, duplicate passages quanh cutoff, nhiều search query, invalid scores/sai chiều, limits, binding/version kể cả rebind đúng, exception precedence, determinism/immutability, JSON roundtrip và resume cách ly bằng acceptance fixture. CPU/peak memory của suite unittest chưa đo; số CPU/memory phía trên chỉ thuộc replay. Smoke implementer: `test_dual_search` 8/8 PASS. Source closure: 2 PASS; full module có 1 ERROR vì thiếu `cache/gw3/plan.json` trong worktree. Đây là test archive fixture, source test và dependency không thay so với base; không phải lỗi shortlist và không sao chép campaign để vượt test. Cache bridge suite skip tại setUpClass: `Actual sealed legacy artifacts unavailable`; không khẳng định đã kiểm actual sealed cache bridge. Hai test closure không cần asset đã PASS lại cùng cache bridge check (1.680 s). Test archive, `cm4_sources.py` và `source_closure.py` đã đối chiếu byte-identical với base. Main review diff runtime chỉ 5 dòng thêm/3 dòng xóa; AST hai module mới/replay PASS. `git -c core.whitespace=cr-at-eol diff --check` PASS (giữ CRLF gốc của dual_search.py). Không chạy full-repo suite.

Lệnh kiểm bổ sung đã chạy:

```powershell
& $py -B -m unittest pipeline_v2.experiments.cm4_modal_runtime.tests.test_cache_bridge pipeline_v2.experiments.cm4_modal_runtime.tests.test_source_closure.SourceClosureTests.test_active_closure_excludes_retired_experiments_and_unrelated_sibling pipeline_v2.experiments.cm4_modal_runtime.tests.test_source_closure.SourceClosureTests.test_explicit_restore_is_separate_new_tree_and_never_authorizes_execution -v
# Implementer cũng chạy toàn module test_source_closure: 2 PASS / 1 missing-asset ERROR như mô tả.
```

## Tái hiện và bàn giao

Từ worktree R1, dùng Python venv của repo main (worktree không mang cache/data/venv):

```powershell
$py = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
& $py -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_shortlist_policy pipeline_v2.experiments.context_manager_v2.tests.test_dual_search pipeline_v2.experiments.context_manager_v2.tests.test_candidate_navigation pipeline_v2.experiments.context_manager_v2.tests.test_query_review_acceptance -v
& $py -B pipeline_v2/reviews/cm4_quality_r1/replay_baseline.py --artifact-root E:/Git/coliee-case-retrieval
```

Portable replay: `python -B pipeline_v2/reviews/cm4_quality_r1/replay_baseline.py --artifact-root <checkout-containing-existing-audits> --output-dir <local-report-directory>`. Inventory tham chiếu đường artifact tuyệt đối lịch sử; cần các DB gốc còn tồn tại, không chỉ Git checkout. Thiếu artifact sẽ fail, không coi dữ liệu thiếu là PASS. Không có CLI adaptive hay lệnh chạy campaign mới ở R1.

AG tiếp tục sở hữu audit passage và toàn bộ vận hành khi được giao riêng. Module mới làm source closure/code digest thay đổi: **không resume campaign đã pin bằng pins chỉnh tay**. Fixture serialization/resume tương thích không cấp quyền migration hoặc triển khai. R2 cần giao việc và nghiệm thu riêng sau audit evidence; R1 chưa chứng minh chất lượng COLIEE tăng, TP/F1 tăng hoặc đủ bằng chứng để bật B4a/B4d.
