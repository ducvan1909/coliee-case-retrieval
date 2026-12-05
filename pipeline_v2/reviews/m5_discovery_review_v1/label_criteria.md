# Tiêu chí nhãn quan hệ nguồn A → B (Đề xuất cho M5 Discovery Review)

> **Trạng thái:** Đề xuất (proposed), dùng cho diagnostic đọc và assessment trên tập mẫu discovery. Mọi nhãn chi tiết do AI/AG đề xuất phải tách khỏi trường `train_gold_noticed` và đánh dấu `independent_verification_required: true`. Nhãn đánh giá chỉ kết luận từ các đoạn raw đã giao, không suy diễn vượt phạm vi văn bản hiện có.

## 1. Tách các trục đánh giá độc lập

Theo `AGENT_AND_EVALUATION.md` và `pipeline_v2/agent_harness/schema.py`, đánh giá một cặp `(A, B)` tại ngữ cảnh cụ thể tách thành các trục độc lập:

1. **`case_relation`** *(quan hệ nguồn từ A tới B trong ngữ cảnh đang xét)*:
   - `supported`
   - `plausible`
   - `similarity_only`
   - `contradicted`
   - `unknown`
2. **`passage_location`** *(mức định vị đoạn nguồn tương ứng trong B)*:
   - `pinpoint`: Đã mở được đúng paragraph / vùng lập luận cụ thể trong B (thường kèm paragraph cha và lân cận theo policy mở nguồn).
   - `bounded`: Đã thu hẹp được vùng hợp lý trong B (ví dụ mở phần phân tích / cùng nhóm đoạn liên quan hoặc trang liên quan), nhưng đoạn trích trực tiếp hoặc đoạn chốt lập luận vẫn có thể nằm ở vùng khác của B chưa đọc hết.
   - `unresolved`: Chưa xác định được đoạn nguồn cụ thể trong B (ví dụ chỉ mở đầu đề / phần tố tụng không chứa nguyên tắc, hoặc chưa có span phù hợp trong B).
3. **Attribution (`speaker`)**: Phân biệt lời của tòa án (`court`: `own_reasoning` | `adopted_reasoning`), lập luận đương sự (`party`: `submission`), trích dẫn án thứ ba (`quoted_source`: `quotation`), hoặc `unknown` nếu excerpt hiện tại chưa cho thấy rõ chủ thể phát ngôn.

**Nguyên tắc cốt lõi:** `passage_location` và `case_relation` là **hai trục độc lập**. Có thể có `case_relation = unknown` đi cùng `passage_location = pinpoint` (đã mở đúng đoạn chứa nguyên tắc, nhưng thiếu attribution hoặc thông tin định danh chứng minh A thực sự dẫn B) hoặc `case_relation = supported` với `passage_location = bounded` (attribution A→B và nguyên tắc dùng đã rất rõ trong ngữ cảnh A và phần B đã đọc khớp, dù vẫn còn phần chi tiết của B chưa đọc hết).

---

## 2. Định nghĩa và điều kiện tối thiểu cho 5 nhãn `case_relation`

| Nhãn | Định nghĩa | Điều kiện tối thiểu trên raw A và raw B | Ví dụ không đủ điều kiện (dễ nhầm) |
|---|---|---|---|
| **`supported`** | Các đoạn raw hiện có chứng minh trực tiếp rằng trong ngữ cảnh đang xét của **A**, **A thực sự viện dẫn và sử dụng/áp dụng/xử lý** quyết định **B** (dù theo hướng áp dụng, giải thích, đồng thuận hay phân biệt/không áp dụng về mặt kết quả). | 1. **Từ phía A:** Excerpt A chứa citation marker/placeholder (như `<FRAGMENT_SUPPRESSED>`, số hiệu T-file, SCR/FC/FCA/DLR) hoặc tên/chi tiết định danh án gắn với một mệnh đề pháp lý, thủ tục hoặc phán quyết cụ thể của tòa án (hoặc lập luận được tòa xét).<br>2. **Từ phía B:** Excerpt B chứa đúng nguyên tắc pháp lý, test, chuẩn mực hoặc phán quyết/tình tiết tương ứng được A dẫn.<br>3. **Khớp nguồn (Source alignment):** Chi tiết gắn với citation trong A (tên thẩm phán, tòa, năm, số hiệu vụ việc, chuẩn mực đặc thù hoặc cụm từ đặc trưng) tương thích nhất quán với B và không có dấu hiệu thuộc án C khác.<br>4. **Không bị phản chứng bởi ngữ cảnh lân cận:** Đọc đoạn cha/lân cận của A cho thấy đây không phải chỉ là trích dẫn thứ cấp từ án C mà A thực chất đang quy thuộc cho nguồn khác. | Chỉ giống từ khóa pháp lý hoặc cùng chung điều luật/thẩm phán nhưng A đang xét ở phần giới thiệu sự việc không có liên kết tới B (`similarity_only` hoặc `unknown`). |
| **`plausible`** | Bằng chứng hiện có cho thấy A nhiều khả năng đang viện dẫn hoặc dựa trên B trong ngữ cảnh đang xét, nhưng **còn thiếu ít nhất một mắt xích xác minh cứng** (ví dụ bị che tên án bởi `<FRAGMENT_SUPPRESSED>`, citation ở đoạn A nằm sát ranh giới cắt, hoặc đoạn B hiện có phù hợp về test pháp lý nhưng chưa đủ dấu hiệu loại trừ hoàn toàn một án khác cùng dòng án lệ). | 1. Excerpt A có dấu hiệu viện dẫn rõ (citation marker hoặc tham chiếu trực tiếp tới án lệ cho một mệnh đề cụ thể).<br>2. Excerpt B trình bày đúng nguyên tắc/tình tiết khớp sát với mệnh đề được A dẫn (không phải chỉ trùng chủ đề chung chung).<br>3. Vẫn còn khoảng trống xác minh hợp lý (ví dụ: không còn số hiệu file `T-...` hay định danh duy nhất ở `<FRAGMENT_SUPPRESSED>`, hoặc A dẫn nhiều án/chuẩn mực chung mà phần đã mở của B chưa có dấu hiệu nhận diện độc nhất). | Cùng chủ đề (cùng xin thường trú diện retired persons, cùng test stay/irreparable harm, cùng Immigration Act) nhưng A ở đoạn đang đọc không hề viện dẫn án lệ hoặc B nói về vấn đề khác hẳn (`similarity_only`). |
| **`similarity_only`** | A và B chỉ **tương đồng về chủ đề, bối cảnh pháp lý, điều luật, thẩm phán hoặc cấu trúc câu chữ**, nhưng raw text hiện có **không cho thấy A viện dẫn hay sử dụng B** (hoặc trong A có citation nhưng hướng về quy phạm/vụ việc hoàn toàn khác với nội dung B đang cung cấp). | 1. Cả A và B có đủ nội dung thực chất trong payload để so sánh vấn đề pháp lý hoặc sự việc.<br>2. Trong đoạn A đang xét: hoặc không có liên kết viện dẫn phù hợp tới vấn đề của B, hoặc A đang giải quyết một vấn đề khác/dẫn một nguyên tắc khác với những gì B trình bày.<br>3. Có thể loại trừ quan hệ hỗ trợ trực tiếp giữa hai đoạn đã đọc mà không phải do cắt thiếu hoàn toàn thông tin cốt lõi của đoạn. | Mở đúng đoạn giới thiệu `[1]-[2]` của A và `[1]-[2]` của B khiến cả hai đều chỉ thấy phần tóm tắt sự việc tương đồng trong khi đoạn phân tích có citation của A (`[8]-[9]`) và đoạn holding của B chưa từng được đọc — trường hợp đó phải là `unknown`, **không** vội kết luận `similarity_only`. |
| **`contradicted`** | Có **bằng chứng trực tiếp trong raw text đã đọc** phản chứng giả thuyết liên kết A → B trong ngữ cảnh/hồ sơ đang xét (ví dụ: citation trong A rõ ràng trỏ tới một quyết định/số hiệu/tòa/thẩm phán/nguyên tắc khác mâu thuẫn không tương thích với B; hoặc ngữ cảnh A cho thấy câu văn khớp giữa A và B thực chất là A và B cùng trích một nguồn thứ ba C, không phải A dẫn B; hoặc speaker/attribution trong A mâu thuẫn trực tiếp với nhận định gắn với B). | 1. Raw A chứa dấu hiệu định danh cụ thể (như `Court file No.`, thẩm phán phát ngôn trong án được dẫn, năm/cấp tòa, tên nguyên tắc, hoặc dấu hiệu trích dẫn nguồn thứ ba C).<br>2. Raw B cho thấy mâu thuẫn trực tiếp với các dấu hiệu định danh hoặc nội dung quy thuộc đó (khác số hiệu hồ sơ, khác cấp tòa/thẩm phán phát ngôn được nêu đích danh, hoặc B giải quyết vấn đề trái ngược hẳn với nội dung A quy cho citation đó, hoặc cả A và B đều ghi rõ đang trích nguồn C). | A và B đi đến kết quả vụ án khác nhau (một bên bác đơn, một bên chấp đơn) — **chú ý**: A vẫn có thể viện dẫn và phân biệt B (`distinguished`), đó KHÔNG phải là `contradicted` của liên kết citation A→B! `contradicted` là phản chứng về **tính đúng đắn của mapping/nguồn/attribution**, không phải kết quả thắng-thua khác nhau. |
| **`unknown`** | Các đoạn raw đã giao **không đủ bằng chứng** để xác nhận (`supported`/`plausible`), bác bỏ tương đồng (`similarity_only`) hay phản chứng (`contradicted`) quan hệ A → B. | 1. Một hoặc cả hai bên chỉ mới mở phần mở đầu thủ tục, mục lục, phần sự việc trung tính hoặc bị cắt trước khi tới đoạn phân tích/nguyên tắc pháp lý.<br>2. Hoặc chỉ có tín hiệu retrieval / preview bị cắt mà thiếu ngữ cảnh cha/lân cận hoặc attribution cần thiết.<br>3. Phải ghi rõ `missing_evidence` cần đọc thêm gì (ví dụ: đoạn phân tích có citation của A, hoặc phần Reasons/Analysis của B). | Đã đọc đủ đoạn có citation cụ thể của A và đoạn holding rõ ràng của B cho thấy hai vấn đề hoàn toàn khác nhau → nên gán `similarity_only` (hoặc `contradicted` nếu có chi tiết định danh mâu thuẫn), không lạm dụng `unknown`. |

---

## 3. Quy tắc áp dụng cho pilot và phân biệt với Gold

1. **Không tự động đồng nhất `case_relation` với Gold:**
   - Trong tập dữ liệu COLIEE Task 1, `clean_task1_train_labels_2026.json` là **document-level gold** (cặp án `A -> B`).
   - Một cặp gold có thể nhận `unknown` ở cấp **đoạn** nếu selector/locator chỉ mở phần đầu `[1]-[3]` mà chưa đọc tới đoạn viện dẫn trong A hoặc đoạn lập luận trong B (như đã thấy ở run lịch sử `017984.txt` với `021115.txt` và `082632.txt`).
   - Ngược lại, một cặp non-gold có thể trông `plausible` nếu cùng dẫn một dòng án lệ hoặc có câu chữ lặp cao từ án gốc thứ ba C.
2. **Quy tắc trung thực dữ liệu trên tập 20 mẫu:** Nếu trong 20 hồ sơ được chọn từ 5 discovery queries không tìm được ví dụ có căn cứ vững chắc cho một nhãn (ví dụ `contradicted`), phải **ghi rõ thiếu ví dụ** trong báo cáo thay vì gượng ép tạo hoặc gán sai nhãn.
