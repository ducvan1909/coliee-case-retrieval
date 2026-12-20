# Chẩn đoán sau khi khóa output

Algorithm Q3.1.2 bất biến; Q3.1.3 label-free lock canonical SHA `67eb6df5afb9a4c200a43efc0fac41b92145875caf62eb94ed4d8fd883a4a1e2` được ghi trước khi đọc nhãn AG Q3.1.2. Các nhận xét ở đây là **MANUALLY_VERIFIED frozen-visible observations / POST_LOCK evaluation**, không dùng tạo tín hiệu. [FN_EPISODE_TRACE.json](FN_EPISODE_TRACE.json) giữ request/need/cutoff/source/ref/span; [POST_LOCK_PAIR_EVALUATION.csv](POST_LOCK_PAIR_EVALUATION.csv) giữ phép nối19cặp. Không sửa nhãn AG hoặc tạo gold mới.

## Ba Review FN

| Query case → candidate case | Episode | Điểm dừng đầu | Giải thích |
| --- | ---: | --- | --- |
| 016438 →033345 | 1 | NO_SIGNAL | Query visible đang nói Board và compelling reasons, không có literal citation/paragraph bridge tới candidate case. Candidate visible có header và đoạn compelling-reasons, nhưng không kích hoạt các cue regex hiện hành. |
| 024310 →064454 | 4 | NO_SIGNAL | Rule cross-examination và footnote cue đã thấy, nhưng `<FRAGMENT_SUPPRESSED>` không phải explicit `[NAME_SUPPRESSED]`. Không có neutral citation/paragraph bridge; bộ cue hiện hành không coi nhu cầu đọc footnote/semantic rule match là signal. |
| 053591 →030760 | 1 | AMBIGUOUS_SUBJECT (8stage rows) | Query có reporter `[2008] F.C.J. No564` và paras23–24, cùng citation khác2007/para1 và các para7/8 bên trong đoạn trích. Candidate header không có labelled neutral citation đủ điều kiện bridge. Locator không được gọi với subject chưa xác minh. |

**033345:** request `9479fedab67fe7f23fd5156cb5d259a38ee47fb9be1430a33a79ce47a861def2`, cutoff580, need `need-80344209e83fcc0bfdfb5348`. Query refs r1/r2 tại `[8163,8229)`/`[8163,8490)`. Candidate r3/r5 là header; r4 `[21432,22792)` đã chứa đoạn compelling-reasons. Context grant `[20232,21432)` có sẵn, nhưng không có cue chọn nó. Không có paragraph số cụ thể trong visible query để kỳ vọng automatic pinpoint. “Chưa đọc hết body” trong audit tham chiếu không tự xác định đoạn cần đọc hoặc lý do hữu ích. Không bịa target dựa trên FN.

**064454:** request/cutoff208,330,470,730 được ghi đầy đủ trong JSON. Candidate r6 tại `[5989,7138)` đã có bốn nguyên tắc cross-examination gần với rule trong query `[583,1051)`; một số episode còn có `[7138,7472)`. Vì vậy đây không đơn giản là “không có evidence rule”. Thiếu cue/identity/footnote bridge và diễn giải semantic khác với thiếu quyền. Mỗi episode có attribution context grant `[4789,5989)`, nhưng không có gợi ý. Fragment suppression không chứng minh riêng một tên bị che; không đổi regex theo ID để ép signal. Query có `[see footnote1]`, cần contract riêng để làm nhu cầu có provenance thay vì mặc định candidate paragraph.

**030760:** request `cbdb2a5892199cf30db376ca6bc685f2e9ac8b80089c71d57604ec0c6d6d6914`, cutoff682, need `need-d838b16b4a1fd10f3a8323af`. Query refs r1 `[8591,8868)`, r2 `[8591,9212)`, r3 `[9212,9918)` có pinpoint thật ở dạng reporter và trích dẫn lồng. Candidate chỉ có header/đầu án `[0,1874)`; grant context `[1874,2346)` không bao paragraph23–24. Human post-lock target định vị được bằng Source Index nhưng **không được algorithm nhận diện**, không có covering byte grant và không suy paragraph permission từ tool focus/navigation. Không mở hoặc xuất target text vào prompt/advisory. Prior delivery của target ngoài grant chưa có receipt-prefix proof nên UNKNOWN.

Hai human target23/24 có source hash và metadata ở [HUMAN_POTENTIAL_TARGETS.json](HUMAN_POTENTIAL_TARGETS.json). Reference AG ghi byte span21620–22059, nhưng trên cùng source hash khoảng đó thuộc paragraph43; actual paragraph23/24 nằm9686–10851 theo Source Index. Host literal route có thêm CRLF nên end khác2bytes. Đây là **annotation inconsistency**, không sửa nguyên văn reference cũ và không dùng để chấm semantic correctness.

## Bốn candidate case được yêu cầu kiểm

**034675 (053591, FP theo nhãn AG):** một episode,9rows dừng AMBIGUOUS_SUBJECT,0suggestion. Query có reporter2008 và nhiều nguồn được trích; candidate header có ngày8/1/2009 cùng tên Lagacé. Q3.1.2 không so date/judge xuyên chủ thể khi chưa có bridge; reporter year không tự là decision year. Generic paragraph warnings không chứng minh đã phát hiện identity mismatch. Không hard reject vì năm khác nhau.

**064698 (053591, FP theo nhãn AG):** ba episode,23rows dừng AMBIGUOUS_SUBJECT,0suggestion. Candidate r4 bắt đầu Pinard; query đoạn đang trích Lagacé còn có citation khác2007/para1 và further quoted context. Cần tách người ký, người đang được trích và nguồn của pinpoint; không thể gán mọi “para1” hoặc tên judge trong query về candidate hiện tại. Không có quote-keyword signal không có nghĩa không có vấn đề attribution. Không sửa citation semantics hoặc rule theo cặp này.

**040685 (038947, TP theo nhãn AG):** bảy episode,14AMBIGUOUS_SUBJECT rows và2NO_SIGNAL episode rows; query2/candidate4suggestions. Các cue adopt/quote trong phần lập luận và nhiều episode/need không tự là conflict. Warning chưa rõ subject vẫn có thể gây nhiễu; grouped warning giảm không chứng minh semantic precision. Không gọi bốn candidate reads là EXCESS chỉ vì cặp này TP.

**063754 (028250, TP theo nhãn AG):** sáu episode,89AMBIGUOUS_SUBJECT rows; query3/candidate1suggestion. Visible source có tầng quote/Ramsawak và lập luận tòa hiện tại về dependency/child. Quotation/adoption cần chủ thể riêng; không biến citation nằm trong quote thành sai identity, cũng không coi “adopted_quote” là bằng chứng bỏ candidate. Ba query suggestions được frozen host đánh dấu revisit; revisit có thể cần để giữ comparison context nên không tự là lãng phí.

## Vì sao149suggestions không hỗ trợ ba FN

149là số fragment context được quyền gợi ý ở111episode khác nhau, không phải149target đúng citation. Năm FN episode dừng trước cả cue; FN episode còn lại dừng ở subject bridge và chưa có covering paragraph permission. Cả sáu FN episode có0suggestion dù đều có candidate context offer. Tăng số grant hoặc số gợi ý ở các cặp khác không giải quyết thiếu cue/bridge này.

61/104queryfragments (32.298bytes) đã được host ghi previously_delivered. 43queryfragments/308bytes và45candidatefragments/52.322bytes còn lại chỉ “chưa giao toàn offer”, chưa chứng minh toàn fragment là mới. Cần phân biệt current visibility, delivered history và semantic need.

Chưa có bộ needed-passage annotations độc lập để chấm45candidatefragments. Nhãn TP/FP/FN và kỳ vọng high-level không thay được nhãn đó; một reference pinpoint còn lệch offsets. Do vậy báo **USEFUL0 /EXCESS0 /UNKNOWN45** (hai số0 là chưa có nhãn xác nhận, không phải precision0). Template149UNKNOWN được đánh dấu unassessed, không giả làm gold. [MINIMUM_CONTRACT.md](MINIMUM_CONTRACT.md) là phần thiếu cần bàn giao riêng; không nới quyền trong Q3.1.3.
