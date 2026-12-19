# Q3.1.2 — Source-bound Review advisory, offline

Kiểm ngày 19/12/2026. Nhánh `codex/review-quality`, base `4db58d34b696e0f05c1fdc7eee574fe72489ac8c`; hướng dẫn main `787116c`, phần Prompt Codex Review của `CM4_R32A1_Q312_FOLLOWUP.md`, mục 6.8 và kế hoạch R3.2 gốc. Main giao implementer module mới và tester độc lập; Main phụ trách exporter, đo lường và báo cáo. Không merge main hoặc phụ thuộc Retrieval.

**Hoàn tất nền offline và kiểm quyền từng span; chưa chứng minh chất lượng ngữ nghĩa hoặc giảm cảnh báo dư trên TP.** Thêm `cm4_q312_review`, không sửa Q3.1/Q3.1.1, Source Index hoặc runtime. Giữ `ADVISORY_ONLY`, không verdict, không quyền conclude, không inference/retrieval/tokenize/service/GPU/deploy/campaign/pins. Đóng hướng bỏ trực tiếp 12 thao tác; tiếp tục hoãn60 contract-change và303 redesign.

## Nguyên nhân grant candidate case bằng 0

Q3.1.1 exporter và validator chỉ hỗ trợ observed proof của `read_query_citation_context`; do đó không thể xuất candidate bounded grant dù frozen payload có offer candidate attribution. [GRANT_TRACE.md](GRANT_TRACE.md) lần producer, frozen tool enum, reading options, apply và receipt; phân biệt thiếu quyền, chưa xuất được, quyền khác loại và quyền span xác minh được. Không suy quyền từ hit_ref/open_ref/text/preview hoặc đọc ở thời điểm sau.

Q3.1.2 đối chiếu lại cùng **473 admissions**, frozen wire/manifest bằng Q3.1.1, giữ 2.911 evidence rows. Năm ledger SHA trước/sau không đổi. Chỉ thêm capability có tool enum và reading option thực sự trong cùng payload, bind case/role/source/episode/need/cutoff. Grant dùng **current `span_bytes`**, tuyệt đối không mở rộng tới `requested_span`. Requested span chỉ giúp chọn visible evidence cùng nguồn liên quan tới offer; không tạo quyền đọc. Không copy receipt hoặc trạng thái tương lai.

| Chỉ số | Q3.1.1 | Q3.1.2 |
| --- | ---: | ---: |
| Query case bounded grants | 925 | 6.301 (925 kế thừa +5.376 offer mới) |
| Candidate case bounded grants | 0 | **442** |
| Episode có candidate bounded grant | 0 | **442/473** |
| Candidate case duy nhất có bounded grant | 0 | **327** |

Các grant là các offer theo episode, không phải quyền hoặc bytes duy nhất toàn run. 443 query episode và442 candidate episode có VERIFIED capability; 443 candidate episode còn có OTHER_TYPE literal paragraph/focus route. 406 query episode có ít nhất một option UNEXPORTED vì thiếu bound menu/source phù hợp; có thể đồng thời có VERIFIED option khác. 30 episode mỗi role không có supported offer trong exported schema. NO_PERMISSION chỉ có nghĩa trong exported capability scope, không phủ nhận mọi quyền runtime.

`read_case_passages` paragraph/focus vẫn OTHER_TYPE: host literal navigation dùng marker bracket riêng, Source Index có parser marker rộng hơn. Không chuyển sự hiện diện tool thành quyền đọc toàn source hoặc giả lập backend focus search. Đề xuất pinpoint chỉ hợp lệ nếu span đã định vị nằm hoàn toàn trong bounded grant được chứng minh riêng.

## Source Index, chủ thể và tầng xử lý

341 nguồn, **13.970.805 bytes**, tất cả khớp source hash frozen evidence, không multi-version/missing/mismatch. Inventory chỉ đọc các case đã xuất, không scan nguồn để tìm evidence mới. CLI kiểm root/path/hash; mỗi visible excerpt đối chiếu literal source bytes trước tạo feature. Equal length không đủ. Full source dùng CPU structure/hash/offset metadata, không dùng nội dung chưa hiển thị để tạo signal hoặc xuất advisory.

Resolver tái dùng Q2.1 Source Index, build lazily và reuse trong batch; bind case/hash/source version, giữ UTF-8 offsets. Tách locating metadata khỏi permitted read. Paragraph thiếu marker, số trùng, heading không marker, range không hợp lệ, subject khác/không rõ hoặc quotation ownership chưa xác minh trả UNKNOWN kèm lý do, không tự chọn occurrence. Fixture kiểm cả tiếng Pháp/range en-dash và quote. Marker index không phải semantic paragraph ownership.

Automatic pinpoint chỉ nhận adjacent explicit self-reference hoặc một neutral citation literal trong query clause khớp **labelled candidate own header** đã hiển thị tại byte0. Không dùng case ID gold; bare/quoted citation hoặc nhiều header không xác lập bridge. `cue_ref/bridge_refs` giữ nguồn visible hai phía. Đây là locator cú pháp, không citation identity verdict. Human targets/signals có nhãn riêng; historical export không có human annotations.

Giữ mọi cue, thêm feature provenance để phân biệt labelled decision date/reporter year, signature/quoted judge, present-court/other-court adoption. Không dùng regex làm hard reject. `adopted_quote` thêm dạng inflection, làm cue tăng từ1.041 lên**1.056**; đây không phải số lỗi phát hiện. Các phân loại vẫn yêu cầu context và giữ semantic identity UNKNOWN. Warning nhóm theo role/case/hash/target, giữ toàn bộ `reason_refs` và `raw_warning_count`; read intents trừ phần đã hiển thị và dedup span theo source. Không cache verdict theo candidate case.

[STAGE_COVERAGE.csv](STAGE_COVERAGE.csv) xuất cue → target → grant → unseen spans → final suggestion; [EPISODE_COVERAGE.csv](EPISODE_COVERAGE.csv) theo episode; [CANDIDATE_COVERAGE.csv](CANDIDATE_COVERAGE.csv) theo query case–candidate case (348 cặp). [SOURCE_INVENTORY.csv](SOURCE_INVENTORY.csv) giữ source SHA; [GRANT_COVERAGE.csv](GRANT_COVERAGE.csv) giữ capability counts từng admission.

## Kết quả lịch sử so đối chứng

| Chỉ số | Q3.1.1 | Q3.1.2 |
| --- | ---: | ---: |
| Lexical/structured cues | 1.041 | 1.056 |
| Warning trước grouping | 1.041 | 1.056 |
| Warning sau grouping | 1.041 | **560** |
| Query case suggested fragments | 105 | 104 |
| Candidate case suggested fragments | 0 | 45 |
| Episode có suggestion | 52 | **111** |
| Tổng suggested fragments | 105 | **149** |
| Tổng proposed unseen bytes theo episode | 74.856 | **84.928** |
| Pinpoint targets định vị lịch sử | chưa có resolver | **0** |

1.912 stages gồm856 auto pinpoint targets đều thiếu căn cứ subject theo quy tắc bảo thủ và1.056 cue stages. 145 stage có explicit bounded context offer; phần còn lại UNKNOWN. Có17 present-court adoption cues được phân biệt nhưng vẫn cần context. 1.965 feature spans đều nằm trong visible evidence. 149 read fragments đều nằm trong grant đúng source/role/need/cutoff, UTF-8 boundary và không overlap evidence hiện thấy. Candidate45fragments/52.322bytes, query104fragments/32.606bytes. Chưa thực hiện đọc, không receipt, không tăng evidence thật.

Số warning560 là **gộp trùng cấu trúc**, không chứng minh đã bớt cảnh báo sai trên TP. Sự thay đổi query105→104 cũng không phải quality gain: chọn bounded offer và dedup khác khi đủ grant hơn; cue/reason vẫn được giữ. Unseen bytes là tổng đề xuất qua episode, có thể trùng xuyên episode, không bytes duy nhất hoặc savings. Pinpoint lịch sử0 là giới hạn thực chất: fixture cho thấy resolver hoạt động khi có subject binding, nhưng corpus hiện tại chưa vượt điều kiện bảo thủ. Không nới subject guard để đạt chỉ tiêu.

Không đọc nội dung bảng nhãn AG để tạo/tune signal; kiểm15/15 AG artifact checksum bằng opaque bytes, [INPUT_AUDIT.json](INPUT_AUDIT.json). Output đã khóa SHA trước bất kỳ label join nào. Chưa phân tích nhãn 4TP/7FP/3FN hoặc các ID được nêu trong promptAG; đó là bước AG độc lập sau bàn giao. Không có kết luận TP mới, TP mất, FN phục hồi, semantic precision/recall/F1 hoặc pinpoint accuracy. Năm FN ngoài shortlist vẫn phải tách riêng khi AG đánh giá.

## Kiểm thử và benchmark

Tester độc lập kiểm code cuối **23/23 test mới +59/59 hồi quy PASS, không skip**; kết quả chi tiết/hashes ở [TEST_RESULTS.json](TEST_RESULTS.json), [INDEPENDENT_REVIEW.json](INDEPENDENT_REVIEW.json), kiểm giao nhận ở [INVARIANTS.json](INVARIANTS.json). Suite mới gồm23 fixture tests: grants/cutoff/hash/role, source bytes, unknown taxonomy, no future-verdict proof leakage, human/auto provenance, repeated/missing markers, heading, French/UTF-8, cross-role neutral bridge, quoted third-case negative, date/judge/adoption và dedup. Tester tái hiện lỗi self-reference trong context nhắc án khác bị gán về candidate case; guard cuối sửa để giữ UNKNOWN và kiểm lại các fixture dương. CLI độc lập473episode cho cùng output checksum với Main. Hồi quy Q3.1.1/Q3.1/SourceIndex chạy riêng; fixture positives không cộng vào historical pinpoint0.

[BENCHMARK.json](BENCHMARK.json): một full batch API473, **1,930s wall /1,938s CPU**, JSON/source loading **0,220s wall**; RSS sau khoảng67,8MiB, process lifetime peak70,2MiB, bao interpreter/raw sources/input/output, không phải incremental RAM hoặc cache size. Historical pinpoint chưa resolve nên số này không đại diện throughput build index của toàn341sources. Export đối chiếu5ledger/473manifest +341sourcehash: **53,75s wall /53,19s CPU**. Không inference/tokenize/provider calls; không live latency/savings, phí lịch sử giữ nguyên.

Hash khóa: export `f4ad6b5dbf2cae7d5f653b91afcd2f7e83dfa5d7d508fd5a5e582c29be23619c`; source inventory `d1f1d6d71e6a21b7daf7d1ffa32803e63bc603b681bd8713f45c71fa67cd958e`; output `084247a0c7d950acb07eea105a0b376c13aa1dd2418f633aab3914b7b3282083`. Raw text và full output ở ignored `cache/q312_review_offline/`; Git chỉ chứa code/fixture/metadata/report. Bàn giao [AG_HANDOFF.md](AG_HANDOFF.md); không blocker code đã xác nhận, còn giới hạn semantic subject/pinpoint, independent labels và delivery proof. **Dừng sau Q3.1.2 offline.**
