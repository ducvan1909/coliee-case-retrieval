# Review suy luận từ actual wire — 06/12/2026

Reviewer `/root/audit_fresh_decisions` (`tester_advanced`), read-only; Main ghi lại báo cáo. Reviewer đã đối chiếu 16 select với `request_admitted.payload`, manifest và success receipt trong SQL tails. Không dùng `terminal-review.source_records` để giả định mọi đoạn đều visible; không gọi provider. Đây là review 16 positive và một số negative, không phải semantic accuracy của 211 quyết định.

## Phân loại 16 positive decisions

| Candidate case | Số positive | Phân loại bảo thủ |
|---|---:|---|
| 030760 | 1 | Gold hit, bridge Lagacé 2008/quoted passage có cơ sở |
| 038147 | 1 | Gold hit, inner Harrington 2007/citation và đoạn [1] có cơ sở |
| 050745 | 2 | Near duplicate của 030760; không tự gọi là authority sai vì file ngoài gold |
| 038483 | 2 cho Level | Level/medical-report context có cơ sở, không kết luận nhãn sai chỉ vì ngoài gold; pinpoint nguồn còn mơ hồ |
| 001136 | 2 | Lỗi suy luận rõ: Kelen đang trích lời Décary nhưng bị coi là authority Décary |
| 060350 | 1 | Lỗi suy luận rõ: Layden-Stevenson dẫn FCA không chứng minh candidate chính là authority được query case dẫn |
| 094029 | 1 | Lỗi suy luận rõ với visible header; đồng thời final passage thiếu quote lead-in |
| 038483 | 1 cho query case [17] | Lỗi suy luận rõ: citation 2004 nhưng candidate 2008; gán facts query case cho authority |
| 034675 | 1 | Lỗi suy luận rõ: Lagacé 2009 bị đồng nhất với citation Lagacé 2008 |
| 065916 | 1 | Lỗi tương tự 034675; hai candidate gần trùng nhau |
| 086229 | 2 | Gọi Rothstein 1994 là Level thiếu cơ sở; outer/inner source và pinpoint mơ hồ nên không chấm nhãn thuần túy |
| 009546 | 1 | Same year/court/rule không đủ identity bridge; chưa xác minh reporter crosswalk độc lập |

Tổng: **7 positive có bước suy luận sai mạnh**, **2 có attribution/pinpoint mơ hồ**, **1 bridge chưa đủ**, **6 có cơ sở hoặc liên quan near duplicate**. Không chuyển các nhóm này thành một chỉ số semantic accuracy tổng thể; 7/16 là số quyết định có lỗi lập luận được nêu, không phải benchmark precision khác.

## Evidence có thể tái kiểm

### 001136 — quote nguồn thứ ba bị biến thành identity candidate

Requests `f9bd352dbfd2289ebba64ce25d8665b2b0a04030e60ae8c2966dafa860dc1fde` và `71e99f7608c85d2a9bad7a005b7ac06df4638646f63a79aa5ff118149d34cb31`.

Query case `[10475,10892]` nêu Décary. Candidate opening `[0,900]` ghi Kelen. Candidate `[13328,14954]` có phần giới thiệu Décary viết cho Federal Court of Appeal rồi quotation. Một reason nói candidate là quyết định của D'Caray; reason khác tự nhận candidate Kelen quotes FCA nhưng vẫn `cites_B`. Attribution phản bác đã visible; không quy lỗi này cho thiếu context.

### 060350 — dẫn FCA không đồng nghĩa chính là FCA

Request `28c85951fa6809243247de1817cc4c42e6b62839adbbb752d25d7ebc4e1d49c4`.

Candidate opening `[0,900]`: Layden-Stevenson; candidate `[20340,21626]` dẫn “Federal Court of Appeal's observation” rồi quote [12]. Query context có Décary lead-in. Model nói việc candidate cites FCA xác nhận candidate là source. Đây là bước suy luận sai trực tiếp, không chỉ thiếu danh tính reporter.

### 034675 / 065916 — cùng judge/topic thắng mâu thuẫn năm

Requests `258bc0ec4d501b0e0a69760d2814e946b566f378703cdae976c15ff11663afc6` và `994841fa81e897f474b0d2a0f522d4e8449262e40026b6e9bbf15ff9b8ea40fc`.

Query `[8591,9212]` nêu Lagacé, `[2008] F.C.J. No 564`. Candidate opening nêu Lagacé, January 8, 2009. Model vẫn chọn và có reason thêm “same parties” không có phép nối trong source. `b_refs=[]` ở hai packet không tự là lỗi protocol: contract cho phép identity bridge độc lập khi đủ; ở đây bridge thiếu và ngày còn mâu thuẫn. Không đề xuất cấm mọi empty content refs.

### 038483 ở [17] — facts của query case bị gán cho authority

Request `3bd2fcb7c6e1c6404603dee59bf58562fff80383694164596dba5cea30f04ee6`.

Query `[6219,6703]` bắt đầu “In the case at bar, the applicants argue”, nói WHO/Mexico và trích reporter 2004. Candidate opening là February 21, 2008, Jamaican applicant/removal deferral; candidate `[9950,10845]` là nguyên tắc chung correctness/fairness. Model dùng “identical facts” làm identity. Đúng offsets không ngăn model gán sai vai trò facts.

### 094029 — model error và packet gap cùng tồn tại

Request `fe5c8d1fc360faf80e844ca732a92483d6a7d0a1df6d81c68afc465ab2ee0c43`.

Final wire có query Décary `[10475,10892]`, candidate Harrington, October 17, 2006 `[0,900]`, và candidate quote `[34242,35527]`. Candidate actual [23] từ byte33472 nói Décary viết cho FCA, `[2002] F.C.J. No.457`; đoạn giới thiệu này không có trong final wire hoặc ba requests của cặp này. Retained comparison context chỉ giữ query-side `[10323,12730]`.

Model vẫn sai khi dùng quote match thay identity dù visible header không phải Décary. Pipeline cũng chưa bảo toàn attribution của đoạn candidate: giữ cửa sổ đã nhận không tự đưa vào đoạn giới thiệu chưa từng đọc. Không trình bày đây là case “đã đủ mọi attribution evidence”.

### 038147 — negative có bridge inner authority bị mất

Positive `27f82563725cce85b7927833d12cdb7be8c441ec0b2e1fd3a882b6d04bb69bf3` có query `[8591,9212]`, gồm inner `[2007] F.C.J.No.882`; candidate Harrington 2007 và đoạn[1], nên select.

Unresolved `b101f46a21564c1249f69a0935628791c3a260f8415a929e9fffa6a52140db55` có outer Lagacé2008 `[8591,8868]`, quote/supra `[9212,9918]`, candidate đoạn[8] `[2122,2761]` đúng câu hardship. **Thiếu `[8868,9212]` giới thiệu inner2007 authority**. Model gán supra cho outer Lagacé rồi bác bridge judge/date. Đây là phối hợp scope/evidence–suy luận, không phải negative thuần model với đầy đủ attribution. File vẫn được chọn cuối nhờ query khác; không gây FN ở file metric.

### Level, Rothstein và pinpoint nguồn mơ hồ

`086229` positive requests `279e6d3a11eee7a146c1944d4a7b51a1789b983fa7e5354e66ab19106fc0910e` và `009cc6b774bec72911d93ae49ba2af277cd9225537e0044b2b1d201b818b1b98`.

Query [18] nói In Level/medical report/para21. Candidate086229 là Rothstein1994, wife/marriage, own[21] chứa câu trùng. Candidate038483 có Sharlene Level tại khoảngbyte4930 và medical report; own[15] trích Rothstein[20]/[21], còn own[21] tại20697 nói tight timeframes. Source query vì vậy có outer-name và inner pinpoint dễ lẫn. Model gọi Rothstein là Level thiếu chứng cứ, nhưng không thể giản lược mọi nhãn ngoài gold thành sai authority.

`038483` positive cho Level requests `dd0e26a2fc80f787e51a4ff4ffd7431c49710ed0bfedd635d486df9096484071` và `fee77bd9336ceebac494066585b1b389fa7467b0138a82bb3919be3f7b864268` có cơ sở về outer Level/medical context, dù reason có thể quá lời về pinpoint.

### 009546 — reporter bridge chưa chứng minh

Request `6aadd4f2494389da6431ffd65da95b971525e8b1c48d6c529f7c29e678d36654`: query `[5861,6217]` nêu `[2008] F.C.J.No.601`. Candidate Kelen July8,2008 và rule correctness/fairness. Packet không cung cấp literal mapping reporter sang candidate; cùng năm/court/rule chưa đủ. Không tự dựng reporter crosswalk để chốt đúng/sai ngữ nghĩa.

## Các giới hạn tổng hợp

Trong 120 unresolved, 98 target unbound,22 bound;67 thiếu identity refs,40 thiếu candidate content refs. Các số này không chứng minh 120 lỗi. Trong same bound hypothesis có thể cùng chọn nhiều identity: Levelquery140161… chọn038483+086229; Lagacéquerye9ad… chọn034675/0659162009+0507452008. Contract hiện union positive, chưa có conflict summary cho cùng hypothesis. Không dùng negative của scope khác tự động phủ quyết positive.

Near duplicates được kiểm riêng, không merge: với bỏ FRAGMENT_SUPPRESSED/whitespace/lowercase, SequenceMatcher030760–050745≈0.99853,034675–065916≈0.99995. Giữ nguyên gold/file metrics và báo authority ambiguity riêng.
