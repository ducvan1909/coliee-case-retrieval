# Q2.2b · Case Profile CPU Refinement

**17/12/2026 · nghiệm thu local, host-only.** Nhánh `codex/review-quality`, base `0aa5d67fb9dd60769d1664a5cbfa36891309324a`; hướng dẫn đọc từ main `ad5f059`. Không merge main. Baseline extractor/index là bản Q2.2 `f03d4a16fb017bb85fc56b03fc609018bafb9503`. Đây là kết quả phát triển/hồi quy trên bộ cũ, không phải đánh giá độc lập mới hoặc nghiệm thu chất lượng COLIEE.

**Phạm vi và bảo toàn.** Production chỉ đổi `case_identity_profile.py` và thêm `case_identity_rules.py`; tester chỉ thêm `tests/test_case_identity_refinement.py`. API `build_profile`, `validate_profile`, `resolve_ref` và schema host giữ nguyên. Extractor tăng từ `cm4-case-identity-extractor-v1` lên `v2`; ref/version cũ bị từ chối. Raw bytes, hash, UTF-8 offsets, ID, role, provenance và ref từng observation được kiểm lại. P0 vẫn `partially_checked`; toàn bộ P1 vẫn unknown/unchecked. Không sửa index/store, model schema, prompt, evidence tools, release alias, cache production, runtime gọi model hoặc Retrieval Quality. M2c.2 vẫn OFF. Không inference, deploy, retrieval mới hay thao tác campaign.

**Đầu vào cố định — REPLAYED.** Chỉ dùng hai thư mục AG cũ `cm4_profile_reference_offline_20261216` và `cm4_profile_eval_f03d4a1` tại main. [INPUT_CHECKSUMS.json](INPUT_CHECKSUMS.json) ghi 14/14 và 19/19 entry khớp; replay xác minh lại checksum manifest và từng file trước khi đọc. Chỉ đọc raw source theo locator/hash trong inventory 120 án đã giao, không chọn tập mới. Không tìm hoặc đọc tập tham chiếu mới của AG. Giữ nguyên nhãn, scorer, cấu hình chấm và artifact AG; không có ngoại lệ theo case ID trong extractor.

Baseline dựng lại bằng venv repo khớp **byte-for-byte predictions SHA-256** `2a5d27e34bf295b1cbb6166ffde734ba8103a0ede7932df1f320f7313dcc9697`. Bốn bảng `FIELD_METRICS`, `ERRORS`, `HARD_NEGATIVE_RESULTS`, `P1_STATUS` khớp từng hàng với AG. 120/120 không lỗi extractor/binding, fresh/reuse bằng nhau và query case/candidate case cùng quan sát sau khi loại khác biệt binding hợp lệ. Không dùng thời gian AG làm thời gian bản mới; cả hai bản được benchmark lại riêng ở máy này.

**Phân công và kiểm thử — MEASURED.** Implementer triển khai năm checkpoint tuần tự; Main archive code, replay và quyết định gate trước nhóm sau. Tester khóa fixture synthetic EN/FR/song ngữ/Unicode/CRLF trước production: SHA test file sau sửa binding harness trước GO là `23e2ca13f6bf56dffffc0039e1ecccaca4dd64839098c0fd0ef78443fdd9a2ee`. Bộ gốc 8 tests có 6 lỗi mục tiêu ở baseline; anchor spans và role/index binding qua. Các probe hồi quy bổ sung sau khi tìm lỗi được ghi riêng trong test, không thay fixture gốc để làm pass.

Hai agent đầu hết credits sau checkpoint. Main sửa nhỏ phép so sánh danh sách hội đồng có dấu phẩy sau evidence tái hiện; tester thay thế kiểm bản cuối độc lập. **93 tests PASS, 0 skip/failure**, 7.597 giây: refinement 17 tests cùng profile, whole source index, quality routing, evidence lifecycle và evidence dedup. [TEST_RESULTS.json](TEST_RESULTS.json) ghi hashes/lệnh và việc sửa một kỳ vọng harness: header gộp cộng hai member spans hợp lệ tạo 3 refs, không phải 2. Tester không sửa production hoặc đọc dữ liệu AG. `MAIN_TESTS.log` là lần Main chạy 92 tests trước bổ sung ca dấu phẩy; bằng chứng nghiệm thu cuối là bộ 93 tests của tester và final fixture replay.

Code cuối: profile SHA `dcc1798e00dc0a558579c10dc7e407fa0702db53adf622bb6d9e77898f62117b`; rules SHA `0f504df05b58e451fbe4201780f112d2846f03f103dfb97bf736dbe0905c4b54`; test SHA `6e6c239b1c6a831721be02f825421a366391d164d5f7e19107fb4bfac2809a4d`. Index vẫn SHA `1a10dca35d72f85f77863afb89d97f06da85989c55830b55a25bfb7d4079f068`.

**Tác động từng nhóm — REPLAYED và SIMULATED.** [FIELD_DELTA.csv](FIELD_DELTA.csv), [ERROR_TRANSITIONS.csv](ERROR_TRANSITIONS.csv), [GATES.json](GATES.json) giữ từng bước, không chỉ so đầu/cuối. Cùng một bộ test synthetic hiện hành được chạy qua từng snapshot bằng `fixture_replay.py`; lỗi lịch sử là ca tái hiện, không phải lỗi được bỏ qua ở bản cuối.

| Checkpoint giữ lại | Thay đổi | Trường sai → đúng hoàn toàn trên 120 án cũ | Đúng → sai / tăng FP / mất TP | Lỗi trường còn lại |
|---|---|---:|---|---:|
| baseline | Q2.2 cũ | — | — | 175 |
| g1fix | Crop marker ở biên trường ngày/judge hoàn chỉnh; chặn tên bị che một phần | 16 | 0 / 0 / 0 | 159 |
| g2 | Caption role tags; tương đương typography EN/FR; matter caption có guard | 1 | 0 / 0 / 0 | 158 |
| g3fix | Neutral/reporters độc lập, header own-case, Temp. Cite/Cite As, canonical code EN/FR | 11 | 0 / 0 / 0 | 147 |
| g4 | Date of decision và bỏ ngày hearing/signed/under-review có cấu trúc | 0 | 0 / 0 / 0 | 147 |
| g5 + final | Judicial suffix C.J./A.C.J./Prothonotary; bounded first/ending; kiểm panel | 1 | 0 / 0 / 0 | 146 |

Tổng 29 trường đổi sai → đúng, không có trường đúng → sai hoặc TP cũ bị mất. Đây là đếm case–field, **không phải 29 án độc lập**, và gồm 7 năm dẫn xuất từ ngày. Có thêm cải thiện TP từng giá trị mà cả trường vẫn conflicting/partial. Group4 chứng minh cải thiện bằng fixture `Date of decision` sau các ngày khác; predictions của 120 án cũ chưa đổi. Gain group5 trong bộ cũ là `Lutfy, C.J.` ở header `009880.txt`; **không có observation mới từ first/ending trên 120 án này**. Lợi ích first/ending mới được tái hiện bằng fixture, chưa được chứng minh trên corpus độc lập.

Hai draft bị loại trước khi giữ lại: g1 nhận `Justice Ana <NAME_SUPPRESSED>` hoặc `<NAME_SUPPRESSED>thstein, J.` thành tên đầy đủ; g1fix yêu cầu ranh giới và tên nhìn thấy đủ cấu trúc. g3 nhận neutral như `2004 FC 645` thành reporter, làm tăng FP ở 7 case–field; g3fix loại overlap, bổ sung reporter có cấu trúc và canonical lexical map CF/FC, CAF/FCA, CSC/SCC. Canonical value giữ tất cả raw/span/ref riêng, validator tính lại phép chuẩn hóa; không suy court hay quyết định citation identity. Snapshot draft, score và ca test lỗi được giữ để kiểm lại. Byte cap trong helper bỏ dòng bị cắt giữa chừng; final sửa xung đột giả giữa comma-panel và conjunction-panel. Hai hội đồng thật sự khác vẫn giữ conflicting và evidence hai bên.

**Kết quả chấm cố định.** [FIELD_METRICS.csv](FIELD_METRICS.csv) giữ toàn bộ P/R/F1, exact set, TP/FP/FN, coverage, abstention, explicit/inferred, suppression, evidence overlap và phân nhóm ngôn ngữ của scorer cũ cho mỗi checkpoint. [STATUS_COVERAGE.csv](STATUS_COVERAGE.csv) bổ sung phân bố trạng thái/check level. Tên split `IND_*` là khóa lịch sử của scorer; toàn bộ bộ 120 án hiện đều là dữ liệu phát triển đã xem.

| Trường | Đại diện 50: TP/FP/FN trước → sau | Thử thách 40 | Hồi quy 30 | Hồi quy khử trùng: trọng số 28 |
|---|---|---|---|---|
| case_name | 0/7/3 → 2/5/1 | 0/3/1 → 0/3/1 | 0/7/4 → 2/5/2 | 0/7/4 → 2/5/2 |
| decision_date | 25/0/8 → 27/0/6 | 10/0/2 → 11/0/1 | 15/0/7 → 19/0/3 | 14/0/6 → 17/0/3 |
| decision_year | 25/0/8 → 27/0/6 | 10/0/4 → 11/0/3 | 15/0/7 → 19/0/3 | 14/0/6 → 17/0/3 |
| court | 27/0/16 → 27/0/16 | 11/0/21 → 11/0/21 | 17/0/11 → 17/0/11 | 15/0/11 → 15/0/11 |
| judges | 27/0/23 → 27/0/23 | 11/0/29 → 11/0/29 | 16/0/14 → 19/0/11 | 14/0/14 → 17/0/11 |
| neutral_citation | 0/0/3 → 3/0/0 | 0/0/2 → 1/0/1 | 0/0/2 → 2/0/0 | 0/0/2 → 2/0/0 |
| reporter_citations | 0/0/9 → 5/0/4 | 0/0/2 → 2/0/0 | 0/0/5 → 4/0/1 | 0/0/5 → 4/0/1 |

Không gộp một headline precision/F1 cho 120 án. Ví dụ full P/R/F1 ngày quyết định: đại diện `1/.7576/.8621 → 1/.8182/.9000`; thử thách `1/.8333/.9091 → 1/.9167/.9565`; hồi quy `1/.6818/.8108 → 1/.8636/.9268`; khử trùng `1/.7000/.8235 → 1/.8500/.9189`. Case_name vẫn yếu: precision đại diện/hồi quy chỉ `.2857`, thử thách `0`; exact set đại diện vẫn `0` vì giữ alias khác nhau thay vì đoán. Không coi các TP từng giá trị là đã giải quyết mâu thuẫn.

Lỗi theo split đại diện/thử thách/hồi quy lần lượt `67/60/48 → 58/56/32`. Bản cuối còn 138 missed-abstained, 5 conflicting predictions, 1 value mismatch, 1 partial list và 1 over-suppressed. Over-suppression toàn bộ `2 → 1`: hai judge có marker bên cạnh được phục hồi; reporter hoàn chỉnh đi cùng marker trên cùng dòng ở `077069.txt` vẫn suppressed theo chính sách bảo thủ. Không phục hồi ký tự ẩn. 28 bẫy P0: **0 nhầm chủ thể**, đúng this-case `4 → 7`, từ chối đúng `13 → 13`, bỏ sót true value `11 → 8`. 17 bẫy P1 vẫn `P1_UNSUPPORTED`, không tính thành 17 kết quả semantic đúng. Không có suppression hallucination trong phép chấm này. Đây không chứng minh không thể sai chủ thể ngoài bộ đã xem.

**Span lệch tham chiếu — MANUALLY_VERIFIED.** [EVIDENCE_REVIEW.csv](EVIDENCE_REVIEW.csv) có 15 observation không overlap span tham chiếu: 11 running/Indexed As aliases, 2 visible judge headers, 1 own Cite As reporter, 1 alternate court header. Tất cả khớp literal bytes; Main đã đọc context và kiểm chủ thể. Các alias đúng chủ thể vẫn giữ lỗi canonical/conflicting của scorer, không sửa nhãn. Court `031284.txt` dùng header khác span reference nhưng cùng nguồn án; reporter `028754.txt` hiện diện ở Cite As riêng. Xem [MANUAL_SPAN_REVIEW.json](MANUAL_SPAN_REVIEW.json); đây là ghi chú review, không phải gold mới hay đầu vào extractor.

**Source coverage và giới hạn CPU — MEASURED.** [SOURCE_COVERAGE.csv](SOURCE_COVERAGE.csv) kiểm 120/120 hashes, tổng **3.793.591 source bytes**. Index giữ toàn bộ nguồn; vùng identity thật sự xét gồm header 20.023 bytes và **121.747 bytes thêm duy nhất**, tổng union 141.770 bytes. First/ending có overlap nên không cộng thô. Phần mới theo split là 47.892 / 50.983 / 22.872 bytes. Đây là byte được xét để trích identity, không phải toàn bộ I/O: hash/UTF-8/index binding vẫn kiểm toàn nguồn và selector xét signal index, với ending anchors giới hạn 16 KiB cuối.

Header tối đa 16 KiB/128 dòng; first paragraph 2 KiB/16 dòng; tối đa 4 ending windows, mỗi window 2 KiB/24 dòng, bắt đầu ở judgment/signature cue. Loại vùng footnote đã đánh dấu và cắt domain ở footnote heading; không mở footnote hoặc scan body rộng. Không đủ marker hoặc cue thì unknown; footnote không đánh dấu vẫn là giới hạn cấu trúc, không được coi là đã kiểm hết. Subject guard phân biệt panel với author/signer/clerk/party/quote; panel thật sự mâu thuẫn giữ cả hai phía, author đơn lẻ không mở rộng complete panel.

**Benchmark.** [PERF.csv](PERF.csv) chứa CPU/wall p50/p95 theo từng split và checkpoint; `ALL_TIMING_ONLY` chỉ phục vụ tổng hợp hiệu năng, không phải nhóm quality. Mỗi bản có warmup 5 nguồn, 3 lượt timing/120 nguồn (360 mẫu/operation), không tracemalloc trong timing. Index construction đo riêng; fresh bao gồm index, reuse dùng index có sẵn nhưng vẫn kiểm source binding. Baseline/final có pass memory riêng đủ 120 nguồn cho index/fresh/reuse; checkpoint trung gian đo peak reuse đủ 120 nguồn, fresh/index memory trung gian không đo lại. Peak là Python allocations của một call, không phải RSS/native memory, `peak_scope=ALL_120`. Timer CPU Windows bị lượng tử hóa nên median reuse có thể bằng 0; không diễn giải là miễn phí. Hoạt động máy dùng chung tạo nhiễu wall time; không đặt ngưỡng latency mới hoặc suy token/cost model.

| Operation | CPU p50/p95 ms: baseline → final | Wall p50/p95 ms: baseline → final | Peak Python bytes: baseline → final |
|---|---|---|---|
| index riêng | 46.875/171.875 → 46.875/171.875 | 46.163/175.128 → 47.302/171.723 | 7.084.194 → 7.084.147 |
| fresh | 46.875/172.656 → 46.875/171.875 | 47.450/181.191 → 48.984/179.391 | 7.134.182 → 7.134.323 |
| reuse | 0/15.625 → 0/15.625 | 0.870/2.100 → 1.175/2.606 | 431.446 → 556.951 |

Reuse wall median thêm khoảng 0.305 ms và peak allocations thêm 125.505 bytes; fresh vẫn chịu chi phí index. Không suy ra giảm latency từ p95 dao động hoặc coi chênh CPU lượng tử hóa là bằng nhau tuyệt đối. Chi phí vùng mới đã có thật dù chưa thêm observation trên bộ cũ; cần đánh giá hiệu quả trên dữ liệu mới trước khi quảng bá mở rộng này.

**Tái hiện offline.** Chạy tại checkout nhánh triển khai, venv repo; `<OLD_ROOT>` phải chứa đúng hai thư mục checksum cũ và raw source inventory tương ứng, `<PYTHON>` là `.venv/Scripts/python.exe`. Không chạy default path tới AG scratch. Script chỉ ghi trong report dir; không sửa artifact AG. Predictions JSONL có source excerpts được tạo local và loại khỏi Git; snapshot code + hash/metric đủ để tái dựng.

```powershell
& <PYTHON> -B pipeline_v2/reviews/cm4_quality_q2_2b/verify_artifacts.py
& <PYTHON> -B pipeline_v2/reviews/cm4_quality_q2_2b/replay.py --old-root <OLD_ROOT> --stage baseline
& <PYTHON> -B pipeline_v2/reviews/cm4_quality_q2_2b/replay.py --old-root <OLD_ROOT> --stage final
& <PYTHON> -B pipeline_v2/reviews/cm4_quality_q2_2b/compare.py --old-root <OLD_ROOT> --stages baseline g1fix g2 g3fix g4 g5 final
& <PYTHON> -B pipeline_v2/reviews/cm4_quality_q2_2b/coverage.py --old-root <OLD_ROOT> --stage final
& <PYTHON> -B pipeline_v2/reviews/cm4_quality_q2_2b/benchmark.py --old-root <OLD_ROOT> --stage baseline --memory
& <PYTHON> -B pipeline_v2/reviews/cm4_quality_q2_2b/benchmark.py --old-root <OLD_ROOT> --stage final --memory
& <PYTHON> -B pipeline_v2/reviews/cm4_quality_q2_2b/summarize.py
& <PYTHON> -B pipeline_v2/reviews/cm4_quality_q2_2b/fixture_replay.py --stage final
```

Các đường placeholder cần thay bằng đường dẫn đã trích dẫn đúng cú pháp PowerShell. `verify_artifacts.py` chỉ kiểm bytes của gói bàn giao, không xác nhận chất lượng ngữ nghĩa.

Muốn dựng delta từng bước, chạy `replay.py` với **từng** stage đã archive trước `compare.py`; không dùng `--snapshot` để đè checkpoint có sẵn. Muốn chấm commit mới, chọn stage mới, ghi hash và dùng `--snapshot`; không gọi checkpoint khác là baseline cũ. Dùng nguyên `score_profiles.py`/`eval_config.json` có checksum trong gói cũ. `compare.py` reset các span lệch về PENDING_MANUAL; phải đọc literal/chủ thể lại, không tự coi ghi chú review lần này là gold. Lệnh test đầy đủ gồm sáu module có prefix `pipeline_v2.experiments.context_manager_v2.tests.` liệt kê trong TEST_RESULTS.json, dùng `-B -m unittest`.

**Giới hạn và bàn giao.** Chưa có đánh giá precision độc lập mới, hội đồng nhiều thẩm phán trong corpus thực hoặc semantic citation identity/verdict. 120 án cũ thiếu ví dụ multi-panel; fixture không thay thế mẫu thật. Alias ngắn/full và reporter vocabulary hữu hạn còn bỏ sót; date-role cải thiện chỉ bằng fixture; vùng first/ending tốn byte nhưng chưa thêm observation trong bộ cũ. Chưa triển khai P1 parties/author hay suy court. Không tuyên bố profile đầy đủ hoặc cho phép conclude/giảm unresolved. AG có thể chấm riêng đúng commit đã chốt bằng tập mới khi được giao; đây không phải authorization inference/deploy/campaign.

Không có blocker code/test/push được biết khi chốt local; đánh giá độc lập mới vẫn pending ngoài phạm vi Codex. Hướng tiếp theo cần được giao riêng là kiểm precision và hiệu quả từng trường trước Q2.3; chưa có DTO/model payload/context injection. **Dừng sau Q2.2b.**
