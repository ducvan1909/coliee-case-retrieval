# R2.1 — P1 Passage Evidence Selection

Đầu vào: R1 `b7d58c0653981006087ccc216fa2fabde19df9c4`, nhánh `codex/retrieval-quality`; hướng dẫn đọc từ main `9604695`. Kiểm ngày 16/12/2026 (Asia/Saigon). Không merge main/Review Quality. R2.1 được nghiệm thu và commit riêng trước khi mở R2.2.

## Phạm vi và contract

Chỉ bổ sung host API vào `shortlist_policy.py`; giữ nguyên byte toàn bộ phần R1 gồm `BaselineShortlist` và `select_baseline_shortlist`. Không sửa DualSearch, consumer, model_view, prompt, schema, persistence, CLI hoặc pins. Campaign vẫn chỉ chạy B0, K=10/pool=50 mặc định.

| API/trường | Trách nhiệm và giới hạn |
|---|---|
| `ShortlistScope(run_id, query_case_id, search_query_id, preparation_binding)` | Host xác nhận scope lúc bind; không gửi model |
| `bind_baseline_shortlist(baseline, *, scope, review_limit)` | Kiểm B0 consistent với sort/slice/dedup; copy toàn dữ liệu và fingerprint scope, limit, baseline |
| `select_p1_evidence(bound_baseline, retained_candidate_case_ids, *, scope)` | Subset membership trong B0; output theo thứ tự B0, không theo thứ tự danh sách đầu vào; reject ID lạ/trùng |
| `ranked_passages` | Giữ nguyên toàn ranking chỉ cho host diagnostics; không cấp passage dưới cutoff |
| `hits` | Mọi hit B0 của candidate case còn giữ, giữ nguyên original rank (có thể có khoảng trống), ref, hash, span, preview, origins và unknown technical fields |
| `candidate_case_ids` / evidence map | Thứ tự xuất hiện đầu từ filtered hits; mọi ref xuất phát cùng B0/search query |

All-kept trả `BaselineShortlist` bằng B0 và cùng fingerprint hiện hành, không mutate input. Empty baseline và empty subset hợp lệ. Không khử trùng theo text hoặc candidate case làm mất passage. Không thêm display rank/alias vì chưa có consumer runtime của P1; không đổi observation mặc định.

R1 không mang search-query identity trên mỗi row. Wrapper xác nhận nguồn tại bind từ host đáng tin và phát hiện mutation/scope mixing sau bind; **không chứng minh được attribution trước bind chỉ từ passage giống nhau**. Kiểm canonical hit ref, source/open_ref/span và provenance mâu thuẫn có thể phát hiện bằng structural checks; không có raw reader nên không xác minh lại source bytes, raw length hoặc original preparation. Digest không là quyền resume hay token bảo mật. Không cần mở rộng file/schema ngoài phạm vi đã giao.

## Replay offline

`replay_evidence.py` mở SQLite bằng `mode=ro`, đọc event seq và action ID đúng phạm vi audit, tái dựng đầu vào finish theo R1. B0 so sâu toàn observation/candidates với raw events. P1 all-kept so toàn result/fingerprint; P1 subset dùng **candidate selection đã khóa của AG**, chỉ kiểm cấp passage, chưa triển khai B4a trong checkpoint này. Policy không nhận gold/verdict. Không chạy script cũ hoặc ghi đè audit R1/AG.

| Cohort | Search queries | B0 pairs (all-kept) | P1 locked subset pairs | P1 hits | Diff |
|---|---:|---:|---:|---:|---:|
| Production complete | 51 | 473 | 375 | 410 | 0 |
| E1 paired complete | 21 | 203 | 160 | 166 | 0 |
| `006926.txt` partial, audit scope | 14 | 124 | 87 | 99 | 0 |

`R21_SELECTION_DIFF.csv` giữ từng run/query case/search-query ID, event seq, source ranks và full-output/ordered-ref digests; summary lưu hash input inventory và AG frozen selections. Tất cả **86/86** query khớp; input được tái dựng, không tuyên bố tái lập toàn bộ retrieval/production. B0 output/observation mặc định không đổi. Kết quả này không chứng minh model thấy cùng byte sau fit hoặc giữ TP/F1.

## Kiểm thử và gate

Replay final sau validation origins/preview: **86/86 PASS**, wall **11.086 s**, CPU **7.594 s**; lần đầu trước bổ sung validation cũng PASS (9.216 s wall, 7.656 s CPU). Peak memory và CPU/memory của unittest chưa đo. R1 prefix kiểm byte-identical, AST và diff whitespace PASS. Main kiểm bổ sung source closure **2/2 PASS** (2.303 s), cache bridge **1 class skip** vì `Actual sealed legacy artifacts unavailable`. Lỗi archive `cache/gw3/plan.json` thiếu đã xác định ở R1; không chạy lại full archive hoặc sao chép asset campaign. Không chạy full repository tests.

Tester độc lập final **44/44 PASS** trong **4.486 s**, không skip: test_shortlist_evidence 8, test_shortlist_policy 10, test_dual_search 8, test_candidate_navigation 2, test_query_review_acceptance 16. Có empty source, K nhỏ/duplicate sau cutoff, direct bind score rejection, full-field/fingerprint preservation, JSON adapter restore và fixture resume downstream. Một lượt fixture mới lỗi `NameError` vì thiếu import `json` trong test; đã sửa và chạy lại full 44 tests PASS, không đổi production để chữa test. Agent tester trước hết workspace credits; tester mới đúng vai trò tiếp quản file đã lưu, không đổi model. Sau khi tests và B0/P1 replay PASS, commit riêng checkpoint này rồi mới triển khai R2.2. Không có adaptive selector ở R2.1.

Lệnh từ worktree:

```powershell
$py = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
& $py -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_shortlist_evidence pipeline_v2.experiments.context_manager_v2.tests.test_shortlist_policy pipeline_v2.experiments.context_manager_v2.tests.test_dual_search pipeline_v2.experiments.context_manager_v2.tests.test_candidate_navigation pipeline_v2.experiments.context_manager_v2.tests.test_query_review_acceptance -v
& $py -B pipeline_v2/reviews/cm4_quality_r2/replay_evidence.py --artifact-root E:/Git/coliee-case-retrieval
```

Replay cần artifact DB gốc và AG inventory/frozen selections ở đường tuyệt đối còn tồn tại. Không đưa corpus/ledger lớn vào Git. 0 provider/helper calls, tokens, retries hay cost mới; không thay usage/cost lịch sử. Test resume chỉ fixture cách ly; không migrate/resume/prepare campaign thật. Source closure/pin digest thay đổi theo file code; không vá pins campaign cũ để chạy.
