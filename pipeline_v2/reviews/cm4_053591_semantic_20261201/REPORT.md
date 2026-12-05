# Đánh giá ngữ nghĩa run 053591 — 01/12/2026

Pipeline thực sự đánh giá quan hệ A dẫn B ở nhiều lượt, nhưng chưa giữ ổn định đối tượng và tầng viện dẫn. Kết quả thấp đến từ cả shortlist lẫn quyết định cuối. Schema/refs PASS không giải quyết các lỗi này.

Không sửa production, prompt, nhãn hoặc run cũ; không gọi Modal/model mới. Gold chỉ dùng hậu kiểm. Hai reviewer độc lập đọc survey/retrieval và decisions; Main đối chiếu các ví dụ và tạo [evidence.json](evidence.json) bằng [analyze.py](analyze.py). Đã đọc 145 reasons, xác minh lại 286 refs; chỉ adjudicate nguồn cho các ví dụ trọng điểm, không tuyên bố accuracy của toàn bộ 145 cặp.

## 1. Kết quả và vị trí mất gold

| Án | Gold | Vào shortlist | Kết quả cuối | Đánh giá |
|---|---|---|---|---|
| 038147 | Có | Có | Chọn | TP; có thêm một pair bị bác sai nhưng được lựa chọn khác cứu ở cấp case |
| 030760 | Có | Có | Không chọn | FN ở quyết định; evidence A→B mạnh |
| 009880 | Có | Không | Không chọn | Mất trước quyết định cuối; chưa biết chính xác tầng retrieval/rerank |
| 036378 | Có | Không | Không chọn | Mất trước quyết định cuối; chưa biết chính xác tầng retrieval/rerank |
| 034951 | Không | Có | Chọn | FP theo gold; lý do nối reporter không có chứng cứ |
| 094029 | Không | Có | Chọn | FP theo gold; lấy B trích C làm bằng chứng A dẫn B |

Precision 1/3 = 33,33%; recall 1/4 = 25%; F1 quan sát 2/7 = 0,2857. Đây là metrics trên toàn mẫu số gold của một run partial; `final_micro=null`. Không suy kết quả toàn COLIEE hoặc so tăng/giảm với án khác.

Hai trong ba gold chưa thu hồi mất trước quyết định cuối; một gold vào shortlist rồi bị bác. Nếu chỉ sửa chọn nhầm/bác nhầm với shortlist giữ nguyên, tối đa thu được 2/4 gold. Đó là trần recall theo shortlist hiện tại, không phải dự báo hiệu quả sửa model. Nếu một hệ thống giả định chọn đúng hai gold và không chọn FP thì P=1, R=0,5, F1=2/3; không phải kết quả model đã đạt.

## 2. Các quyết định cho thấy lỗi cụ thể

### 030760: xóa quan hệ A→B vì B đang dẫn C

A `[8591,8868)` ghi rõ:

> Justice Lagacé provides a good analysis ... [2008] F.C.J. No 564 (QL), at paras. 23-24

Sau đó A trích câu mở đầu về áp dụng sai hardship test. B có header Lagacé D.J., April 3, 2008 tại `[0,900)`, và đúng câu mở đầu ở đoạn [23], passage `[9506,10317)`. B tiếp tục viện dẫn `[2007] F.C.J. No. 882` trong chính đoạn ấy.

Model đã ghi nhận identity phù hợp, nhưng lý do chuyển sang chữ “However” khi thấy B dẫn án 2007; kết luận `cites_other`. Lý do lưu dài đúng 240 ký tự và kết thúc dang dở, nên không suy diễn phần sau chưa có. Tuy nhiên accepted label, gold và đối chiếu nguồn đều cho thấy đây là FN có bằng chứng mạnh.

Quan hệ cần giữ là A→030760, đồng thời 030760→038147. Việc có quan hệ thứ hai không xóa quan hệ thứ nhất. Không có cơ sở bác B chỉ vì câu nằm trong một đoạn mà B cũng trích nguồn khác.

### 094029: coi văn bản B trích C là văn bản nhận diện B

A `[10635,10892)` nêu Justice Décary, đoạn 11–12, rồi trích câu về Suresh/Baker. B header `[0,1585)` là Harrington J., October 17, 2006, Federal Court. Chính passage B `[33590,34600)` nói:

> as Mr. Justice Décary wrote for the Federal Court of Appeal ... [2002] F.C.J. No. 457

Model kết luận “contains the identical text attributed to Justice Décary ... confirming A cites B”. Bằng chứng này thực ra cho thấy B cũng dẫn C, không chứng minh B là C. Khác biệt về author/court/date đã có trong refs; đây không phải tình huống chỉ thiếu reporter rồi buộc phải đoán.

Điểm đáng chú ý: cùng B identity ref và cùng B passage ref, model lại bác đúng `094029` ở need khác `[11225,11334)`, nói A đang dẫn FCA. Hai A snippets nằm trong cùng quotation liên tục của A[25]. Vì vậy đây là bất nhất theo cách chia need, không phải hai quan hệ độc lập đã được giải thích hợp lý. Một select sai vẫn đủ đưa B vào prediction cuối.

### 034951: tự tạo phép nối giữa hai reporter

A `[6634,6647)` ghi `324 F.T.R. 71`; ngữ cảnh `[6219,6620)` nói WHO/mental health resources ở Mexico. B có temporary citation `[2013] F.T.R. TBEd. JL.026`, và nội dung H&C/medical resources/Down syndrome khá gần chủ đề.

Model khẳng định reporter A “corresponds to the 2013 Federal Court Reports volume containing this decision”. Refs không chứa mapping đó; toàn văn B không có chuỗi `324 F.T.R. 71`. Đây là bước suy luận tự bổ sung identity từ topical similarity. Không dùng riêng năm temporary reporter để khẳng định ngày judgment, nhưng phép tương đương do model nêu không được nguồn hỗ trợ. Gold xác nhận đây là FP.

### 038147: chọn đúng ở cấp case nhưng vẫn có lý do bác sai

Ở need `[8868,9212)`, A ghi `[2007] F.C.J. No. 882`, đoạn 1; B header/đoạn 1 `[0,1360)` là Harrington, June 18, 2007, có cùng câu phân biệt PRRA/H&C. `cites_B` có evidence tốt và gold xác nhận.

Nhưng ở need `[9774,9918)`, A dẫn “above, at para. 8”; B `[2122,2761)` có câu “Thus the focus is on hardship...” tại chính [8]. Model vẫn bác vì A là Solis Jimenez 2010 còn B năm 2007.

Đây là nhầm A chính nó với án A đang viện dẫn. A và B khác nhau là hoàn toàn bình thường trong quan hệ viện dẫn. TP ở cấp case che mất lỗi pair này; không nên dùng 1 TP để nói nhận diện cùng B đã ổn định.

### 076206: outcome benchmark đúng nhưng reasoning sai

A `[8168,8589)` mô tả các applicants trong A bị mất ties ở Mexico và dẫn `[2008] F.C.J. No. 1014` / `[2005] F.C.J. No. 366`. Model bác B vì B có Jamaican applicants, còn “A cites ... involving Mexican applicants”.

Mexico trong đoạn ấy thuộc facts của A, không chứng minh facts của quyết định A dẫn cũng là Mexico. Thực tế gold `036378` nói về applicant Philippines. Không thể yêu cầu facts/parties của A và B trùng nhau để A được dẫn B. `076206` không phải gold, nên not_select phù hợp benchmark nhưng lý do ấy không phải một ví dụ suy luận sạch.

## 3. Hai gold chưa vào shortlist không phải do thiếu survey đoạn tương ứng

A[20] `[8168,8589)` chứa cả hai reporter 2008 No.1014 và 2005 No.366. Need `need-b8a582bdea5dd155e764651b`, query `7939ab4fcb9866d3e45786c6aed045d6ef4827ddf3120b1c79ed980f6a327fdf` dùng nguyên đoạn 421 byte ấy làm retrieval query. Trong 10 candidates của query và tất cả 15 query lists đều không có `009880`/`036378`.

Nguồn gold đã được đọc hậu kiểm:

- `009880`: Lutfy C.J., February 25, 2005, Pinter family/Hungary. Các đoạn `[653,1684)` và `[1955,2502)` phân biệt risk trong PRRA với hardship của H&C.
- `036378`: Mosley J., June 25, 2008, Pacia/Philippines. Các đoạn `[2756,3182)`, `[3505,3896)`, `[5137,5535)` bàn incorrect risk test và phân biệt sections 96/97 với section 25 hardship.

Các header bị che không tự chứng minh mapping exact F.C.J. reporter→file; benchmark edges dựa trên gold, còn nguồn xác nhận nội dung/năm tương thích. Hash và nguyên văn từng span nằm trong evidence.

Kết luận chắc chắn: loss xảy ra trước final candidate judgment, không do 124 byte footer chưa surveyed. Chưa có full retrieval union nên chưa tách được lỗi dense/BM25, fusion hay reranker. Một query chứa hai citation targets và cả nội dung issue có thể làm loãng truy vấn, nhưng chưa có ablation chứng minh nguyên nhân đó.

## 4. 70 unresolved và 72 cites_other không có nghĩa 142 suy luận đúng hoặc sai

Có bác đúng bằng chứng cụ thể. Ví dụ `044868`: A `[6620,6703)` dẫn 2004 No.1739; B header `[0,1357)` là Tremblay-Lamer/July 7, 2006, còn B `[35436,35898)` dẫn 2004 No.782. Đây là mismatch có chứng cứ, không phải thiếu reporter thì tự bác.

`026060` cũng có not_select hợp lý: B là Noël, còn đoạn `[12313,13670)` nói rõ “In Baker ... the Supreme Court”. Tuy nhiên reason coi A đang trực tiếp nói Baker làm giản lược việc câu trong A còn nằm trong quote ngoài của Décary. Outcome phù hợp không có nghĩa toàn attribution đã được mô tả chính xác.

`065650` là ví dụ nên giữ chưa xác định từ excerpts: thiếu self reporter/FCJ number để nối tới No.1739. Model gọi B là 2004 nhưng ngày 2004 trong B là ngày officer decision bị judicial review, không phải ngày judgment được chứng minh. Không đủ để chọn, cũng không đủ chỉ từ đó để khẳng định khác án.

Một số unresolved có mismatch khá rõ, ví dụ `012647` là MacKay/application-hearing 1992 về patent costs trong khi A dẫn quyết định 2004. Điều này cho thấy cách phân biệt `cites_other` và `unresolved` chưa ổn định. Not_select là giống nhau, nhưng hai nhãn giải thích điều khác nhau.

Không có đánh giá đầy đủ nguồn cho toàn bộ 142 negative pairs; không công bố negative accuracy hoặc coi tất cả nongold là bác đúng. 145 là số pair theo need, không phải 145 án unique; shortlist có 120 án unique.

## 5. Survey/query đang chia nhỏ nguồn, attribution chưa bền

10/15 searches xuất phát từ hai quoted blocks: bốn ở A[21], sáu ở A[25]. Có truy vấn chỉ là “It is not the role of the courts...” hoặc “It is equally certain, with Suresh...”; có query kết thúc giữa chữ tại “risk s”. Những query này dễ kéo về nhiều quyết định cùng trích một nguyên tắc hơn là quyết định thực sự được A dẫn.

Điều xác minh được là fragmentation của retrieval query. Saved needs vẫn giữ ref tới a_paragraph lớn hơn, nên chưa được kết luận model quyết định thiếu lead-in; phải xem frozen payload từng lượt mới biết. Chưa có paired experiment chứng minh fragmentation làm giảm bao nhiêu recall/precision.

Một query summary viết “No candidates cite or rely on the query case A ([2004] F.C.J. No.1739)” — đảo chiều quan hệ và gọi án được A dẫn là A. Có summary kể 56/106 candidates trong khi query có 10. Đây là lý do không lấy prose tự tổng kết của model làm bằng chứng về coverage/số lượng; ledger counters mới xác nhận workflow. Chưa đủ chứng minh tất cả decisions bị đảo chiều.

17/145 accepted reasons dài đúng schema max 240 ký tự; một số kết thúc dang dở, gồm 030760 và rejection 038147. Điều này hạn chế chẩn đoán toàn bộ lập luận. Không chứng minh JSON bị terminal truncation, mất output tokens hay host đã thực thi từ truncated JSON; cần raw wire cho kết luận đó.

## 6. Mức đạt được và thứ tự chẩn đoán tiếp

Đã có đánh giá ngữ nghĩa thực, tìm được cả TP, FN ở quyết định, FP và loss ở shortlist. Pipeline có thể phân biệt đúng một số nguồn trích và giữ provenance kiểm chứng được. Nhưng chưa có bằng chứng A→B ổn định: cùng loại nguồn có thể được bác đúng, bác sai hoặc chọn sai tùy need.

Các vấn đề cần tách khi đánh giá tiếp, không tự triển khai trong lượt này:

1. Đối tượng so sánh phải là quyết định A viện dẫn với B; không phải facts/identity của A với B.
2. Giữ cả tầng A→B và B→C; xác định ai sở hữu câu nói và ai được A dẫn.
3. Không khẳng định reporter equivalence thiếu source mapping.
4. Đánh giá conflict trên các needs thuộc cùng quotation; không ép mọi need khác nhau về cùng nhãn một cách máy móc.
5. Đo riêng recall của retrieval union, shortlist và decision. Siết select đơn thuần có thể giảm FP nhưng làm nặng thêm FN030760.

Run partial vì 124 byte judgment footer chưa assessed; auditor không thấy citation mới trong đoạn đó. Không có evidence nó giải thích ba gold thiếu hoặc hai FP. Đây không phải lý do cần rerun toàn án trước khi thảo luận chất lượng.

Evidence là artifact offline có gold/nhận xét hậu kiểm; không đưa vào payload runtime hoặc sửa model decisions lịch sử. Báo cáo này chưa đề xuất thêm model judge, đổi phases hoặc chạy inference mới.
