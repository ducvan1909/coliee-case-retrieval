# Q2.2c — Case Profile Regression Fix

**17/12/2026 · Hoàn tất triển khai và kiểm offline, có giới hạn nghiệm thu.** Tiếp tục `codex/review-quality` từ `e21ea8456323bd8dbe1c411333e294f16491f829`, đọc kế hoạch tại main `376df57`; không merge main. [Authorization](AUTHORIZATION.json). Main điều phối implementer chỉ sửa hai module extractor/rules và tester độc lập sở hữu fixture mới. Bản giao là snapshot **final2**, extractor **v3**, profile schema giữ v1.

**24/24 regression reporter_citations đã xử lý đúng từng ca.** Không còn phát marker thành explicit/inferred ở 240 án phát triển/hồi quy. Tuy nhiên, không công bố PASS điều kiện “không mất TP” theo mọi nhãn cũ: bốn case_name có xung đột giữa nhãn đóng băng và yêu cầu mới giữ tên chính thức/mạo từ; raw scorer vẫn ghi mất TP. Một test lịch sử cố định v2 vẫn thất bại khi tăng version có chủ đích. Các giới hạn này giữ nguyên trong dữ liệu bàn giao.

## Phạm vi và bảo toàn

- Production chỉ đổi `case_identity_profile.py` và `case_identity_rules.py`. Giữ API `build_profile`, `validate_profile`, `resolve_ref`; kiểm từ chối role/source/hash/ID/extractor version sai. Không thay schema, index, source store, cache, tool, prompt, serializer hoặc runtime pipeline.
- Case Profile tiếp tục ở host. P0 chỉ `partially_checked`; các trường P1 vẫn unknown/unchecked. “P1 judges” trong nhiệm vụ là mức ưu tiên sửa, không mở các trường schema P1.
- Q2.3a và các nhánh đối chứng giữ nguyên. Không Q2.3b, inference, retrieval mới, deploy hoặc campaign/pins. M2c.2 vẫn tắt mặc định. Không biến profile thành evidence delivery, citation identity hoặc verdict.
- [Delivery audit](DELIVERY_AUDIT.json): 2.716 tracked files ngoài phạm vi không đổi so với base; 83 checksum của bốn bundle được phép đều khớp. Không sửa nhãn, scorer, snapshot hay báo cáo cũ. Dữ liệu nguồn 240 án riêng biệt, 6.955.425 bytes giữ nguyên hash, UTF-8 offsets và provenance.

## Tái hiện và sửa theo nhóm

Baseline v2 tái hiện đúng SHA predictions của báo cáo Q2.2b cũ; bộ mới khớp predictions theo nội dung và cả sáu bảng chấm đã seal. [Baseline proof](stages/baseline/SUMMARY.json). Hai tập 120 án hiện đều là dữ liệu phát triển/hồi quy được người dùng cho phép, không còn là kiểm định độc lập mới.

| Checkpoint | Thay đổi / phát hiện | Kết quả gate |
|---|---|---|
| baseline | Tái hiện đúng 24 reporter regression | 21 claim chứa DATE_SUPPRESSED: 19 suppression hallucination, 2 Missing→Incorrect; thêm 3 over-suppression |
| g1 | Nhận angle/bracket/bare suppression theo từng giá trị; giữ citation đầy đủ cạnh marker | Không mất TP nhưng còn 2 regression do metadata citation chưa được đọc |
| g1fix | Chỉ đọc câu publisher notice đúng mẫu, trước đoạn đầu, trong preamble có giới hạn; loại quotation/footnote | Giải quyết đủ 24/24; không mất TP/tăng FP trên hai bộ; HN-027 raw trap cần adjudication |
| g2 | Tên chính thức, giữ The, không nâng Indexed As/running caption thành case_name; nối cấp tòa | Bốn xung đột case_name với nhãn cũ được giữ trong raw score |
| g2fix | Nối court qua số dòng trắng có giới hạn | 082829 court được sửa, không thêm regression |
| final (ứng viên, chưa nghiệm thu) | Judicial voice ở đầu đoạn nhiều dòng; crop judge hoàn chỉnh sau mask; chặn panel trích dẫn | Thêm một duplicate Morneau với chức danh EN/FR, được ghi nhận là FP |
| finalfix | Không thêm inferred voice trùng judge đã có observation explicit | Loại FP duplicate; không mất TP từ thay đổi này |
| final2 (bản giao) | Nhãn Temp Cite có/không dấu chấm; khai báo present-panel rõ trong đoạn đầu | 8/8 fixture mới đạt; dự đoán trên cả hai bộ giống finalfix từng byte |

[FIELD_DELTA.csv](FIELD_DELTA.csv), [ERROR_TRANSITIONS.csv](ERROR_TRANSITIONS.csv), [GATES.json](GATES.json) giữ đầy đủ checkpoint trung gian, kể cả lỗi đã sửa. Các tên `Q2.2`/`Q2.2b` trong bảng của scorer mới là nhãn protocol lịch sử: cột Q2.2b ở stage mới thực tế chấm extractor v3; metadata lưu version và SHA thật. Scorer mới tiếp tục so với prediction Q2.2 v1 đã seal; bảng compare của đợt này bổ sung so sánh từng nhóm với baseline v2.

Suppression không khôi phục ký tự ẩn, không bỏ cả dòng. Citation nguyên vẹn được tách với raw/ref riêng; marker/giá trị chưa đầy đủ chỉ giữ suppressed ở host. Tên chính thức bỏ role tags nhưng giữ nguyên mạo từ và tên gốc. Court ghép literal qua dòng trắng có giới hạn, raw span vẫn giữ newline. Judges chỉ từ header, bounded initial judicial voice hoặc cue panel rõ; không tìm tên tự do khắp body. Publisher notice không mở extractor toàn summary/body.

## Đối chiếu 24 regression và chất lượng

[REGRESSION_24_FINAL.csv](REGRESSION_24_FINAL.csv) có đúng 24 ca cuối; [REGRESSION_24.csv](REGRESSION_24.csv) giữ lịch sử từng nhóm. Cả 19 hallucination, 2 Missing→Incorrect và 3 over-suppression đều resolved_exact, không chỉ dừng trích xuất. Reporter TP tăng **7→9** trên 60 representative mới, **21→28** trên 60 challenge mới; FP **4→0** và **17→0**. Vẫn còn một reporter FN ngoài 24 ca: `082829.txt`, citation `130 F.T.R. 47` trong running caption chưa được lấy; citation Temp Cite của chính án vẫn có. Không mở rộng để ép full recall.

Lỗi trường trên 120 án cũ theo scorer cũ **146→91**. Judges TP trên các split cũ representative/challenge **27→45 / 11→33**, FP vẫn 0; trên bộ mới **23→55 / 45→54**, FP vẫn 0. Phần lớn observation voice mới là inferred, không được coi là explicit complete panel. Court mới sửa hai wrong-level FP `075899` và `082829`; vẫn nhiều FN vì phạm vi CPU có giới hạn. Bảng chi tiết từng field/split, precision/recall/F1, exact set, coverage, suppression và evidence overlap ở [METRIC_SUMMARY.csv](METRIC_SUMMARY.csv) và [FIELD_METRICS.csv](FIELD_METRICS.csv). Không cộng nhóm hồi quy thô vào dedup để báo kết quả đẹp hơn.

Micro P0 dưới đây chỉ gộp field trong từng split, không gộp hai bộ phát triển thành kiểm định mới. Bộ cũ 50/40/30 hàng; hồi quy báo weighted dedup 28 theo scorer gốc. Bộ mới 60/60. Precision/recall micro khác macro từng field ở CSV.

| Bộ / split | TP/FP/FN baseline | TP/FP/FN final2 | Precision baseline → final2 | Recall baseline → final2 |
|---|---|---|---:|---:|
| old120 / IND_REPRESENTATIVE | 118/5/56 | 138/2/36 | 0.9593 → 0.9857 | 0.6782 → 0.7931 |
| old120 / IND_CHALLENGE | 47/3/56 | 70/1/33 | 0.9400 → 0.9859 | 0.4563 → 0.6796 |
| old120 / REGRESSION_AUDIT_DEDUPED | 74/5/31 | 83/3/22 | 0.9367 → 0.9651 | 0.7048 → 0.7905 |
| new120 / IND_REPRESENTATIVE | 101/27/77 | 139/3/39 | 0.7891 → 0.9789 | 0.5674 → 0.7809 |
| new120 / IND_CHALLENGE | 182/93/88 | 214/5/56 | 0.6618 → 0.9772 | 0.6741 → 0.7926 |

### Xung đột nhãn case_name chưa đạt gate raw TP

`006926.txt` giữ “The Attorney General…” thay vì tên gold đã bỏ The. `016438.txt`, `043774.txt`, `060653.txt` giữ caption chính thức đầy đủ với The; gold dùng tên rút gọn ở Indexed As. Main và tester cùng đọc nguyên văn, hash và span, xác nhận đây là khác định nghĩa tên, không phải abstain để né FP. [Adjudication giữ nguyên before/gold/after](CASE_NAME_ADJUDICATION.json).

Scorer gốc vẫn ghi **4 case–field mất TP, 1 case tăng FP** ở nhóm g2. Không sửa nhãn/scorer, không thêm alias để khôi phục điểm, không có ngoại lệ ID. Vì yêu cầu mới đồng thời buộc giữ tên gốc/mạo từ và không nâng alias, bản giao giữ chính sách tên mới và báo gate raw này **chưa đạt**. Cần chủ sở hữu nhãn quyết định chuẩn tên cho lần đánh giá tiếp theo. Case_name tiếp tục host-only.

## Hard negatives và evidence correctness

Đã kiểm đủ **45 cũ + 56 mới**, không gọi unsupported là từ chối đúng:

| Bộ | P0 hỗ trợ | Đúng nhờ dữ kiện chính án | Đúng nhờ abstain | Bỏ sót chính án | Raw trap hit | P1 unsupported |
|---|---:|---:|---:|---:|---:|---:|
| cũ | 28 | 9 | 13 | 5 | 1 | 17 |
| mới | 48 | 18 | 23 | 7 | 0 | 8 |

Raw trap cũ **HN-027 / 038147.txt** đồng thời `matched_this_case=True`. Nguyên văn notice397:458 và citation431:457 được label/EVIDENCE cũ xác nhận own-case, guideline cũ cũng cho phép originally-cited-as. Tester kiểm độc lập hash nguồn. [Adjudication](HARD_NEGATIVE_ADJUDICATION.json) ghi mâu thuẫn trap/label; raw trap hit vẫn giữ **1**, không đổi quy tắc chấm và không dùng ID ngoại lệ. Không xác nhận lỗi sai chủ thể mới từ giá trị này. [Hard-negative summary](HARD_NEGATIVE_SUMMARY.csv) và hai bảng đầy đủ giữ raw verdicts.

[Evidence correctness](EVIDENCE_CORRECTNESS.csv): **702/702** literal/span khớp source bytes, 0 lỗi hash/UTF-8/ref binding/role/fresh–reuse và 0 marker thành claim không suppressed. Có 652 giá trị giao span tham chiếu; 50 không giao. Trong 50 có 27 không suppressed được tester đọc raw window độc lập: 15 đã có cùng value+span ở baseline, 12 mới; **27/27 đúng chủ thể chính án**, 0 sai chủ thể được phát hiện. [Biên bản độc lập](EVIDENCE_ADJUDICATION.json) giữ từng row. 675 row thuộc nhóm overlap hoặc suppressed chỉ là tín hiệu protocol; không phải 675 gold ngữ nghĩa đã được đọc lại. Không suy từ offset PASS ra chất lượng liên kết viện dẫn.

Field conflicting trên hai bộ giảm **5→0 / 36→1**; [STATUS_COUNTS.csv](STATUS_COUNTS.csv) lưu cả explicit/inferred/suppressed/unknown. Tổng observations **265→308 / 418→394**; reporter TP tăng và judge coverage tăng, không phải ngừng toàn bộ trường để giảm FP.

## Kiểm thử độc lập

[TEST_RESULTS.json](TEST_RESULTS.json) lưu lệnh đầy đủ, hash cuối và lịch sử held-out. **118 test: 117 PASS, 1 FAIL dự kiến, 0 skip**; gồm profile, Q2.2b refinement, source index, routing, evidence lifecycle và prototype Q2.3a. Không gọi đây là toàn suite xanh.

Fail còn lại: `test_version_bump_makes_pre_refinement_profile_and_ref_stale` ở test refinement cũ hardcode extractor-v2; bản mới là v3 theo kế hoạch. Không sửa test/fingerprint cũ để ép khớp. Negative binding checks trên replay xác nhận từ chối extractor version sai, cùng role/source version/case ID/hash sai.

Tester cố định fixture trước khi sửa; nhóm bổ sung được giữ kín tới finalfix. Lần thử đầu trên finalfix là 115/118, có hai lỗi hành vi và một version assertion. Hai lỗi hành vi được sửa rồi kiểm lại trên code cuối; **8/8 test Q2.2c đạt**. Tester điều chỉnh riêng assertion không cho giữ raw neutral đã che: contract đúng chỉ cấm explicit/inferred claim, vẫn cho suppressed host observation. Nguyên văn fixture và byte anchors không đổi; SHA trước/sau assertion được ghi riêng. Sau khi sửa, các fixture này là regression, không còn là held-out độc lập cho lần phát triển tương lai.

## CPU, RAM và source coverage

Benchmark cùng interpreter repo, ba lượt timing toàn bộ 240 án tại mỗi checkpoint benchmark (baseline, g1fix, g2fix, final2); index riêng, fresh gồm xây index, reuse dùng index có sẵn nhưng vẫn kiểm nguồn. Đo cả query case và candidate case. Timing không bật tracemalloc; memory đo lượt riêng. Baseline/final2 đo memory cho index/fresh/reuse, nhóm giữa đo reuse; không so peak process của hai chế độ memory khác nhau như tiết kiệm RAM. CPU Windows có lượng tử khoảng 15,625ms, p50 CPU nhiều row bằng 0; xem cả tổng/mean và wall p50/p95, không diễn giải 0 là miễn phí.

[PERFORMANCE.csv](PERFORMANCE.csv) giữ CPU/wall p50/p95/max/total, Python peak theo operation, working set process và số bytes cho từng split/role/stage. [SOURCE_COVERAGE.csv](SOURCE_COVERAGE.csv) ghi union bytes của các vùng thực sự được extractor chọn. Source index vẫn giữ đủ bytes; extractor có giới hạn chọn vùng, không claim đã đọc metadata toàn bộ body/footnote. Bộ cũ chọn **141.770→142.234** bytes, bộ mới **174.046→174.742** bytes; tổng nguồn không đổi **6.955.425** bytes. Thêm 1.160 bytes notice có giới hạn; không mở full-body search.

| Stage | Vai trò | Mode | CPU mean ms | Wall p50 min–max ms | Wall p95 min–max ms | Python peak KiB |
|---|---|---|---:|---:|---:|---:|
| baseline | query case | fresh | 56.163 | 38.310–56.283 | 96.206–198.524 | 6953.9 |
| baseline | query case | reuse | 1.671 | 0.917–1.541 | 2.438–3.622 | 543.8 |
| baseline | candidate case | fresh | 56.727 | 37.888–57.124 | 96.877–222.440 | 6846.2 |
| baseline | candidate case | reuse | 1.389 | 0.941–1.579 | 2.331–3.366 | 543.8 |
| final2 | query case | fresh | 57.704 | 39.408–56.464 | 113.800–217.370 | 6954.0 |
| final2 | query case | reuse | 1.693 | 1.069–1.753 | 2.601–4.310 | 545.0 |
| final2 | candidate case | fresh | 58.181 | 39.503–57.323 | 119.240–198.572 | 6846.2 |
| final2 | candidate case | reuse | 1.519 | 1.053–1.766 | 2.605–4.222 | 545.0 |

Khoảng min–max ở bảng trên là các quantile của **5 split**, không phải quantile gộp hoặc CI. Mean CPU gộp theo số observations; CSV giữ từng p50/p95 CPU thật. Peak Python là max allocation peak theo operation trong lượt memory riêng; chưa bao gồm mọi native allocation. Peak working set **toàn process** baseline/final2 lần lượt **65,46 / 65,49 MiB**, không phải RAM riêng của từng call; chênh lệch nhỏ không chứng minh cải thiện RAM. Bốn checkpoint có 100 rows performance và 960 rows source coverage. Thứ tự chạy cố định, OS/cache/nhiễu nền chưa kiểm soát như benchmark nghiên cứu; không suy latency live hoặc tiết kiệm inference từ phép đo local này.

## Bàn giao và giới hạn

[FIELD_ELIGIBILITY.csv](FIELD_ELIGIBILITY.csv) chỉ đề xuất offline: neutral citation và date/year có uncertainty là ứng viên; judges explicit thử riêng, voice inferred không tự nâng cấp; các trường khác giữ host-only, P1 unchecked. Chưa bật field/prompt nào và chưa có evidence delivery từ profile. Cần đánh giá mới sau khi sửa chuẩn nhãn case_name; hai bộ hiện tại đã dùng phát triển. Thiếu mẫu pure-French và panel nhiều thẩm phán thật ở bộ mới, nên không suy precision chung từ kết quả này.

Lệnh tái hiện CPU, chạy tại worktree này với main root chứa bốn bundle đã kiểm checksum:

```powershell
$py = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
$audit = 'pipeline_v2/reviews/cm4_quality_q2_2c'
& $py -B "$audit/check_inputs.py" --main-root E:/Git/coliee-case-retrieval
# Snapshots đã có: không dùng --snapshot để ghi đè.
& $py -B "$audit/replay.py" --main-root E:/Git/coliee-case-retrieval --stage final2
& $py -B "$audit/compare.py" --main-root E:/Git/coliee-case-retrieval --stages baseline g1 g1fix g2 g2fix final finalfix final2
& $py -B "$audit/benchmark.py" --main-root E:/Git/coliee-case-retrieval --stage final2 --passes 3 --memory all
& $py -B "$audit/assemble.py" --final-stage final2
& $py -B "$audit/delivery_audit.py" --main-root E:/Git/coliee-case-retrieval --stage final2
```

Để tái lập đầy đủ mọi checkpoint, chạy replay từng stage có sẵn; benchmark `baseline`/`final2 --memory all`, `g1fix`/`g2fix --memory reuse`, mỗi stage ba lượt. Các script chỉ đọc inventory cố định được phép, không chọn query case vận hành, không prepare campaign hay gọi provider. Predictions JSONL local bị Git ignore; snapshot code, scorer tables, metadata và checksum được commit để tái hiện, không commit corpus/cache/credential. Chạy suite bằng lệnh trong TEST_RESULTS.json; giữ fail version dự kiến tách khỏi lỗi hành vi.

Provider/helper requests của đợt audit: **0**; input/output inference tokens **0/0**; không có inference retry hoặc usage unknown. Không có blocker hạ tầng còn tồn tại ở lúc bàn giao. Đợt chạy từng bị dừng vì workspace credit/approval review, đã resume từ checkpoint khi truy cập được khôi phục; không thay model hoặc bỏ kiểm độc lập để vượt giới hạn. Các blocker nghiệm thu tuyệt đối còn lại là định nghĩa nhãn case_name và assertion version lịch sử nêu trên. **Dừng sau Q2.2c.**
