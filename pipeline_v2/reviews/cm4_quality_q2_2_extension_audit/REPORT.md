# Audit mở rộng Case Profile CPU — không sửa Q2.2

**OFFLINE AUDIT COMPLETE · 16/12/2026, 22:45 ICT.** Tiếp tục `codex/review-quality` từ `f03d4a16fb017bb85fc56b03fc609018bafb9503`, theo CM4_Q22_EXTENSION_AUDIT_CODEX.md và kế hoạch mục 2–5, 8 tại main `be9ece7`. Không merge main. Chỉ thêm file trong thư mục audit này và cập nhật CM4_CURRENT.md. Không đọc tập tham chiếu, predictions, kết quả từng án, script AG hoặc gold/verdict. Bốn nguồn lịch sử duy nhất là các nguồn đã công khai trong benchmark Q2.2 của chính nhánh này.

Kết luận: first paragraph và phần judgment/signature có thể cung cấp thêm span của chính bản án, nhưng chưa chứng minh extractor lấy được đúng giá trị. Đọc body rộng mở cả nhiều bẫy. Footnote có bytes nhưng index thường mới chỉ tìm heading. Parties đầy đủ có thể thêm một khác biệt quan sát được trên fixture gần giống; tên chung hoặc phần bị che không đủ để nhận diện án. **Không có đề xuất bật tất cả vùng, không tạo extractor thay thế hoặc sửa extractor đang được AG đánh giá.**

## Phạm vi và bằng chứng bất biến

[SOURCE_PATHS.md](SOURCE_PATHS.md) ghi đường raw bytes → source store/index → prefix Q2.2 thực sự xét → lý do unknown. Prefix này kết thúc ở paragraph signal đầu hoặc stop heading/subject guard; khác với toàn vùng preamble/positional header của index. Unknown có thể do vùng không có cue, có index nhưng chưa xét hoặc bị guard; không có nghĩa dữ kiện không tồn tại.

[PRODUCTION_DIGESTS.json](PRODUCTION_DIGESTS.json) đối chiếu bytes với Git base: case_identity_profile, whole_case_source_index, evidence store, engine, prompt_profiles và action_contract đều không đổi. Extractor SHA-256 giữ **`67716af5260140ab17b4782c000fe115b902e0fb60c1a7159fa1797540da4b24`**. Mọi `audit_source` kiểm hash trước/sau. Không sửa module, API, validator, runtime test, parser, prompt, cache, model hoặc evidence tools. Metadata, source hash và refs chỉ lưu trong audit host, không gửi model.

## Thiết kế và fixture cố định

Implementer chỉ viết [audit_regions.py](audit_regions.py); tester độc lập viết fixture/kỳ vọng/test trong thư mục này. Main viết runner, microbenchmark và báo cáo. Selector chỉ nhận index và tên policy; **không nhận expected spans, fields hoặc subject labels**. Mọi selection/baseline output được fingerprint trước bước chấm annotation. Kỳ vọng là các literal UTF-8 spans do tester đặt theo source tự tạo, không lấy từ parser/index.

[FIXTURE_DIGESTS.json](FIXTURE_DIGESTS.json) giữ hai nhóm độc lập về file, không thay nhóm gốc sau khi thấy kết quả:

- **A, nhóm đầu:** 6 nguồn EN/FR/song ngữ, 42 quan sát = 29 own, 12 foreign traps, 1 ambiguous. Hash `22898e41927bbd857918993dbc73d4957ed9bd7a689f3f123f267e6641a96860`. Bao gồm marker không theo dạng index hỗ trợ, caption nhiều bên/tên che, body cấp dưới, lời bên tranh tụng, quoted judge, ngày hành chính và các candidate case gần giống.
- **B, nhóm bổ sung phát triển:** 4 nguồn, 41 quan sát = 30 own, 10 foreign traps, 1 ambiguous. Hash `0bde20806fbcb2b570225fcf94d38982dcc852d7f2027bd8a5ea3bb6bbdaefac`. Thêm sau khi review nhận ra nhóm A chưa tách được lợi ích khi marker chuẩn được nhận diện, và thiếu đối chứng footnote own/foreign cũng như homonymous organization thật trong cặp. B có EN/FR `[1]/[2]`, panel/author khác nhau, judgment/signature/editor, own identity note/third-case footnote và cặp cùng Orion Services Ltd. đổi vai trò/địa chỉ. **B được cố định trước lần đo B; không phải tập held-out hoặc precision độc lập.**

Các sửa protocol trước lần đo đầu chỉ sửa ID/role fixture cho đúng API và cách đặt tên date kinds. Nhóm A giữ nguyên bytes/hash khi đo B. Một lỗi cờ hiển thị trong runner (chỉ nhận chuỗi SUPPRESSED, chưa dùng fixed visibility cho tên dạng `C*****`) được sửa, rồi chạy lại A: assertions xác nhận selections và baseline fields không đổi. Không phục hồi ký tự bị che. Hai lần gián đoạn automatic approval review vì workspace hết credits không thực thi lệnh bị chặn; resume từ artifact sau yêu cầu tiếp tục của người dùng.

Policy khảo sát, **không phải policy trích giá trị**:

| Policy | Vùng thêm vào prefix Q2.2 thực sự xét |
|---|---|
| header | Không thêm; đối chứng scope, kèm output Q2.2 nguyên trạng |
| header_first | Paragraph signal đầu; thiếu marker dùng first non-whitespace partition và ghi cờ không phải semantic first paragraph |
| header_body | Mọi paragraph block được index; block cuối có thể nuốt footnote/footer, không đồng nghĩa body đã phân loại đúng |
| header_ending | Judgment/signature/footer cues và neighborhood partition `before=0, after=1` |
| header_footnote | Các footnote cue spans hiện có, không tự mở rộng qua annotation |
| combined | Union có chọn lọc first + ending + footnote; không bao gồm broad-body variant |

Byte hợp nhất theo nguồn, không nhân đôi khoảng chồng lấn/adjacent. Mỗi expected span chỉ hit khi **toàn bộ** span nằm trong union, không tính overlap đơn lẻ. Thiếu marker/cue, broad partition fallback, duplicate marker, nested/overlap và UTF-8 boundaries đều được ghi hoặc kiểm. `region_recognized` đòi cue đúng loại vùng, không chỉ một sentence/paragraph chứa bytes.

## Kết quả tiếp cận và bẫy

Nhóm A: [REGION_MATRIX.csv](REGION_MATRIX.csv), [FIXTURE_RESULTS.csv](FIXTURE_RESULTS.csv), [RESULTS.json](RESULTS.json). Nhóm B giữ riêng: [matrix B](recognized_regions/REGION_MATRIX.csv), [rows B](recognized_regions/FIXTURE_RESULTS.csv), [results B](recognized_regions/RESULTS.json). Tổng 83 quan sát /498 rows policy, không coi 498 là 498 mẫu độc lập.

| Vùng thêm | A: byte tăng | A: own span thêm / foreign traps thêm | B: byte tăng | B: own span thêm / foreign traps thêm |
|---|---:|---|---:|---|
| First paragraph | 299 | 0 /6 | 242 | 6 /0 |
| Body blocks | 299 | 0 /6 | 882 | 10 /8 |
| Judgment/signature ending | 436 | 6 /0 | 701 | 12 /2 |
| Footnote cues | 0 | 0 /0 | 29 | 0 /0 |
| Combined targeted | 735 | 6 /6 | 943 | 18 /2 |

Own-span denominator A=29, B=30; header đã chạm 14/29 và 8/30 tương ứng. “Own” gồm cả signature_date và audit cues, **không phải tất cả là P0 identity facts mới**. Ở B, first thêm 6 own identity-field spans, ending thêm 10, combined thêm 16; trong đó potential unknown-field evidence là 5/9/14 theo metadata annotation, không phải số giá trị đã khôi phục. Counts field-level này không dùng để suy alias hoặc ngày từ chữ ký.

**MEASURED/SIMULATED access:**

- A dùng `1.`/`(1)` ở thân văn bản nhưng có `[1]` ở footnote. First paragraph API có thể trỏ tới footnote; đọc thêm 299 bytes chạm 6 bẫy, không thêm own span. B có marker chuẩn nên first chạm 6/6 own first-paragraph spans. Không gộp hai nhóm để gọi first policy luôn tốt hoặc luôn lỗi.
- B body chạm own panel cùng lower-court/quoted-other-judge traps và cả footnotes qua broad paragraph blocks. Có bytes không chứng minh nhận diện footnote đúng hoặc chủ thể đúng.
- B ending chạm 8/8 judgment spans, 4/4 signature spans và 2/2 administrative footer spans. Panel membership, judgment author, signer và editor là các vai trò khác nhau; không đưa mọi tên cuối văn bản vào judges.
- B footnote policy chỉ lấy hai heading (29 bytes), **0/4 nội dung footnote tham chiếu**. Entries `[1]/[2]` không được footnote-entry cue hiện tại bao phủ; chúng vẫn có trong partition và broad body có thể chạm. Không sửa parser/index để tăng số ở audit này.

Ba nhóm disposition ở header rows: A có 23/42 vùng không có cue đúng loại, 7 indexed nhưng ngoài scope Q2.2; B tương ứng 11/41 và 23. Phần còn lại là vùng scope header hoặc annotation ambiguous. Có 0 foreign observation bị baseline field ref bao phủ trong fixture này; điều đó **không chứng minh Q2.2 không gán nhầm trên corpus**. Baseline chỉ có 3 observation-ref matches trên cả hai nhóm, trong đó 2 observation được tác giả fixture gắn ambiguous. Fixture không cung cấp scalar `expected_value`, nên `baseline_value_match` là null, không phải một phép đo value accuracy.

**Giới hạn annotation cần giữ cùng kết quả:**

- A `en_header_date_conflict`: header ghi decision date 5-Apr, signature ghi signed date 6-Apr. Hai date kinds khác nhau, **chưa phải mâu thuẫn decision date** hoặc foreign-subject error. Không dùng cờ ambiguous để kết luận extractor sai.
- B header 1-Feb so với own assertion “judgment delivered” 2-Feb là hai khẳng định ngày quyết định khác nhau cần giữ provenance; khác với signed date 3-Feb. Chưa tự phân xử khẳng định nào đúng.
- B `en_footnote_own_identity_note`/`fr_footnote_own_identity_note` được annotation đặt field `case_aliases`, nhưng nguyên văn là identity/date note, **không phải literal alias**. Chỉ dùng như span reachability; loại khỏi kết luận lợi ích alias-value hoặc lỗi extractor. Không đổi annotation sau đo để làm số đẹp hơn.

Không triển khai bước trích giá trị cho vùng mở rộng. Vì vậy số giá trị P0/P1 mới thực sự trích đúng, precision/recall và false-attribution của một extractor mở rộng đều **UNKNOWN**. Baseline field-ref coverage, region reachability và extraction correctness là ba đại lượng khác nhau.

## Bốn nguồn phát triển lịch sử đã biết

Chỉ đọc raw path/hash/version trong BENCHMARK Q2.2 đã công khai; không mở lại predictions/verdict/AG scripts. Hash raw phải khớp trước dùng. Tổng 63.025 bytes; scope header Q2.2 thực sự xét chỉ 397 bytes. Không có gold/annotation lịch sử mới để chấm value accuracy.

| Nguồn | Header bytes | First tăng | Body tăng | Ending tăng | Footnote tăng | Combined tăng |
|---|---:|---:|---:|---:|---:|---:|
| 024310.txt · query case | 0 | 146 | 1.844 | 213 | 92 | 375 |
| 053591.txt · query case | 73 | 506 | 12.790 | 157 | 0 | 663 |
| 030760.txt · candidate case | 71 | 513 | 21.800 | 248 | 0 | 761 |
| 086229.txt · candidate case | 253 | 328 | 22.450 | 1.583 | 50 | 1.927 |

**MANUALLY_VERIFIED source reading, không phải đáp án AG:** first paragraph 024310 có Richard J. và ngày reasons delivered orally; cần giữ date kind oral delivery, không tự biến thành decision date. First paragraphs 053591/030760/086229 có current judge nhưng cũng có ngày quyết định hành chính bị review (2009/2007/1993). Không lấy ngày sau chữ “decision” gần nhất làm ngày bản án. Beaudry/Lagacé đã có ở baseline header; thêm một span trùng tên có thể củng cố nguồn, không mặc nhiên thêm một identity fact mới. 024310 body có viện dẫn Teitelbaum và footnote nguồn khác; ending có `Editor:`. 086229 footnote nói về quyết định Finnerty và lập luận counsel, không phải ngày quyết định own case. Các ví dụ làm rõ nguy cơ, không mã hóa ngoại lệ theo ID.

## Parties: lợi ích quan sát được và abstain

[PARTIES_RESULTS.csv](PARTIES_RESULTS.csv) có 5 scenario rows ×3 access policies nhưng chỉ **3 cặp duy nhất**; hai scenario dùng cùng base/variant. [Party rows B](recognized_regions/PARTIES_RESULTS.csv) thêm một cặp cùng Orion Services Ltd., vai trò/địa chỉ đảo và `context_required`. Không đếm scenario/policy lặp thành cặp độc lập.

So baseline là so các **giá trị profile đang có** bỏ ref/hash/ID, rồi so fixed full party name+role facts do tester ghi, chỉ khi caption support span nhìn thấy. Không parse tên mới, khôi phục phần che, làm coreference hoặc trả verdict.

- A có **1 cặp duy nhất** cùng baseline facts mà full party facts khác nhau; caption đã nằm trong header nên lợi ích giả lập không đòi thêm byte nguồn. Prairie Bank Ltd. trùng cả hai, respondent Cedar/Cobalt khác. Shared party một mình không giúp phân biệt. Cặp còn có neutral citation giống nhau do thiết kế fixture: đây là kiểm tra dữ kiện bổ sung/va chạm, **không phải bằng chứng hai án thật được phân biệt đúng** hoặc được phép bỏ qua citation bất lợi.
- Cặp tên `C*****` phải abstain exact-name matching; role/caption thiếu cũng phải abstain. Baseline citation của cặp này vốn đã khác, không tính thành gain chỉ nhờ parties.
- Hai scenario multi-party/homonym của A không có fact metadata đầy đủ để lượng hóa, và cặp ghi homonym không thật sự có cùng tên tổ chức. Giữ như giới hạn của fixture gốc, không nhận là hai thành công. B bổ sung cặp có cùng tên tổ chức thật trong fixture và vai trò/địa chỉ đổi: có khác biệt literal role-aware, nhưng context vẫn cần; không kết luận khác hay cùng identity. Không coi thứ tự caption thay đổi là khác án.

Đây là **SIMULATED distinguishing features**, không precision thật, không TP phục hồi hoặc tiêu chí select/reject candidate case. Parties đáng thử như bằng chứng có nguồn khi caption đầy đủ/đúng vai trò; common organization, suppression, appellate role hoặc mâu thuẫn mạnh phải giữ uncertainty và cả chứng cứ bất lợi.

## CPU và byte cost

Single-pass JSON tách dựng index, baseline profile, selector từng policy và byte-copy; các selector CPU mẫu đơn phần lớn 0 do đồng hồ Windows. [benchmark_cpu.py](benchmark_cpu.py), [CPU_BENCHMARK.csv](CPU_BENCHMARK.csv) và [JSON](CPU_BENCHMARK.json) đo thêm 1000 selector calls/policy trên index tái dùng của 14 nguồn, **84.000 calls CPU local**, không build profile mở rộng và không thêm cache production. Kết quả selection phải bằng artifact single-pass. Source/index/profile build và byte copy không nằm trong selector-only microbenchmark.

| Phương án | CPU selector: tổng 4 mean/case lịch sử (ms) | Wall: tổng 4 mean/case (ms) | Byte tăng tổng trên 4 nguồn |
|---|---:|---:|---:|
| Header | 0,1875 | 0,1706 | 0 |
| First | 0,2031 | 0,1993 | 1.493 |
| Body | 1,0469 | 1,0671 | 58.884 |
| Ending | 0,3125 | 0,3230 | 2.201 |
| Footnote | 0,2031 | 0,1928 | 142 |
| Combined | 0,3594 | 0,3716 | 3.726 |

Đây là tổng 4 mean/case, không latency của một query case hoặc wall time campaign. Mỗi cell chỉ một block, policy order cố định, ảnh hưởng warm-up/GC và CPU quantization ~15,625 ms vẫn còn; không diễn giải chênh rất nhỏ như tối ưu đáng tin. Body đụng nhiều block/bytes nên chi phí lookup tăng rõ trong nhóm này. CPU logic subject checking/value extraction tương lai chưa được viết nên **chưa đo**; không coi selector rẻ là extractor đủ an toàn. Byte là host access giả lập, không model-delivered coverage, token/cost inference hay tiết kiệm live.

## Ưu tiên và phạm vi có thể giao sau

| Ưu tiên/field | Lợi ích và điều kiện | Nguy cơ/abstain | File dự kiến nếu được giao riêng |
|---|---|---|---|
| 1 · First paragraph judges/court | Own self-introduction có nguồn; nhất là preamble rỗng. Xác minh marker/domain và subject trước | First literal marker có thể là footnote; date cạnh đó thường administrative. Không dựa regex date gần nhất | case_identity_profile.py hoặc helper extractor; tests/test_case_identity_profile.py |
| 1–2 · Caption parties ở host | Full name+role rõ, dùng để bổ sung/challenge giả thuyết hiện có; có thể không cần thêm bytes | Suppressed, common names, order/appeal/homonym và citation conflict chưa rõ: abstain identity | case_identity_profile.py và validator/P1 contract version mới; test riêng, chưa bật |
| 2 · Judgment author/panel | Targeted declaration rõ own reasons/panel, giữ author riêng membership | Quoted judge, for-the-Court signer/editor không tự là toàn panel hoặc tác giả; không lan negative | Extractor/validator host + fixture subject và conflict |
| 2 · Decision date/year | Chỉ statement rõ về own decision; year dẫn xuất giữ cùng evidence | Signed/heard/edited/served/admin dates khác kinds; mâu thuẫn cùng field/subject giữ cả nguồn, không tự chọn mới nhất | Profile extractor/validator và date-kind/subject tests |
| 3 · Footnote | Có thể chứa nguồn own case, nhưng cần entry span thực sự tra được trước | Current cue có thể chỉ heading; third-case/admin/counsel note rất phổ biến, alias annotation chưa đủ | Nếu cần: whole_case_source_index.py + tests/test_whole_case_source_index.py theo authorization/version riêng; không sửa trong audit |
| Không mở mặc định · Whole body | Dùng để xác minh giả thuyết cụ thể có cue và provenance | Thêm nhiều traps/bytes, không có lợi ích correctness đã chứng minh | Chưa đề xuất consumer/tool/prompt changes |

Trước bất kỳ thay đổi sau: mỗi value cần field + subject + date kind/role + exact source ref; chỉ tạo conflict khi cùng field và cùng subject, không trộn signer date với decision date. Không thay writer snapshot, receipt, pending gate hoặc quyền conclude. Nếu cần sửa Q2.2 sau đánh giá AG, phải commit/version riêng và kiểm độc lập mới; audit này không tự dùng kết quả AG để sửa. Q2.3 vẫn chưa giao.

## Kiểm thử, lệnh tái hiện và điểm dừng

Tester độc lập **8/8 PASS**, 0 failure/error/skip; kiểm fixture digest/exact UTF-8 spans, production digest/base values, annotation-blind selector, union không nhân bytes, missing marker/fallback, party scenario và supplemental artifact. Reviewer độc lập xác nhận 6/42/252 và 4/41/246 source/observation/row counts, hashes và byte totals. Main kiểm outputs/provenance/link/diff; không cần sửa hoặc chạy lại runtime test để làm audit pass.

```powershell
$python = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
$audit = 'pipeline_v2/reviews/cm4_quality_q2_2_extension_audit'
& $python -B "$audit/run_audit.py" --expected-fixtures-sha256 22898e41927bbd857918993dbc73d4957ed9bd7a689f3f123f267e6641a96860
& $python -B "$audit/run_audit.py" --fixtures "$audit/fixtures/recognized_regions.json" `
  --expected-fixtures-sha256 0bde20806fbcb2b570225fcf94d38982dcc852d7f2027bd8a5ea3bb6bbdaefac `
  --skip-history --output "$audit/recognized_regions"
& $python -B "$audit/benchmark_cpu.py"
& $python -B -m unittest discover -s $audit -p test_extension_audit.py -v
```

Runner chỉ nhận fixture trong thư mục fixtures riêng và ghi output trong audit directory; raw lịch sử thiếu báo missing, hash sai dừng. [FIXTURE_DIGESTS.json](FIXTURE_DIGESTS.json) là checksum tái hiện fixture local, không phải campaign pins/seal/READY. Dữ liệu nhỏ chỉ có fixture tổng hợp, spans/host metrics, không copy full corpus hoặc ledger. Không claim precision trên nguồn độc lập; không inference/retrieval/deploy/prepare/pin/seal/migrate/resume, tổng remote calls/tokens/cost mới = **0**. Không blocker thực thi còn lại; coverage/annotation/value-correctness giới hạn được giữ rõ. **Dừng trước sửa Q2.2 và Q2.3.** Commit/push thực tế báo trong bàn giao chat.
