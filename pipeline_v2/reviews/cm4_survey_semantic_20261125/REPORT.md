# Rà soát ngữ nghĩa survey 021095.txt — 25/11/2026

**Kết luận:** survey đã hoàn tất về trạng thái/coverage, nhưng queue nguồn chưa đạt nghiệm thu ngữ nghĩa. Có lỗi chọn mệnh đề, bỏ phần test pháp lý, tách câu áp dụng vào vụ án thành query độc lập, và sai attribution. Không đồng nhất 58 permit với 58 authority đúng hoặc 100% assessed với semantic completeness.

Chỉ audit survey đầu tiên, closure T142/seq557 của `cache/cm4-survey-budget-final-20261125`. Snapshot read-only thấy ledger tới seq1090: T276 đã admitted nhưng chưa có receipt. T276 thuộc retrieval và không làm thay đổi survey đã seal; audit không chờ, kill, resend hay tác động call đó. Không kiểm semantic các case được select ở pha retrieval.

Nguyên văn: `data/task1_train_files_2026/cases/021095.txt`, SHA256 `a2d761afdaad90294cd8cc595dee8c3d2229902c8b0b0570beea04b6be2da3bf`. `[n]` bên dưới là số đoạn in trong án; internal paragraph handle có thể lệch, ví dụ p000019 chứa [18]. Byte offsets dùng UTF-8 `[start,end)`.

Main đọc artifact/code và nguyên văn; hai reviewer read-only kiểm độc lập toàn bộ 59 positive primary rows và 142 negative rows. [Script tái hiện](audit_survey.py), [summary](summary.json), [202 decisions với nguyên văn và query frozen](decisions.json). 171 primary/support spans có text đã được Main kiểm khớp nguồn; 58 query hashes khớp closure. Đây là human review/model-output audit, không phải gold hay inference mới.

## 1. Survey đã hoàn thành được gì

| Chỉ số survey | Kết quả |
| --- | --- |
| Controller requests | 142: 136 success, 6 malformed |
| Actions accepted | 135 batch assessments + 1 complete_source_survey |
| Coverage canonical paragraph domain | Assessed/exposed 48.346/48.346 byte; skipped/unassessed 0 |
| Gate rows | 58 approved, 1 grouped, 142 screened/no_search, 1 superseded |
| Closure retrieval permits | 58, không phải số distinct cases |
| Input/output token, gồm malformed | 794.926 / 27.818 |
| Input/request min/median/max | 2.917 / 5.450 / 7.451 |
| Provider / transport time | 3.498,504 / 3.900,057 giây |
| First admission → closure | 4.019,021 giây (~67 phút), không gồm startup trước admission |
| New provider calls do audit | 0 |

Coverage là trên 48.346 byte của paragraph domain, không phải mọi byte trong raw file 48.635 byte. Trần 8.500 token không bị chạm trong survey này. Điểm tắc metadata trước T130 ở pilot cũ đã vượt được; không có cơ sở gọi đây là full-run speedup vì run trước dừng ở 82% và hai run khác action.

Survey tìm được các cụm nguồn quan trọng: standard of review, supplementary/reply affidavits, disclosure/cross-examination và Walker/Cote/Eli Lilly/Visx/Hayden cùng các nguồn có tên bị masked. Phần nền thủ tục, motions và facts ở nhiều đoạn được loại hợp lý. Một số attribution lưu đúng party/quoted_source. Không kết luận model sai toàn bộ.

## 2. Thiếu phần thiết yếu của legal test trong query đã seal

### Cote [73]

- T093, `gate-e389391ca5371903a8227617`, primary `[35751,36035)`: câu dẫn nói **three tests**, nhưng chỉ giữ câu hỏi 1, thông tin có sẵn trước cross-examination hay không. Root có citation `124 F.T.R. 251` và group member câu justice `[35621,35751)` được thêm từ T095.
- T096: `gate-e986b62246a24ed90e9907b1` `[36035,36119)` và `gate-d07080e917bf52d3d51a335e` `[36119,36292)` bị gán facts/no_search. Nguyên văn là câu hỏi 2 về **relevance**, câu hỏi 3 về **serious prejudice**. Đây là tiêu chí pháp lý, không phải facts đang được chứng minh của vụ án.
- Hai tiêu chí không có trong root query/support, cũng không có exact phrases trong 58 query khác.

Không cần ba search riêng cho ba tiêu chí; cần giữ đầy đủ test trong một need/group phù hợp. Citation Cote vẫn còn, vì vậy điều này **không chứng minh đã bỏ mất case Cote hoặc mất gold recall**.

### Eli Lilly [75]

- T098, `gate-416c14532b4cd65d6475197d`, `[37044,37126)`: primary chỉ có câu dẫn Eli Lilly và **a. interests of justice**.
- T101, `gate-df9d356ae003fc56fa788429`, `[37126,37285)`: **b. assist the Court in its final determination** và **c. substantial or serious prejudice** bị gọi là procedural criteria, facts/no_search.
- b/c không được giữ trong query/support, không xuất hiện nguyên văn trong 58 closure queries. Eli Lilly vẫn được nhận diện qua các query khác; chưa suy ra retrieval miss.

Đối chiếu pilot trước metadata-budget (`cm4-host-fixes-pilot-20261125-002954`): Cote test 2/3 khi đó là positive grouped và giữ đủ, còn Eli Lilly b/c đã bị no_search ngay ở run đó. Vì vậy có biến thiên kết quả, nhưng **không thể quy mọi lỗi cho lần compact mới**, cũng chưa có paired inference chứng minh chất lượng giảm/giữ nguyên.

## 3. Query gãy giữa từ và mất điều kiện ở [95]

- T125: host đưa raw `[43949,44973)` theo cửa sổ 1.024 byte. Model chọn `.s4`, `context_complete=true` trong raw action, tạo `gate-c6940265dc8af1c88b0da927` `[44650,44973)`.
- Query frozen kết thúc **“could have be”**. T126 cấp `[44973,45046)` bắt đầu **“en made available at an earlier date, nor unduly delay the proceedings…”**. Model cho `gate-28e2af4a96d4d36d80097f15` facts/no_search vì nó là fragment.
- Đây là cửa sổ đọc cắt giữa từ cộng với model chấp nhận fragment; không phải embedding normalization cắt query. `fit_query_permits` chỉ partition group quá dài, không cắt raw text; không positive row nào có `embedding_split_from`. Query lớn nhất chỉ 179/448 embedding tokens.
- Nội dung đầy đủ của quy tắc Hargrave đã có ở [21], `gate-94145dc5a665ccc3d9113d5b` `[10015,10448)`. Vì vậy đây là **local query hỏng và trùng nghĩa**, không chứng minh authority đó bị mất hoàn toàn.

Fitter mới ngăn co budget-created prefix xuống codepoint nhưng full requested window 1.024 byte vẫn có thể kết thúc giữa từ; syntactic candidate policy không tự xác nhận mệnh đề pháp lý hoàn chỉnh.

## 4. Query thừa và drift sau protocol repair ở [99]

| Turn | Gate | Bytes | Frozen query thực tế |
| --- | --- | --- | --- |
| T135 | `gate-35629d6ad7a8d5880da0c958` | `[46128,46237)` | Cho phép affidavit sau cross-examination sẽ gây prejudice cho Respondent trong vụ này |
| T136 | `gate-aed9f9ed7cb1c8b3a81c3409` | `[45949,46128)` | Affidavit không giải thích vì sao thông tin chưa được nộp trong original evidence |
| T137 | `gate-a3c3bbbd56dcf829bc39b5a5` | `[45890,45949)` | `[99] This issue is determinative of the appeal before me.` |

Cả ba reason nói tìm quy tắc disclosure của Lemieux, nhưng query chỉ chứa facts/application của A và **không có citation/typed support**. Đây là model chọn trực tiếp, không phải host tự tạo ba query từ một mệnh đề.

T130/T132/T134, model ban đầu còn có negative item giải thích phần còn lại là facts/own reasoning. Các batch bị reject vì `.remaining_visible` chồng với positive item trong cùng batch. Sau correction, model bỏ negative item rồi phê duyệt các câu trên. Có bằng chứng semantic decision thay đổi sau repair; chưa có counterfactual để quy nguyên nhân duy nhất cho một prompt/guard.

Các malformed survey khác: T092/T094 ở Cote và T099 ở Eli Lilly, cùng vấn đề batch overlap. Host chặn ghi bẩn đúng về protocol, nhưng correction thành công không bảo đảm model giữ nguyên ý nghĩa quyết định ban đầu.

Các permit yếu khác: T004 `[2403,2461)` chỉ là Rules 51/312 / Federal Court Rules; T105/T106 ở [78] tách lịch sử motion/extension thành query Hayden. T030 ở [22] tách riêng câu Respondent đã served/filed affidavit nằm trong quotation; ở đây không thể nói câu không thuộc B, nhưng nó không đủ legal proposition/citation để coi như một nhu cầu nguồn độc lập.

## 5. Attribution và contract của signal

Ít nhất tám primary texts nói rõ Applicants/Respondent nhưng raw reply lưu `attribution=court`: T022 [18], T043 [31], T069 [52], T071 [54], T075 [57], T087 [68], T100 [75], T105 [78]. Đây không phải host tự gán. Model cần phân biệt lời đương sự, quotation của một authority và finding của deciding court; nhãn sai chưa tự chứng minh chọn sai B.

Có 15 approved decisions yêu cầu `signal_ref`, nhưng cả 58 approved đều lưu `signal=null`. Code `evaluate_bound` gọi legacy scaffold với `decision=need_more_context`; `evaluate` chỉ bind signal khi decision là search_needed. `query_text` chỉ nối proposition và typed citation/group_member supports.

Đối chiếu signal với raw source và frozen query: 8/15 là citation cue, **chỉ một citation cue thực sự không có trong query**: T023, `gate-e2865445a2d09c6e5728d95a` `[7829,7999)` yêu cầu signal `[8430,8442)` = `315 N.R. 175`. Bảy citation khác đã nằm trong primary hoặc typed support. Trong bảy sentence signals, chỉ signal Lemieux của T137 khác primary và vắng query. Không được suy 15 signal null thành 15 citation bị mất; không tự biến mọi signal thành typed citation.

Đây là contract/interface cần làm rõ hoặc sửa: trường được offer và nhận nhưng không lưu nội dung model đã chọn. Nó tách biệt với việc model chọn sai span ở các ví dụ trên.

## 6. Cơ chế cần ưu tiên cải thiện

T096/T101/T126 chỉ đưa residual raw; không giữ lead-in Cote/Eli Lilly/Hargrave trong nguyên văn hiện tại. `source_gate_permits={}`, excerpt `structure=[]`; needs browser vẫn ở offset0 với năm mục không liên quan đoạn đang đọc. Logical scope đúng về bytes không thay cho ngữ cảnh ngữ nghĩa mà model nhìn thấy.

Giả thuyết có evidence: chuyển sang earliest unsettled byte làm model mất nguồn và đầu bài test vừa đọc. Điều này phù hợp với các misclassification, nhưng chưa có controlled inference chứng minh quan hệ nhân quả. Metadata compact không phải nguyên nhân duy nhất được xác lập.

Ưu tiên đề xuất, **chưa sửa trong audit này**:

1. Giữ một vùng nguyên văn ngắn có lead-in/authority và quyết định gần nhất khi đọc tiếp cùng legal unit; phân biệt reread context với new assessed coverage. Không đưa toàn lịch sử trở lại prompt.
2. Cho model giữ đủ proposition + điều kiện/ngoại lệ/test trong một need/support/group; không chữa bằng cách mở một search cho từng tiêu chí. Model xác nhận semantic scope; host giữ provenance.
3. Làm rõ batch remainder semantics và correction feedback để negative của model không bị mất sau sửa overlap. Không tự chấp nhận batch lỗi hoặc tự phán ngữ nghĩa phần còn lại.
4. Giữ boundary đọc ở từ/câu phù hợp và đánh dấu phần cuối cửa sổ bị cắt; đừng offer mid-word suffix như một proposition hoàn chỉnh.
5. Làm rõ `signal_ref` so với typed supports và kiểm round-trip model choice → canonical decision → frozen query.

Không tự gom năm permit ở [18]: hai khối quotation cạnh nhau và tên bị suppressed chưa chứng minh cùng decision. Các nhắc lại Visx/Eli Lilly/Hayden là ứng viên để model xem xét grouping theo authority và scope, không phải quy tắc host tự gom từ khóa/citation.

Chưa đánh giá semantic các selected B, chưa tính precision/recall/F1 và không có kết luận noninferiority. Audit không sửa production, plan, ledger, source, closure, manifest, receipt hay STOP file.
