<a id="cm4--khóa-nguyên-văn-a-và-kiểm-định-danh-b"></a>

# CM4 — khóa nguyên văn query case và kiểm định danh candidate case

Phạm vi ngày 22/11/2026. Áp dụng cho pilot dual-query/rerank. Giữ Qwen3.6-27B-FP8, corpus, index, pool 50, reranker và top 10 passage. Kết luận cuối của model vẫn khóa theo `(search_query_id, B)`. Đọc [pilot 149 lượt](../../../cache/cm4-final-once-schemafix-20261121-164159348/semantic_steps.md) để đối chiếu. Pilot có ba select bị rà soát là sai nguồn và một request cuối `finish_reason=length`. Hai thay đổi dưới đây xử lý chọn ý và định danh. Phục hồi output bị cắt thuộc công việc riêng.

Bản 23/11/2026 triển khai các mục 5–8 trong profile thử `--survey-first` và mục 9 bằng `--profile-timing`. Cả hai cờ được khóa lúc `prepare`. Trần live giữ 1.024 token. Thử mức 1.536 phụ thuộc số liệu batch thực tế. Đường chốt trực tiếp hiện chỉ dùng header gốc có các trường citation, ngày và hồ sơ trong cùng cụm tự định danh ở đầu quyết định. Quét 7.708 file của corpus không tìm được header đủ điều kiện theo quy tắc này. Ca dương dùng fixture và đã được kiểm từ ref query case đến prediction. Chất lượng ngữ nghĩa, số lượt tiết kiệm và các đỉnh latency cần AG kiểm live.

**Điều chỉnh kế hoạch 24/11/2026, chưa triển khai:** [mục 5.6](#56-model-quyết-định-hoàn-thành-khảo-sát-và-map-thu-hẹp) thay gate khảo sát hết query case/xử lý hết unresolved bằng quyết định hoàn thành khảo sát của model. Vẫn gom nhu cầu trước retrieval; host lưu trung thực phần đã giao, đã xét, bỏ qua và chưa khảo sát. Các checkpoint 23/11 ở trên mô tả code hiện hành, không phải bằng chứng đã triển khai điều chỉnh này.

<a id="1-khóa-lượt-tìm-vào-nguyên-văn-a"></a>

## 1. Khóa lượt tìm vào nguyên văn query case

Mục này mô tả luồng đã triển khai ở pilot. Phương án tiếp theo ở [mục 5](#5-khảo-sát-query-case-trước-rồi-gom-nhu-cầu-tìm) đổi thời điểm cấp permit, đồng thời giữ các kiểm tra nguyên văn, ref và hash.

1. Host giao nguyên văn paragraph đang xét, ref và gợi ý các mục/câu bằng ranh giới văn bản. Gợi ý không phải đơn vị pháp lý bắt buộc. Model có thể chọn ref hoặc trích một phần câu, một câu hay vài câu liền nhau trong vùng đang có.
2. Host khớp literal vào query case đang hiển thị và lấy lại UTF-8 byte offsets, hash nguồn và nguyên văn. Chấp nhận chuẩn hóa khoảng trắng, xuống dòng và dấu ngoặc kép tương đương. Nếu có nhiều vị trí khớp, hiển thị các vị trí và yêu cầu chọn ref. Gần khớp chỉ tạo gợi ý để chọn lại. Không dùng kết quả fuzzy làm evidence hoặc cấp permit. Draft phục hồi giữ quyết định và phần context đã chọn.
3. Một quyết định áp dụng đúng span chính. `search_needed` cấp permit khi model thấy đủ nghĩa. Có thể đính ref lời dẫn và citation theo vai trò, trong phần query case đã được cấp thuộc vùng phù hợp. Các ref chỉ hỗ trợ không tự đóng phần đó. `no_search_needed` ghi đúng span và lý do. `need_more_context` giữ công việc đang làm và cấp đường mở vùng lân cận. Chặn span chỉ gồm heading đã nhận diện chắc, kể cả khi có citation đính kèm. Cho phép ý hợp lệ ngắn và ý nằm giữa paragraph dài.
4. Lượt tìm nhận duy nhất permit ref. Host xác minh đúng nguồn và lấy text canonical từ dữ liệu đã khóa. Không nhận issue hay proposition mới. Mặc định dùng nguyên văn mệnh đề, kèm citation đã chọn ở văn bản tìm kiếm nếu có. Các nhánh có đầu vào giống hệt chỉ gọi một lần và không đóng góp RRF hai lần. Reranker tiếp tục dùng nguyên văn mệnh đề chính. Lưu span và text hash của nội dung đã đưa vào từng tầng. Nhánh cụm từ trích chỉ là biến thể đối chứng sau, chọn từ các span đã xác nhận trước khi cấp permit. So với baseline nhánh diễn giải rồi mới quyết định có bật. Đo gold theo case_id ở cả union, pool và shortlist.
5. Sau search giữ ref về vùng vừa xét, hiển thị các đoạn raw đã nhận nhưng công việc chưa hoàn tất và cấp đường mở thẳng. Độ phủ dựa trên span quyết định; raw đã giao, heading, lời dẫn và citation hỗ trợ được ghi riêng. Không đánh dấu cả paragraph xong vì một ý đã search. Phần chồng lấn đã xử lý có thể là context của một ý mới; tránh cấp lại đúng span đã xử lý như một việc mới.

Ca kiểm thật từ `021095.txt`: 1(a) và 1(b) trong [2] còn độc lập; [18] `unless` đi cùng hai điều kiện nếu model chọn chung; [20] `[8834,9151)` không thể chạy bằng lời diễn giải của [29]; `Failure to Consider` `[9151,9170)` không tự có permit; [21]–[27] đã giao raw vẫn có đường quay lại. Thêm ca quote trùng sau chuẩn hóa, quote lỗi chữ, Unicode nhiều byte, cue sai vai trò hoặc ngoài scope, resume và stale permit. Hai lượt thông thường vẫn là xét rồi tìm; đếm lượt phát sinh khi phải làm rõ.

<a id="2-lượt-chốt-chỉ-kiểm-định-danh-b"></a>

## 2. Lượt chốt chỉ kiểm định danh candidate case

Mục này mô tả luồng đã triển khai ở pilot. [Mục 6](#6-host-ghi-kết-luận-candidate-case-theo-nhãn-định-danh) quy định đầu ra dự kiến của lượt chốt và cách host ánh xạ nhãn. [Mục 8](#8-tự-quay-về-danh-sách-sau-khi-chốt-candidate-case) quy định màn hình sau khi ghi kết luận.

1. Model đọc candidate case bằng luồng hiện tại, có thể chốt không chọn trực tiếp nếu đã quyết định loại. Nếu định chọn, nó chủ động yêu cầu lượt kiểm định danh. Yêu cầu này chưa tạo kết luận. Host kiểm gói đã có tài liệu cho ba vai trò, nếu thiếu thì chỉ rõ vùng hoặc loại bằng chứng cần mở, giữ candidate case pending.
2. Host đóng băng gói cho đúng query và candidate case. Gói gồm ngữ cảnh query case chỉ đến authority của source need, văn bản nói về chính candidate case, và đoạn candidate case có quy tắc cùng câu dẫn hoặc ngữ cảnh attribution. Dùng nguồn đã giao và kiểm lại hash/span khi dựng payload. Gói được cấp lại với ref phân vai. Không chuyển lý do select do model viết ở lượt trước vào prompt chốt. Điều kiện ngày/cấp tòa chỉ dựa trên thông tin tự định danh đã xác minh. Văn bản vụ việc không mặc nhiên cung cấp ngày phán quyết.
3. Lượt này chỉ có `conclude_candidate`. Select phải viện dẫn query case và tự định danh candidate case và nêu cầu nối. Một ref thân án trích X không tự đủ điều kiện làm ref định danh chính candidate case. Nếu có căn cứ query case nói về một phán quyết khác, dùng `different_decision`. Nếu gói hiện tại chưa đủ, dùng `insufficient_identity`. Hai lý do cùng là `not_select` nhưng có nghĩa khác nhau. Theo dõi metadata bị che, thiếu và chưa đọc riêng khi có dữ liệu.
4. Host kiểm query/candidate case đang mở, gói bị ràng buộc vào phiên, vai trò ref, nguồn, schema và khóa chốt một lần. Model chịu trách nhiệm phán đoán cầu nối ngữ nghĩa. Lỗi schema, length hoặc transport giữ candidate case chưa chốt. Không suy đoán quyết định từ output dở. Khi chốt vẫn có thể mở lại để đọc; kết luận đã commit không đổi. Quote provenance, hoàn tất giao thức và gold COLIEE được báo riêng.

Ca kiểm: T054 ở candidate case `011064.txt` dùng cùng ref thân [37] cho rule và identity, khi thân đang dẫn Aqua-Gem. Kiểm T048 và T102 với nguyên văn tự định danh candidate case; ngày lệnh bị kháng cáo của query case không thay được ngày phán quyết. Ca dương [23] của query case có `244 F.T.R. 256` và một nguồn `see also` riêng; chỉ dùng làm đối chứng dương khi đã xác minh reporter đó là định danh chính candidate case. Có thêm ca candidate case tự định danh rõ dù passage candidate case trích án thứ ba, metadata bị che, ref sai vai trò/sai cặp, gói quá cap, reply lỗi và submit lại sau kết luận.

## 3. Tích hợp và nghiệm thu

- Triển khai theo thứ tự khóa permit, phần còn việc của query case, gợi ý span; tích hợp lượt chốt candidate case trên contract query case đã ổn định. Giữ nhánh đối chứng cũ cho các caller ngoài pilot.
- Dùng `.venv/Scripts/python.exe` kiểm các contract, replay ledger theo namespace mới và giữ lịch sử pilot ở chế độ chỉ đọc. Test tập trung vào từng lỗi với snapshot/nguyên văn, không suy ra semantic accuracy từ hành động được script.
- Đo trước/sau trên cùng model và cùng nguồn. Báo coverage query case, số search, gold đến pool/top 10, chọn sai/bỏ sót, lý do không chọn, lượt/usage thêm ở candidate case và lỗi transport. Chỉ báo F1 với dự đoán cuối và evaluator hợp lệ.
- AG chạy model thật sau khi kiểm local. Khi chuẩn bị run mới, binding của code/prompt/query phải đúng với code đang chạy. Giữ cùng call lúc chờ GPU và giữ số đo request lỗi. Không sửa ledger/artifact đã có.

## 4. Phạm vi bản triển khai đầu

- Frontend của model dùng `assess_source_need`, với `proposition_ref` hoặc `proposition_quote`, và `a_supports` có vai trò. `choose_source_span` xác nhận vị trí literal, `read_source_context` mở vùng quanh draft và `revise_source_need` thu hồi permit chưa dùng. Catalog cấp tối đa một nhóm nhỏ các đường quay lại query case mỗi lượt. Gợi ý dựa trên câu/mục và vùng văn bản đã nhận. Phân mục pháp lý vẫn do model quyết định.
- Heading lấy từ cấu trúc corpus và nhận diện bố cục hẹp cho dòng tiêu đề trước đoạn đánh số. Metadata đã seal của `021095.txt` không có heading quanh byte 9151, nên ca `Failure to Consider` dựa vào bố cục của nguồn nguyên văn. Cần đánh giá thêm trên các định dạng án khác.
- Ref tự định danh candidate case hiện ưu tiên dòng tự định danh trong preamble và phần mở đầu có mẫu tên thẩm phán khi thiếu header. Chưa có bộ nhận diện tổng quát cho closing hoặc tự định danh ở giữa thân án. Vì vậy án có metadata bị che hoặc định danh ở vị trí khác có thể thiếu đường `select` trong bản đầu. Theo dõi nhóm này khi đo recall.
- Lượt kiểm định danh dùng các ref theo vai trò và một lý do cầu nối ngắn. Chọn đúng ref và hợp lệ về schema vẫn cần được đánh giá bằng model thật. Chưa có đối chứng live cho ca `244 F.T.R. 256` hay kết quả F1 của bản này.

<a id="5-khảo-sát-a-trước-rồi-gom-nhu-cầu-tìm"></a>

## 5. Khảo sát query case trước rồi gom nhu cầu tìm

Thiết kế nền ngày 23/11/2026 khảo sát hết query case theo từng vùng đang vừa ngân sách context, lưu các đoạn cần tìm, rồi chuyển sang retrieval và review candidate case. **Kế hoạch thay thế ngày 24/11 ở mục 5.6 giữ khảo sát/gom trước retrieval nhưng để model quyết định khi nào đã đủ; không bắt buộc đọc hết query case hoặc xử lý mọi unresolved.** Pilot `cm4-map-loop-fix-ag-20261122-203215184` mất ba lượt tìm cho cùng lệnh ở [5] và cắt hai khối trích ở [18] qua ba query. Khảo sát trước cho host cơ hội thấy các đánh dấu liên quan trước khi trả chi phí tìm và duyệt candidate case.

### 5.1. Khảo sát và lưu đánh dấu

1. Model đọc từng vùng query case, đánh dấu đoạn nguyên văn cần tìm và có thể chọn ref lời dẫn, điều kiện, hoặc citation. Phần đã xét và không cần tìm ghi quyết định theo span. Phần cần thêm ngữ cảnh giữ đường mở lại.
2. Host xác minh ref, hash nguồn và byte offsets như luồng hiện tại. Đoạn cần tìm được lưu vào danh sách chờ, kèm ranh giới khối trích và vai trò từng ref. Catalog tiếp tục cho model khảo sát các vùng query case khác. Embedding, retrieval và reranker bắt đầu ở pha sau.
3. Lưu riêng các span đã giao, đã xét, đã đánh dấu cần tìm, và đã tìm. Ref hỗ trợ chỉ mang ngữ cảnh. Khi dừng hoặc resume giữa pha khảo sát, giữ các đánh dấu đã ghi cùng vị trí còn việc. Theo điều chỉnh 24/11, gom trong quá trình khảo sát và chốt danh sách khi model chọn hoàn thành; các mục còn thiếu ngữ cảnh được lưu riêng để mở lại, không chặn chuyển pha toàn cục.

### 5.2. Gom và cấp quyền tìm

1. Host gom các đánh dấu có căn cứ rõ ràng rằng chúng chỉ tới cùng quyết định. Ví dụ, cùng một citation được gắn đúng vào quyết định đang dẫn, hoặc cùng lệnh đã được chỉ rõ bằng ngày, người ra lệnh và hồ sơ. Citation phải thuộc đúng khối trích. Chỉ trùng câu luật, tên thẩm phán, số hồ sơ, hoặc vị trí trong cùng paragraph thì vẫn giữ riêng.
2. Với các dấu hiệu chưa đủ để gom, mặc định tạo nhu cầu riêng. Có thể hiển thị gợi ý để model xác nhận liên kết khi hai đoạn có căn cứ đáng kiểm. Chỉ làm rõ nhóm mơ hồ khi cần, tránh thêm một lượt model cho mỗi đánh dấu.
3. Mỗi nhóm có một ref đoạn chính và các ref hỗ trợ đã xác minh, giữ liên kết về mọi span thành viên. Host khóa một permit cho truy vấn dựng từ nguyên văn của nhóm và citation đúng phạm vi. Khi nhóm có kết quả, ghi kết quả gắn với các đánh dấu đã được xác nhận thuộc nhóm. Các đoạn chưa xét vẫn còn việc. Review candidate case tiếp tục chỉ đọc các hit trong top 10 và giữ kết luận theo lượt tìm.

### 5.3. Ca kiểm và số liệu

| Ca kiểm trên `021095.txt` | Kết quả mong đợi |
| --- | --- |
| [5] với lệnh Hargrave ngày 10/02/2003 | Ba phần có bằng chứng cùng lệnh được gom thành một nhu cầu tìm. Giữ đủ ref cho phần bác ba hồ sơ, phần cho T-1523-01 tiếp tục và đoạn trích [31]. Ca dương `070847.txt` vẫn có đường vào shortlist và được model kiểm định danh. |
| [18] với hai khối trích | Giữ hai khối riêng. Nhánh (a)/(b) thuộc khối chứa câu dẫn của nó. Ref `315 N.R. 175 (F.C.A.)` chỉ gắn khối sau. |
| [2], [13], [23] | Các ý độc lập trong [2] vẫn đánh dấu riêng khi cần. Model phân biệt lệnh về McIvor-Grismer ở [13] với lệnh Dewar đang bị kháng cáo. Ở [23], citation chính và `see also` vẫn có thể tạo hai nhu cầu. |
| Scope và resume | Các lượt khảo sát phát 0 request embedding, retrieval và reranker. Resume giữ đúng hàng chờ và độ phủ. Sau khi gom, permit giữ nguyên text/hash và chỉ khởi chạy một search cho nhóm đã khóa. Hai lệnh cùng hồ sơ nhưng khác ngày hoặc nội dung vẫn có đường tìm riêng. |

So với pilot theo cùng phạm vi byte đã xét, đo số đánh dấu, số nhóm, số search và lượt controller, token, thời gian đến search đầu tiên, thời gian chờ GPU, thời gian dựng context và ứng viên đúng vào pool/top 10. Kiểm cả ca gom nhầm và ca tách thừa. Chạy replay offline trên nguyên văn trước, rồi giao AG thử live trong namespace mới.

<a id="54-thử-tối-đa-ba-quyết-định-a-mỗi-lượt"></a>

### 5.4. Thử tối đa ba quyết định query case mỗi lượt

- Trong pha khảo sát query case, model có thể gửi **từ một đến ba quyết định** cho các span đang hiển thị trong cùng payload. Schema và host đều giới hạn tối đa ba mục. Mỗi mục có ref và quyết định riêng. Ưu tiên ref sẵn có và lý do ngắn để giữ trần output thử nghiệm ở 1.024 token. Đoạn phức tạp có thể xét riêng một lượt.
- Host ghi coverage theo từng span đã được xử lý hợp lệ. Span model bỏ qua hoặc đánh dấu cần đọc thêm vẫn còn việc. Span đánh dấu cần tìm vào danh sách chờ của pha khảo sát. Host kiểm ref trùng, sai phạm vi và các quyết định xung đột trên span chồng lấn.
- Nếu cả reply bị cắt hoặc không parse được, giữ nguyên coverage và danh sách chờ của lượt đó. Chỉ thử lại với nhóm nhỏ hơn sau khi đã xác nhận receipt cuối là `finish_reason=length` và chưa có action thực thi. Các ca còn pending hoặc chưa rõ receipt tiếp tục theo dõi request gốc.
- Kiểm lượt trả một, hai và ba mục, trường hợp trả quá ba, ref lỗi, reply hợp lệ còn bỏ sót span, và reply bị cắt. So với luồng một mục mỗi lượt trên cùng lượng byte đã xét, đếm lượt controller, token, tỷ lệ `length`, lượt thử lại và số span bị bỏ sót.

#### Trần output theo loại lượt

- Bắt đầu thử ba mục với trần 1.024 token. Ledger pilot T229 có 37 lượt `assess_source_need` theo luồng một mục mỗi lượt, reply dài nhất 285 output token. Số này dùng làm mốc đối chiếu. Đo trực tiếp phân bố output và tỷ lệ `length` khi thử ba mục.
- Nếu các lượt khảo sát có thể trả nhiều mục vẫn thường xuyên chạm trần sau khi đã dùng ref ngắn, thử trần **1.536 token chỉ cho loại lượt đó**. Các lượt điều hướng và chốt candidate case giữ trần đang dùng. Host chọn và ghi cap trước khi gửi từng request, kiểm tổng input và cap output nằm trong context. Trước khi thử mức cao hơn, đồng bộ mức cho phép ở host và app Modal, rồi prepare namespace mới với binding tương ứng.
- So sánh 1.024 và 1.536 trên cùng lượng byte query case đã xét. Tính cả số request thử lại, token thực sinh, thời gian và span bỏ sót. Giữ 1.024 nếu batch ba mục chạy ổn định. Chỉ dùng mức cao hơn cho lượt nhiều mục khi kết quả đo cho thấy giảm đủ thời gian hoặc lượt thử lại.

<a id="55-cấp-thẳng-nguyên-văn-a-ở-bước-điều-hướng-xác-định-được"></a>

### 5.5. Cấp thẳng nguyên văn query case ở bước điều hướng xác định được

- Khi bắt đầu pha khảo sát và khi vùng query case đang đọc đã xét xong, host tìm byte chưa xét đầu tiên theo thứ tự văn bản. Host cấp nguyên văn của vùng chứa byte đó nếu vừa context. Với vùng quá rộng, host tự xuống vùng con theo cây nguồn và dùng phép đếm token hiện có. Lượt tiếp theo có thể đánh giá query case ngay.
- Nếu vùng hiện tại còn span chưa xét, draft còn vướng hoặc request đang phục hồi, giữ nguyên vị trí trong cơ chế cấp tự động hiện hành. Điều hướng do model chủ động chọn vẫn có các tool hiện tại. Điều chỉnh 24/11 ở mục 5.6 thay điều kiện chuyển pha cũ và cho phép model bỏ qua/mở lại hoặc hoàn thành sớm; không dùng cơ chế tự cấp vùng tiếp theo để buộc model đi hết query case.
- Ghi vùng được cấp tự động trong admission để khôi phục cùng vị trí sau restart. Preview chỉ dựng payload. Cấp nguyên văn không tự thay đổi số byte đã xét hoặc số lượt đánh giá. Chạy đối chứng trên cùng lượng byte đã xét, đếm riêng lượt `open_query` và `show_context_page` còn lại.

### 5.6. Model quyết định hoàn thành khảo sát và map thu hẹp

**Quyết định thiết kế ngày 24/11/2026 — chỉ lập kế hoạch trong đợt này.** Áp dụng cho profile thử `--survey-first`; giữ model, chunk, corpus, index, reranker, top 10, giới hạn context/output và kiểm định danh candidate case hiện hành. Không tự triển khai, inference hoặc deploy từ việc cập nhật tài liệu này. Mục này có hiệu lực thay các câu yêu cầu khảo sát hết query case hoặc xử lý hết unresolved ở mục 5.1–5.5; các quy tắc nguồn và gom đúng authority vẫn giữ.

#### Mục tiêu và hợp đồng hiển thị

- Payload luôn ghi rõ **SURVEY PHASE** khi đang khảo sát: đọc query case để nhận diện và gom các nhu cầu tìm candidate case mà query case viện dẫn hoặc sử dụng làm nguồn cho nhận định, lập luận hay quy tắc pháp lý; chưa thực hiện retrieval. Nội dung tương tự về chủ đề hoặc quy tắc chưa đủ để tạo nhu cầu tìm nguồn. Model quyết định nhu cầu ngữ nghĩa, host xác minh ref, offsets, hash và ghi provenance.
- Map mặc định chỉ hiện các phần còn trong lượt khảo sát hiện tại. Danh sách nhu cầu đã ghi nhận là phần riêng, có phân trang và tổng số, giữ ref mở lại mọi span thành viên cùng trạng thái gom/tìm. Một nhu cầu biến mất khỏi map không mất evidence và không tự thành đã tìm.
- Hiện tóm tắt độ phủ và số phần đã ẩn, kèm đường **Mở lại phần đã ẩn**. Map rỗng chỉ có nghĩa không còn mục trong chế độ xem hiện tại; không tự chứng minh query case đã được đọc hết hoặc không còn citation.
- Có lựa chọn **Hoàn thành khảo sát** từ các màn hình khảo sát query case, kể cả khi còn phần chưa đọc hoặc unresolved. Model có thể tiếp tục khảo sát toàn bộ nếu thấy cần. Không đặt ngưỡng phần trăm coverage, số đoạn, số nhu cầu tối thiểu hoặc xác suất do host suy đoán để thay quyết định này.

Mô tả đầy đủ cho lựa chọn hoàn thành khảo sát:

> Hoàn thành khảo sát và chuyển sang tìm kiếm. Chọn khi bạn đã ghi nhận, gom các nhu cầu tìm candidate case mà query case viện dẫn hoặc sử dụng làm nguồn cho nhận định, lập luận hay quy tắc pháp lý, và đánh giá rằng không cần đọc thêm phần query case còn lại để phát hiện nhu cầu mới hoặc bổ sung cho nhu cầu đã có. Án chỉ có nội dung tương tự chưa đủ để trở thành một nhu cầu tìm nguồn. Những phần chưa đọc vẫn được ghi là chưa khảo sát.

Không diễn đạt quyết định này thành “query case không còn citation nào khác”. Ý nghĩa được lưu là **model đánh giá không cần khảo sát thêm để xác lập các nhu cầu tìm nguồn hiện có**, không phải host chứng nhận đã phát hiện đầy đủ mọi nguồn của query case.

#### Trạng thái host và map đi tới

Không dùng một cờ `done` chung cho việc hiển thị map, đọc query case, xử lý nhu cầu và retrieval. Tên trường dưới đây là đề xuất contract khi triển khai; mọi interval dùng UTF-8 byte offsets `[start, end)` gắn với source hash.

| Trục trạng thái | Dữ liệu tối thiểu và ý nghĩa |
| --- | --- |
| Đã giao nguồn (`exposed`) | Raw thực sự được giao trong admission/receipt hợp lệ; preview hoặc chỉ mở map không tính là đọc raw. Giao raw chưa chứng minh model đã xét nội dung. |
| Đã xét (`assessed`) | Span có quyết định hợp lệ của model, gồm cần tìm hoặc không cần tìm. Support ref chỉ cung cấp ngữ cảnh; không tự đóng span khác. |
| Bỏ qua (`skipped`) | Span được model chủ động bỏ qua khi đi tới, lưu action, lý do ngắn và thời điểm. Không tăng exposed/assessed; phần chưa được xét vẫn là chưa khảo sát. |
| Đang ẩn (`hidden`) | Trạng thái trình bày, có thể do đã xét/đã đánh dấu hoặc bị bỏ qua. Có nguyên nhân ẩn và đường mở lại. Mở lại không xóa lịch sử quyết định hay evidence. |
| Còn việc/chưa khảo sát | Tính từ nguồn và các span đã xét, phân biệt chưa giao, đã giao nhưng chưa xét, skipped chưa xét, và unresolved. Các số liệu có thể chồng lấn theo trục; không cộng chúng thành một tỷ lệ hoàn tất giả. |
| Nhu cầu đã ghi nhận | ID ổn định, span chính, support refs phân vai, thành viên nhóm, trạng thái approved/unresolved/deferred/searched và liên kết query/kết quả. Không phụ thuộc vòng đời item trên map. |
| Pha và lần chốt khảo sát | `survey` hoặc `retrieval`, revision của danh sách nhu cầu, event hoàn thành, lý do model và snapshot coverage/phần còn lại. Nếu quay lại khảo sát, lưu revision mới và giữ event cũ. |

**Ví dụ đoạn 1–3:** model chỉ đọc/xét đoạn 3 thì host chỉ ghi exposure/assessment của đúng span đoạn 3. Không đánh dấu đoạn 1–2 đã đọc. Nếu model muốn cả 1–3 biến mất khỏi map, dùng lựa chọn đi tới có thông báo rõ **bỏ qua các phần trước vị trí này**: ghi skipped cho phần chưa xét ở 1–2, còn 3 giữ trạng thái thực tế của nó. Hành động chỉ mở/đọc đoạn 3 không mặc nhiên mang ý nghĩa bỏ qua 1–2. Khi đoạn chứa nhiều ý, chỉ trừ đúng interval đã xét; phần còn lại vẫn còn việc hoặc được bỏ qua rõ ràng.

Map cần lọc theo interval thực tế, không xóa cả paragraph/nhánh cha chỉ vì một span con được đánh dấu. Khi vùng chỉ còn một phần chưa xét, cấp đường mở đúng phần đó, vẫn cho đọc ngữ cảnh lân cận. Mở lại 1–2 đưa chúng về chế độ xem đang khảo sát, giữ lịch sử skipped; chỉ quyết định mới trên đúng span mới tăng assessed. Việc compact refs, phân trang, map vượt cap hoặc dựng preview không được tự sinh event bỏ qua/đã xét.

#### Chốt khảo sát, gom và chuyển pha

1. Trong survey, model tiếp tục đánh dấu tối đa ba quyết định/lượt theo contract hiện tại. Host gom citation exact đúng phạm vi như hiện hành; cho model xác nhận nhóm có căn cứ ngay trong survey thay vì đợi `survey_ready` cũ. Không ép giải quyết mọi cặp nhóm mơ hồ: giữ riêng là lựa chọn hợp lệ. Giữ phân biệt hai khối [18], các lệnh khác ngày/nội dung và các nguồn `see also`.
2. Bổ sung action đề xuất `complete_source_survey(reason)`. Host kiểm đúng pha, đúng revision/admission, reply hợp lệ và không có request/action khác đang pending hoặc kết quả chưa rõ. Draft chưa commit, unresolved hoặc phần chưa đọc được giữ trong snapshot; chúng không phải gate ngữ nghĩa toàn cục. Action hoàn thành là action riêng sau khi batch đánh dấu đã commit; không suy hoàn thành từ output bị cắt hoặc trộn thêm quyết định chưa thực thi trong cùng lần chốt.
3. Commit nguyên tử event hoàn thành và snapshot danh sách nhu cầu/nhóm hiện có, cùng phần chưa khảo sát, unresolved/deferred và lý do. Chuyển sang retrieval, không chạy embedding/retrieval/reranker ngay bên trong action hoàn thành. Nếu chốt lỗi hoặc receipt chưa rõ, không đổi pha và không cấp permit chạy tìm. Replay cùng action không tạo lần chốt hoặc search trùng.
4. Sau chốt, các nhóm approved được cấp permit theo nguyên văn, hash, citation scope và ngân sách embedding hiện hành. Nhóm chưa hợp lệ hoặc span đơn vượt cap vẫn unresolved và chỉ chặn tìm chính nhóm đó. Một unresolved không ngăn nhóm approved khác tìm. Có thể hoàn thành khảo sát với 0 nhu cầu: không phát truy vấn rỗng, không tự tạo nhu cầu mới và không tuyên bố query case không viện dẫn án nào.
5. Trong survey, schema và host đều chặn đường tìm, kể cả gọi action trực tiếp bằng permit cũ. Cả embedding, retrieval, reranker và tra citation có thể tự chốt candidate case theo mục 7 đều chỉ được thực thi ở pha sau. Gom và xác minh ref/hash cục bộ không phải retrieval. Khi đã chốt, bỏ gate yêu cầu hết byte chưa xét/hết unresolved ở cả catalog lẫn execute; giữ mọi gate nguồn, cap và định danh hiện hành.
6. Hết map/hết byte chưa xét không tự chuyển pha. Vẫn hiển thị danh sách nhu cầu và lựa chọn hoàn thành để model chốt; không tạo yêu cầu phải giải quyết hết unresolved. Cơ chế tự cấp vùng tiếp theo chỉ hoạt động khi survey còn mở, dùng trạng thái còn việc và skipped mới, không đưa lại vùng đã bỏ qua chỉ để đạt độ phủ toàn query case.
7. Giữ đường mở lại phần ẩn và quay lại survey khi model cần bổ sung. Khi một search query đang active, vẫn cho đọc query case theo quyền hiện hành nhưng hoãn sửa nhóm/permit hoặc quay pha đến ranh giới query an toàn. Sau khi quay lại survey, ghi revision mới, giữ query/kết luận cũ và chốt lại trước lần tìm mới. Không sửa permit đã dùng, không xóa evidence và không tự tìm lại nhóm đã tìm chỉ vì mở lại map.

#### Resume, kết quả và số đo

- Persist phase, intervals, nguyên nhân ẩn/bỏ qua, hàng chờ/nhóm và event chốt vào ledger; dựng lại từ event đã commit khi restart. Phân biệt dừng giữa survey, dừng sau chốt nhưng chưa search và dừng giữa review candidate case. Drift nguồn làm refs/đánh dấu mất hiệu lực theo cơ chế hiện hành; không dùng snapshot cũ để cấp permit trên nguồn mới.
- Báo riêng `survey_completed_by_model`, full/partial query case coverage và phần chưa khảo sát. Hoàn thành pha do model chọn không đồng nghĩa full coverage. Khi kết thúc còn query case chưa khảo sát hoặc nhu cầu unresolved/deferred, kết quả phải thể hiện phạm vi đó, giữ prediction đã có và trạng thái review/retrieval riêng; không coi chốt survey là chứng nhận hoàn tất toàn query case hay tự đổi lỗi/budget/STOP thành complete. Contract nhãn final phải kiểm cùng cơ chế partial hiện hành trước triển khai.
- Đo byte đã giao/đã xét, byte skipped chưa xét, phần còn lại, số needs/nhóm, số unresolved, lần mở lại, thời điểm chốt và thời gian đến search đầu. Báo request/token/latency controller, embedding, reranker gồm lỗi/retry/unknown; không coi dừng sớm hay thiếu evidence là tiết kiệm.
- So với gate cũ trên cùng query case, model và profile: đo độ phủ lẫn gold recall theo pool/top 10/prediction khi có evaluator. Kiểm nhu cầu bị bỏ sót ở phần chưa đọc, gom nhầm/tách thừa và nhận định đủ khảo sát của model. Kiểm contract bằng fixture không chứng minh semantic recall hoặc cải thiện COLIEE.

#### Phạm vi triển khai dự kiến và thứ tự nghiệm thu

| Bước | File/scope dự kiến | Đầu ra cần đạt |
| --- | --- | --- |
| 1. State và replay | `source_gate.py`, phần context/events trong `engine.py` | Tách phase khỏi `survey_ready` dựa coverage; lưu intervals, skipped/hidden, revision và event chốt. Khôi phục nguyên trạng, không viết lại run cũ. |
| 2. Map và hàng nhu cầu | Bộ dựng map/catalog/compact payload trong `engine.py` và module điều hướng liên quan sau khi kiểm code | Map chỉ hiện phần còn khảo sát; danh sách nhu cầu phân trang riêng; nút mở lại phần ẩn và đi tới có skip rõ ràng; refs round-trip đúng nguồn/cap. |
| 3. Actions và prompt | `engine.py`, `source_gate.py`, `live.py` | `SURVEY PHASE`, mô tả hoàn thành nêu trên, action chốt/quay lại survey, gom trước chốt; khóa tìm trước chốt và mở tìm từng nhóm hợp lệ sau chốt ở cả schema/execute. |
| 4. Result và kiểm local | Phần final/coverage của engine và evaluator liên quan nếu cần; `tests/test_survey_first.py`, `test_survey_auto_navigation.py`, `test_source_gate.py`, `test_engine.py`, `test_live.py` | Kết quả tách model completion khỏi full coverage; regression bảng dưới đạt trên code cuối. Chỉ sửa evaluator nếu cần đưa độ phủ mới vào báo cáo. |
| 5. Pilot | Namespace mới có code/prompt binding, lệnh prepare/run và hướng dẫn AG | Codex chuẩn bị lệnh, người dùng/AG chạy; không resume namespace bind gate cũ như thể cùng policy. So semantic/cost sau kiểm local, không mở sang đổi model/chunk/reranker. |

Khi được giao triển khai đáng kể, Main giao implementer sửa các file production thuộc scope trên và tester kiểm độc lập bản cuối theo AGENTS.md; thống nhất ownership trước khi sửa để tránh hai agent đụng cùng file. Đợt hiện tại chỉ cập nhật kế hoạch.

| Ca nghiệm thu | Kết quả bắt buộc |
| --- | --- |
| Survey chưa chốt, có permit hoặc gọi search trực tiếp | Schema không cấp search; host từ chối bypass; 0 request embedding/retrieval/reranker và không tự chốt candidate case qua citation. |
| Chỉ đọc/xét đoạn 3 | Exposure/assessment chỉ đúng span 3; đoạn 1–2 không bị ghi đã đọc hoặc tự skipped. |
| Đi tới sau đoạn 3 và bỏ qua 1–2 | 1–2 được ghi skipped chưa khảo sát; map ẩn 1–3 theo trạng thái thật; có đường mở lại; coverage không tăng giả. |
| Một ý trong paragraph/nhánh lớn đã đánh dấu | Chỉ span đó rời phần việc mặc định; ý còn lại mở được; need/evidence đã đánh dấu còn trong danh sách riêng. |
| Complete khi chưa đọc hết và còn unresolved | Chốt được; giữ snapshot coverage/unresolved; nhóm approved tìm được, nhóm chưa hợp lệ không có permit; không yêu cầu clear hết unresolved. |
| Complete với 0 needs hoặc map đã hết | Không phát query rỗng/khẳng định không còn citation; chỉ chuyển pha sau action chốt hợp lệ, kể cả khi assessed đủ query case. |
| Gom trước chốt và search sau chốt | [5] gom đúng authority; [18] giữ hai khối; ref/hash/cap đúng; một nhóm không phát search trùng qua replay. |
| Reply length/lỗi, stale revision, request pending/unknown | Không commit hoàn thành, không đổi coverage/queue từ output dở, không gửi request thay thế khi receipt chưa rõ. |
| Resume trước/sau chốt, phân trang/compact/vượt cap | Cùng phase, map, hidden/skipped, needs và provenance; preview/render không đổi state; drift không tái dùng permit sai nguồn. |
| Mở lại phần ẩn/quay survey sau search | Giữ evidence/kết luận đã có; chờ query active kết thúc trước sửa nhóm; chốt revision mới trước tìm tiếp; không tự rerun nhóm cũ. |
| Final còn phần chưa khảo sát/unresolved hoặc STOP/lỗi | Báo độ phủ thiếu và trạng thái thực tế riêng; prediction không bị xóa chỉ vì partial; không báo full survey hay semantic PASS từ việc hoàn thành action. |

Kiểm local bằng `.venv/Scripts/python.exe` theo các module thay đổi; thêm replay trên byte gốc của `021095.txt` cho ca 1–3, [5], [18] và khối vượt trang. Nghiệm thu engineering cần đủ evidence của state/schema/execute/resume; nghiệm thu quyết định dừng sớm và chất lượng gom cần pilot model thật, được báo riêng.

#### Bổ sung quyết định triển khai sau review 24/11/2026

Người dùng yêu cầu “bổ sung vào kế hoạch đi rồi thực thi”. Đợt này được triển khai và kiểm local; không inference/deploy. Năm điều chỉnh dưới đây là tiêu chí của implementation, không phải bằng chứng model đã dừng đúng:

1. **Policy riêng, giữ baseline.** Thêm lựa chọn prepare `--survey-completion-policy model_controlled_v1`, chỉ dùng cùng `--survey-first` và reranker. Mặc định `full_coverage` giữ gate đầy đủ đang có. Bind policy trong plan/run identity; run không tự đổi policy và namespace cũ không resume với binding mới. Không thêm ngưỡng coverage cứng, số needs tối thiểu hoặc điểm model do host suy đoán. Thiết kế mới có thể đổi recall: đánh giá omission và recall phần chưa đọc cùng token/cost; không nghiệm thu chỉ từ việc ít lượt hơn.
2. **Phase rõ và prompt đồng bộ.** Context/payload có `survey.phase` chuẩn, không suy phase chỉ từ tên tool. Cập nhật cả full instructions và `prompt_profiles.py`/registry/recovery: hoàn thành survey có thể còn unread/unresolved, nhưng không được gọi đó là hoàn thành toàn án. Packet chỉ có complete/reopen, hoặc vừa assess vừa group, vẫn dùng đúng prompt survey. Giữ `SURVEY PHASE`, source/attribution/identity obligations, schema và exact frozen prompt count/send như profile hiện hành.
3. **ID nguồn tách revision quyết định/nhóm.** Một source-span ID ổn định có thể có nhiều decision revisions. Khi search tiêu thụ nhóm, lưu immutable member revisions, rendered query/hash, supports và kết quả liên kết query/permit. Sửa thành viên đã consumed phải fork revision mới; không mutate root/member đã dùng tại chỗ. Search X+Y → reopen/sửa Y phải giữ snapshot query X+Y cũ, không tự tái approve hoặc tìm lại X. Mở lại để đọc không tự thay quyết định hay clear assessed; chỉ action revise tường minh mới cho model đánh giá revision mới.
4. **Normalize trước closure.** Với completion revision đang chuẩn bị: verify source/ref → normalize exact/model-confirmed groups → partition/check rendered embedding cap → chụp closure snapshot → commit cùng phase retrieval. Snapshot gồm stable needs/member revisions, query text/hash và embedding profile/cap fingerprint; các nhóm không fit giữ unresolved, không chặn approved khác. Cấp permit phải khớp closure hiện hành và decision revisions; stale/đã consumed permit không tìm lại vì map reopen. Nếu cap/group đổi về sau phải quay survey và tạo closure mới, không sửa snapshot đã chốt.
5. **Final có truth table.** `survey_completed_by_model` và `survey_scope` là hai trục riêng khỏi query review. Chốt 0 needs với partial query case cho phép kết thúc partial với prediction rỗng khi selector đã sẵn sàng; không suy “không có citation”. Approved queue đã xử lý hết nhưng unresolved/deferred còn, hoặc candidate case đã chốt hết nhưng query case còn chưa xét đều giữ prediction và overall partial. Full query case/không còn need/query unresolved mới có thể complete. STOP/error/budget giữ đúng trạng thái, không bị completion đổi nhãn. Không dùng reason không-complete để vô tình kích fallback làm mất prediction.

Các hành động cụ thể: `complete_source_survey(reason)`, `resume_source_survey(reason)`, `skip_source_region(region_ref, reason)`, `skip_before_survey_region(region_ref, reason)`, `reopen_source_region(region_ref)`, `read_survey_region(region_ref)`, `show_survey_page(page_ref)` và trang needs riêng. `skip_before_survey_region` bỏ qua tường minh phần chưa assessed trước target rồi mở target; chỉ mở target bằng `read_survey_region` không bỏ qua phần trước. Skip chỉ áp phần chưa assessed trong region được offer; reopened region hiện lại kể cả khi raw đã giao, giữ lịch sử skip. Region/paragraph vẫn giữ source-stable refs và absolute byte offsets; lọc map không renumber nguồn. Cần có đường mở raw của đúng interval còn việc trong paragraph/region đã đọc một phần. Reopen sau search không đổi pha/membership khi còn query active; chỉ đọc query case được giữ nguyên, sửa/chuyển survey chờ ranh giới query.

| Survey closure và phần việc | Final khi model yêu cầu kết thúc |
| --- | --- |
| Chưa có closure | Chưa cho kết thúc theo policy; complete survey hoặc tiếp tục xử lý trước. |
| Closure 0 needs, query case còn unread/skipped/unresolved | Prediction `[]` nếu selector hợp lệ; `survey_scope=partial`, overall partial. Không là bằng chứng recall đầy đủ. |
| Approved chưa searched/deferred | Chưa cho final; tiếp tục xử lý hoặc defer rõ từng nhu cầu. |
| Approved đã xử lý, còn source need unresolved/deferred hoặc query case thiếu assessed | Giữ prediction hiện có, overall partial; giữ need IDs và phạm vi thiếu. |
| query case assessed đầy đủ, mọi need/query đã giải quyết | Cho complete; các guard nguồn/selection hiện hành vẫn áp dụng. |
| STOP/error/budget hoặc unknown request | Giữ trạng thái dừng và accounting hiện hành, không auto complete hoặc gửi lại unknown. |

Scope production bổ sung tường minh: `engine.py`, `source_gate.py` và module survey-policy/state mới; `runtime_snapshot.py`, `payload_planning.py` cho replay/cache dependencies; `query_options.py`/`query_navigation.py` cho map source-stable; `prompt_profiles.py`, `live.py` cho full/phase prompt và prepare binding; `catalog_descriptor.py` nếu cần mô tả actions mới. Context lịch sử chưa có policy mới dùng baseline; không sửa artifact đã seal. Test độc lập phải kiểm full replay ↔ incremental, closure/consumed revisions và map/exposure ở mọi boundary, không chỉ schema.

Phân trang needs phải cho phép gom hai nhu cầu nằm ở hai trang khác nhau. `select_source_group_root(source_need_ref)` chỉ ghim một approved/unconsumed need; giữ preview và đường đọc nguồn khi đổi trang. `group_source_needs` sau đó có thể nhận gốc đã ghim và needs ở trang hiện tại. Ghim không tự gom, không suy cùng authority, không tiêu thụ permit. Không đổ toàn bộ needs vào catalog để giải quyết phân trang.

Triển khai tách ba bước: (bước A) intervals/map/needs và invariants; (bước B) phase/revisions/normalization/final; (bước C) CLI/prompt opt-in và preflight. Thay đổi production không được tự bật early completion mặc định. Chạy tests liên quan và full CM4 khi integration xong; chuẩn bị namespace mới, báo rõ local PASS khác chất lượng dừng sớm cần model pilot.

#### Checkpoint triển khai local 24/11/2026

Đã triển khai A–C trong `engine.py`, `source_gate.py`, module mới `survey_policy.py`, `prompt_profiles.py`, `live.py` và evaluator. Runtime generic replay đã lưu toàn context nên không cần sửa reducer/navigation chung. Bản cuối **257 CM4 + 92 shared/evaluator = 349 test PASS**. Policy mới opt-in; full coverage giữ mặc định và differential baseline 10 stage đạt. Xem [báo cáo và receipt cuối](../../reviews/cm4_model_controlled_survey_20261124/REPORT.md).

Closure được kiểm nguồn, normalize và fit rendered embedding cap trước commit. Stable source-span IDs tách decision revision/group fingerprint; consumed snapshots bất biến, stale permit bị chặn ở schema và host. Có đường ghim root để gom needs qua trang. Reopen raw không clear assessed hoặc tự rerun. `survey_completed_by_model` chỉ phản ánh closure hiện hành còn active; resume trả false, `survey_completion_count` giữ số lần chốt lịch sử. Payload giữ số khoảng còn việc thay danh sách toàn bộ intervals; closure/final/inspect giữ đủ spans. Mọi thay đổi payload nằm trước exact count/freeze.

Preflight cuối `021095.txt [0,927)`: full/full **7.982** và compact/phase **4.879 token**, giảm 38,9% trong cùng policy/packet. Baseline compact/phase có **3.443 token** với `[0,929)`; browser/actions mới vẫn có overhead. Không dùng phép đo packet đầu này để khẳng định giảm tổng token hoặc bảo toàn recall. Cả ba namespace cuối đều **0 provider requests**; code/source/frozen count verified. Không inference/deploy; cần namespace mới và pilot người dùng/AG để kiểm omission, recall/F1, tổng usage kể cả lỗi/retry và tốc độ end-to-end.

<a id="bổ-sung-sau-pilot-24112026-đọc-a-phải-tiến-được-khi-context-lớn-lên"></a>

#### Bổ sung sau pilot 24/11/2026: đọc query case phải tiến được khi context lớn lên

Pilot `cm4-model-survey-pilot-20261124-165720` phát hiện từ T03 host trả navigation-only rỗng: full counter của vùng hiện hành vượt 8.500, catalog model-survey loại tool fallback cũ nhưng guidance vẫn trỏ tới nó; explicit read vùng 1.024 byte không có nhánh fit. T03–T25 có 23 request rỗng, 85.776 input token. 349 test và preflight đầu trước đó chưa kiểm tình huống state tăng sau batch đánh giá; không coi chúng là nghiệm thu live mới. [Báo cáo sửa và audit artifact](../../reviews/cm4_survey_read_fit_20261124/REPORT.md).

Yêu cầu bổ sung: dùng cùng source-bound fitter cho auto-next, explicit read/skip-before target và current span bị unfit. Chia theo UTF-8 để vừa budget, ghi requested/offered/pending offsets; phần còn lại vẫn chưa giao/chưa assessed. `survey_browser.read_continuations` phải cấp ref tail riêng để model đọc tiếp **trước khi đánh giá**; chỉ metadata pending mà map vẫn trỏ về prefix cũ là chưa đạt. Preview không commit overlay; admission/replay giữ đúng vùng đã fit và exposure chờ receipt. Nếu raw tối thiểu không fit, trả `unfit` trước admission để runner dừng context rõ ràng, không gửi lại packet rỗng. Không tự skip/close vì thiếu budget; không tăng cap, đổi model hay global loop guard.

**Quyết định sau phép đo post-T02:** fitter dùng full counter giao được 256 byte ở đầu nhưng chỉ **6 byte** ở tail, dù compact còn headroom. Đây là diagnostic chưa đạt tính sử dụng; không nghiệm thu chỉ vì raw khác rỗng. Vì vậy riêng `model_controlled_v1` dùng evidence policy version **`model_survey_rendered_fit_v1`**: thử candidate raw đã kiểm nguồn, render catalog/instructions và exact frozen count bằng chính InputPolicy; accept hoặc chia tiếp theo số token thực sẽ gửi. Policy fingerprint và metadata `survey_read.budget_policy` ghi lựa chọn này. Full-coverage vẫn `legacy_evidence_plan_v1`, giữ packet/counter baseline; không áp thay đổi này toàn pipeline. Khi không có InputPolicy trong fixture, nhánh thử giữ fallback full-planner được gắn nhãn. Lỗi budget có loại riêng; không nuốt lỗi binding/schema để tiếp tục. Trước admission vẫn kiểm fresh nguồn và freeze/count lại đúng body/schema, cùng literal spec khi send.

Regression phải gồm T01/T02 → T03/T04 trên source gốc và tokenizer pin, explicit read qua nhiều bước, catalog growth, subset ref chưa nằm trong catalog cũ, UTF-8, pending tail, no-fit, preview/admission/restart, frozen spec và baseline differential. Local PASS khác pilot model; chạy lại namespace mới bởi người dùng/AG, giữ nguyên run STOP lịch sử.

Checkpoint cuối sau sửa: **267 CM4 + 92 shared/evaluator = 359/359 PASS**, differential baseline 10 stage giữ nguyên. Trigger scripted từ context sau T02 cấp trọn `[1302,2326)` tại **6.455/8.500 frozen input token**, tiếp tục đọc vùng kế tiếp sau restart và giữ 1.300 assessed bytes. Đây là context seed với map fixture, không full ledger replay. Preflight binding cuối **4.919 token**, không provider; chưa có live/quality sau sửa. Xem receipt và giới hạn ở báo cáo mới.

#### Bổ sung sau pilot 150 lượt: context request phải tạo progression

Pilot `cm4-rendered-fit-pilot-20261124-191750` không còn packet rỗng nhưng T04–T150 lặp cùng 54 byte `[1899,1953)` cắt ngang từ. `need_more_context` là yêu cầu hợp lý; host giữ mép packet cũ và báo lỗi quote thay vì tạo việc đọc thêm. 147 lượt cùng mảnh tiêu tốn 848.652 input token; run chưa retrieval. Giữ ledger/receipts/semantic review và [audit/báo cáo mới](../../reviews/cm4_context_request_20261124/REPORT.md), không sửa lịch sử để coi run dừng là tiết kiệm.

- Tách `survey_read.logical_scope` của paragraph khỏi `requested/offered` packet. Auto refill từ byte còn việc tới phạm vi paragraph, vẫn vừa exact frozen budget và giữ skip. Explicit read giữ phạm vi được chọn, trừ khi model xin context.
- `need_more_context` không selector là request hợp lệ, unresolved và không settle. Selector được cung cấp vẫn phải giữ đúng anchor/source; batch các target độc lập không được chặn nhầm.
- Lưu context-request lineage riêng và fulfill bằng đọc query case trước/sau tại admission; không tự resolve nhu cầu pháp lý vì đã giao context. Preview không commit; exposure chờ receipt. Đóng survey dừng auto context fulfill; resume chỉ mở lại công việc còn đó.
- Chặn request lặp theo **target + actual query case evidence**, không dùng reason text/revision. Evidence query case bên cạnh mới có thể thay đổi ý nghĩa nên vẫn cho xét lại target; không cấm mọi quote trong paragraph. Danh sách fingerprint chỉ ở canonical dispatch, không tăng input lịch sử.
- Khi không có context mới để auto đọc, giữ route đọc nguồn/neighbor/defer/blocker và quyết định model. Skip phải chặn auto reread, kể cả skip toàn paragraph: browser-only có chủ đích, còn hidden read và complete survey nhưng không assessment khi không có raw. Không tự chốt survey/no-search hoặc đổi global LoopGuard để che lỗi.

Nghiệm thu phải replay T01–T03 bằng quyết định đã ghi trên byte gốc, rồi kiểm T04 nhận vùng vượt `1953`; fault-inject fragment 54 byte và gửi đúng yêu cầu T04 để kiểm fulfill context, giữ 1.897 assessed bytes. Thêm target/selector/batch, context mới ở neighbor, backward context, closure/resume, partial/all skip, hidden read, unfit, preview/admission/restart. Đây là scripted offline replay, không gold hay pilot model; dùng namespace mới, người dùng/AG chạy inference/deploy theo phân công.

Checkpoint cuối: **373/373 local tests PASS**, reviewer độc lập 14 ca cuối PASS, baseline differential 10 stage đạt. Hai phép kiểm source/tokenizer thật cấp `[1899,2551)` **652 byte** ở **6.585/6.720 frozen token**, giữ 1.897 assessed bytes và unresolved; preflight cuối **4.931 token**, 0 provider calls, binding verified. Chưa có pilot sau sửa hay quality/F1; các con số PASS trước đó không bao phủ lỗi lifecycle context request này.

### 5.7. Kế hoạch sửa năm lỗi host phát hiện qua audit — 24/11/2026

**Trạng thái cập nhật 25/11/2026: đã triển khai H1–H5 và kiểm local theo yêu cầu “sửa đi”.** Thiết kế bên dưới được giữ để truy vết; checkpoint nghiệm thu ở cuối mục 5.7.8 và [báo cáo mới](../../reviews/cm4_host_stall_fixes_20261124/REPORT.md) là trạng thái hiện hành. Không inference/deploy/commit/push. Các checkpoint 373 test PASS phía trên thuộc bản sửa pilot trước, không phải bằng chứng cho H1–H5.

#### 5.7.1. Evidence, nguồn gốc và thứ tự ưu tiên

Audit nằm ở [probe.py](../../reviews/cm4_host_stall_audit_20261124/probe.py) và [findings.json](../../reviews/cm4_host_stall_audit_20261124/findings.json). Probe tạo Engine/ledger disposable, dùng scripted protocol fixtures, 0 provider calls; không sửa run lịch sử. Fixture xác minh state/schema/đường điều hướng, không phải passage pháp lý hay nhãn COLIEE. Muốn tái hiện audit hiện tại:

```powershell
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_host_stall_audit_20261124/probe.py
```

| ID | Lỗi đã tái hiện | Nguồn gốc so với commit nền `9f75d5a` | Hậu quả và ưu tiên |
| --- | --- | --- | --- |
| H1 | Hai quyết định con phủ hết target nhưng need cha vẫn unresolved; context request đã resolved | Quy tắc supersede chỉ xét một quyết định đã có ở code cũ; context-request state mới chưa reconcile cùng source need | Trạng thái công việc sai, final partial dù target đã được thay thế; ưu tiên 1 |
| H2 | Cùng batch lỗi/scope được sửa liên tục, `retry_allowed=true` dưới mode warn | Hai nhánh ép retry đã có trong code cũ, không phải regression mới | Có thể tiếp tục gọi model vô hạn mà không thay evidence; ưu tiên 1 |
| H3 | Context attribution candidate case từng giao nhưng vắng ở payload hiện tại không có route đọc lại trực tiếp | Đã có trong code cũ: dùng historical delivery để ẩn tool; fallback current-only chỉ có cho query case citation | Model thiếu context hiện hành, phải tìm vòng hoặc bỏ xét; ưu tiên 2 |
| H4 | Quote hợp lệ đi cùng need_more_context làm biến mất mọi nhánh quote của paragraph | Điều kiện quote-recovery quá rộng có sẵn; tương tác với first-class context request mới | Chặn cả target độc lập hợp lệ, có thể gây thêm vòng sửa/read/defer; ưu tiên 1 cùng H1 |
| H5 | Ghim lại root hiện hành vẫn success, tăng revision và tiếp tục được offer | Tool ghim root là bổ sung mới, thiếu kiểm no-op | Tiêu tốn lượt cho thao tác không thay đổi state; ưu tiên 3 |

Không mặc định cả năm đã xuất hiện trong pilot thật. H1–H5 là lỗi/đường lặp hiện được tái hiện local; hai pilot trước chứng minh các lỗi đọc/context khác đã ghi riêng. H2 là coupling không phù hợp giữa warning policy và repair policy, không phải lỗi đếm token hay provider.

#### 5.7.2. Invariants áp dụng cho mọi sửa đổi

1. Host chỉ xử lý quan hệ nguồn, spans, lineage và tính hợp lệ của hành động; model vẫn quyết định cần nguồn nào, cùng authority hay không, đọc sâu bao nhiêu, chọn candidate case và chốt survey.
2. Delivered, present-in-current-payload, assessed và consumed là các trạng thái khác nhau. Preview không commit; admission chưa là exposure; receipt không tự settle text.
3. Không dùng tăng revision, đổi reason, request ID hoặc alias mới để coi là evidence/progress mới. Đọc lại có chủ đích vẫn được phép nhưng không tăng new-source coverage.
4. Không sửa closure/consumed decision/query snapshots, ledger, manifests, seal hoặc báo cáo lịch sử. Mọi transition mới phải có durable event để full replay và incremental runtime thống nhất.
5. Không tăng cap, đổi model/output cap/chunk retrieval/reranker, không tự chuyển full-coverage sang model-controlled. Giữ exact rendered-fit riêng policy opt-in và baseline evidence policy đang có.
6. Không giải quyết loop bằng tự no-search/approve/close. Khi không còn đường hợp lệ, báo blocker/partial/no_progress đúng trạng thái và giữ validated selection theo contract hiện hành.

#### 5.7.3. H1 — reconcile need cha theo hợp quyết định con

**Ví dụ cấu trúc:** need cha `[0,34)` xin context. Model chấp nhận hai quyết định nguồn `[0,17)` và `[17,34)`. Hiện `context_requests.status=resolved`, nhưng row source-gate `[0,34)` vẫn unresolved; `progress.complete=false`, final partial với stale ID.

**Cách sửa đề xuất:**

- Thêm helper reconcile trong `source_gate.py`, chạy trên working context sau khi toàn bộ single/batch assessment commit thành công. Dùng chung kết quả đó để reconcile context requests trong `survey_policy.py`; không để hai nơi tự quyết định theo hai quy tắc khác nhau.
- Bản sửa đầu chỉ tự supersede các unresolved source rows đại diện context request/placeholder đã có target span xác định. Một semantic need độc lập không được tự xóa chỉ vì text quanh nó đã đọc hay được gắn support.
- Tập quyết định thay thế phải cùng source hash, paragraph và thuộc live revision lineage tương thích. Chỉ lấy primary/settled spans của quyết định model thực sự đã chấp nhận (`search_needed`/`no_search_needed` với trạng thái tương ứng). Không lấy raw exposure, previews, supports, need_more_context, skip, deferred, superseded hoặc revision đang chờ sửa làm coverage giải quyết target.
- Union và clip các spans hợp lệ vào target. Nếu còn gap, giữ unresolved; không bridge khoảng trống và không lấy bounding interval của nhiều mảnh làm coverage.
- Khi phủ kín, đánh dấu need cha `superseded`, lưu danh sách quyết định thay thế và provenance của transition. Không gán cho need cha nhãn semantic mới. Các con giữ nguyên search/no-search; approved search của con vẫn phải được xử lý trước final.
- Sau reconcile, progress/final/needs browser phải dùng trạng thái canonical mới. Context request liên quan đánh dấu resolved bởi các decision refs đó; trạng thái resolved của request có nghĩa công việc target đã được thay thế, không chứng minh đúng luật hoặc đủ recall.
- Reconcile phải idempotent: chạy lại không tạo history/event/revision phụ. Không tự gọi lại search, không sửa consumed snapshots hoặc closure đã tạo. Revision mới chỉ normalize trong live context trước closure mới.

**Encoding metadata đề xuất:** giữ source hash/offsets/ref/decision và các trường kết quả hiện có. Thêm `replacement_refs: [ref, ...]` cùng lý do thay thế rõ; reader tiếp tục chấp nhận `replacement_ref` đơn cũ. Không tự đổi ref nguồn hoặc biến nhiều decisions thành một proposition ghép. Nếu cần audit transition, dùng trường versioned hoặc event projection thay vì sửa record lịch sử.

**Ca kiểm bắt buộc:** hai/một/nhiều quyết định con; thiếu 1 byte; overlapping spans; UTF-8 boundaries; hỗn hợp approved search và screened no-search; typed support không được settle; deferred không giải quyết target; cùng span khác source/paragraph/revision; consumed/fork; rejected batch không reconcile một phần; restart/full replay/incremental và reconcile lặp không thay state. Final hết stale ID nhưng vẫn partial nếu còn query/source work khác.

#### 5.7.4. H2 — repair có giới hạn theo input lỗi, độc lập LoopGuard

**Điểm sửa:** `tool_repair.py::bind_repair`, nhánh `ToolSemanticError` của reply và nhánh provenance failure của action execution trong `engine.py`; `runtime_snapshot.py` nếu index repair/quarantine thay encoding.

Không chỉ xóa hai dòng ép retry rồi dừng mọi run ở lần sai thứ hai: cần tránh chặn một lỗi mới/target mới và giữ đường xử lý đơn giản hơn cho model.

**Luồng đề xuất:**

1. Lần đầu input gây lỗi: ghi receipt trung thực, trả mã lỗi/field/refs/hint và một cơ hội sửa cùng lỗi đó.
2. Nếu tái gửi cùng nội dung lỗi trên cùng target/evidence: ghi hết usage của lượt đã nhận rồi đóng scope sửa đó; `warn` không mở lại scope.
3. Khi có fallback xác định được, chuyển action space sang fallback đó. Ví dụ `invalid_survey_batch` do trùng/overlap: tạm loại batch cho view/evidence đó, giữ single assessment và read/context/blocker hợp lệ. Không tự chọn nội dung assessment thay model.
4. Input đã sửa hợp lệ vẫn được thực thi; target mới/evidence thật mới không bị scope cũ khóa. Một lỗi validation khác không bị đánh đồng chỉ vì cùng tool.
5. Nếu không còn fallback/hành động hợp lệ, dừng rõ `repeated_tool_input_rejection`/no_progress. Không gọi đó là complete và không dùng fallback selection làm mất prediction đã được validated. Terminal prediction chỉ được dựng qua selector/provenance guard hiện hành; không copy một draft chưa hợp lệ.

**Khóa repair đề xuất:** bind tool, error code, target source/need/query/candidate identity, actual relevant evidence và normalized phần args gây lỗi. Chuẩn hóa aliases về canonical refs/spans; loại reason/free-text giải thích không ảnh hưởng validation, request ID và context revision. Scope hiện tại thường thiếu error/target detail nên không tái dùng nguyên xi để quarantine toàn tool. Chỉ normalize những phần không thay nội dung lỗi; nếu chưa phân loại được error thì dùng hành vi fail rõ, không suy đoán args tương đương.

**State/encoding:** giữ `cm_tool_repair` và receipt usage. Bổ sung versioned identity/status để phân biệt correction đang mở, exhausted và fallback/quarantine đang áp dụng. Lưu canonical durable scope trong ledger; runtime chỉ index nó, không có bộ đếm RAM độc lập bị reset sau restart. Prompt chỉ gửi lỗi mới nhất và lựa chọn còn hợp lệ, không gửi toàn history fingerprint. `LoopGuard=warn/stop` vẫn điều khiển semantic progress chung, không điều khiển quyền gửi lại cùng input bị host từ chối.

Schema/catalog và host execution guard phải nhất quán; request cũ/stale hoặc gọi trực tiếp không bypass quarantine. Quarantine không làm mất read/defer/partial/blocker routes còn hợp lệ; không cấm revisit nguồn có chủ đích chỉ vì raw chưa đổi. Failure phải atomic: rejected batch không commit decision, không tiêu thụ permit và không cập nhật exposure ngoài receipt đã nhận.

**Ca kiểm:** lặp cùng batch trùng span; sửa đúng ở lượt sau; cùng tool nhưng error khác; target khác cùng payload; alias/reason/revision đổi nhưng lỗi không đổi; source window thực sự mới; provenance repair qua nhánh thứ hai; restart không mở lại quota; fallback singles thực thi; không có fallback dừng rõ và giữ selection hợp lệ; malformed/error/retry/unknown accounting đủ. Thử cả `warn` và `stop`, không gọi provider.

<a id="575-h3--đọc-lại-attribution-b-khi-thiếu-trong-payload-hiện-hành"></a>

#### 5.7.5. H3 — đọc lại attribution candidate case khi thiếu trong payload hiện hành

**Điểm sửa:** `passage_review.py` phần purpose-target planning và extra-target continuation; `engine.py` chỉ khi cần truyền metadata/count/repair liên quan. Tái dùng cơ chế source-bound read hiện hành, không thêm retrieval/reranker call để lấy lại đoạn đã biết.

Hiện route attribution dùng `historical_delivered + current` để quyết định còn gap không. Sau khi attribution đã giao hết, đổi sang identity có thể loại attribution khỏi current payload nhưng tool vẫn bị giấu. query case citation có current-only fallback; candidate case attribution chưa có.

**Planning đề xuất:**

- Tính riêng `historically_missing` và `currently_missing` cho đúng source-bound purpose span. Có lịch sử giao không có nghĩa model còn nhận text ở request hiện tại.
- Ưu tiên đọc gap chưa từng nhận; nếu đã nhận hết nhưng thiếu trong payload hiện hành thì offer route reread tường minh. Metadata có `read_mode=new_content|revisit` (tên thiết kế) và target span rõ; reread không được báo new coverage.
- Target gắn query/candidate/source hash/purpose/requested interval. Không dùng ephemeral alias để đổi identity hoặc ghép raw disjoint thành text liên tục.
- Với span quá budget: giữ requested target cùng offered span/cursor/pending. Lần continue phải tiến trong target; không reset về đầu mỗi khi identity/attribution luân phiên thay `extra_target`. Nếu cần lưu vị trí theo purpose thì đó là reading state, không thêm semantic assessment.
- Identity, attribution và rule refs vẫn đúng vai trò. Không tự nhận diện speaker bằng vị trí hoặc tự thêm supported/select vì đã đọc context.
- Giữ một route quay lại attribution sau khi đổi identity view. Khi attribution đã nằm đủ trong current payload, không cần offer cùng thao tác vô ích; model vẫn có các nguồn/read routes hợp lệ khác.
- Exact budget vẫn là gate, cùng source verification và receipt exposure. Nếu metadata/context không fit tối thiểu, báo rõ unfit hoặc lựa chọn subdivision hợp lệ; không offer target luôn trả cùng prefix không có continuation.

**Ca kiểm:** đúng sequence fixture audit `open candidate case → attribution trái → attribution phải → identity → đọc lại attribution`; context hiện tại đủ thì không thêm no-op; raw lớn phân trang nhiều lần; xen kẽ identity rồi quay lại; restart giữa trang; new-content/revisit usage khác new coverage; source drift/case/query mismatch; hiện/ẩn tool khớp schema; request identity check chỉ dùng refs có trong packet phù hợp. Kiểm thêm original legal candidate case bằng nguồn thật cho provenance/layout, không coi đó là semantic PASS.

#### 5.7.6. H4 — quote recovery phải dựa trên lỗi resolve thật

**Điểm sửa:** `source_gate.py` phát metadata resolve rõ và `engine.py::_gate_catalog` sử dụng nó cho cả single/batch descriptor/schema. Giữ target-scoped duplicate-context guard đã có trong `survey_policy.py`.

- Tách kết quả resolve selector khỏi quyết định search/no-search/need_more_context. Đề xuất trường có version như `selector_resolution.status=bound|missing|not_found|ambiguous` và `input_kind=ref|quote|none`; đây là trạng thái host resolve nguồn, không nhãn suy luận.
- Một quote đã bind đúng có thể vẫn cần context semantic; row đó giữ anchor và không bật quote recovery. No-selector need_more_context hợp lệ dùng `none`, không bị gán missing-selector error.
- Chỉ `missing/not_found/ambiguous` theo đúng contract input mới đưa target vào recovery tương ứng. Đừng suy từ `status=unresolved` hoặc chỉ nhìn thấy trường `proposition_quote`.
- Không loại quote của cả paragraph hoặc các need độc lập. Nếu một quote không hợp lệ cần hướng sang refs/suggestions, scope giới hạn ở lỗi/target đang sửa; các action khác vẫn giữ nguyên khi hợp lệ.
- Giữ đúng một primary ref hoặc quote, exact source normalization và ambiguous-match confirmation; không mở rộng sang fuzzy autoaccept. Supports không settle nguồn. Single/batch schemas, catalog và host validation phải cùng quy tắc.
- Reader cho context chưa có metadata mới: phân loại từ kết quả resolve thực có thể xác minh; không mặc định mọi unresolved quote là sai. Plan/code binding mới chặn resume namespace không tương thích; không sửa ledger cũ để thêm kết quả suy đoán.

**Ca kiểm:** quote hợp lệ + context request rồi quote mệnh đề thứ hai; ref và quote cùng target hợp lệ; quote không tìm thấy; nhiều vị trí trùng; quote normalized an toàn; no-selector context request; missing selector ở positive/negative thật; nhóm batch có target độc lập; quote cũ lặp cùng evidence vẫn bị guard tương ứng chặn. Negative-only/source refs và confirmed suggestions giữ contract trước đó.

#### 5.7.7. H5 — ghim root là thao tác phải đổi state

**Điểm sửa:** `survey_policy.py` dựng catalog/schema, `engine.py` verify/execute action. Không gộp việc ghim root với quyết định hai needs cùng authority.

- Enum chọn root loại root hiện đang ghim. Không còn root khác eligible thì bỏ tool; root hiện hành vẫn xuất hiện ở selected-root metadata và vẫn dùng để group qua trang.
- Trước commit, kiểm key tồn tại, approved/unconsumed, thuộc survey phase và khác current root. Gọi trực tiếp/stale schema không được bypass.
- Root không đổi: không báo một mutation thành công mới, không tăng survey revision, không ghi progress giả. Nếu model đã gửi action trả phí thì receipt/accounting vẫn giữ nguyên; xử lý input stale/no-op có feedback/fallback phù hợp H2, không xóa request đã nhận.
- Khi root trở thành grouped/consumed/revised/deferred, reconcile selection ở đúng working context; không âm thầm tái approve hoặc chuyển root sang một need khác theo suy đoán host.
- Explicit reread/revisit nguồn không bị xem như pin no-op. Ghim X → page khác → group X+Y là hành vi hợp lệ cần giữ.

**Ca kiểm:** X ghim rồi không còn X trong pin enum; có Y thì chỉ cho chuyển Y; không có Y thì tool vắng; bypass host bị chặn mà state/revision không đổi; root consumed/revised không còn eligible; group qua trang và root source read refs giữ đủ; preview/restart giống nhau; không đọc/fetch nguồn mới chỉ vì pin.

#### 5.7.8. Tổ chức triển khai và nghiệm thu cuối

Triển khai theo các nhóm tuần tự để tránh hai agent cùng sửa `engine.py`/`source_gate.py`:

1. **H1 + H4:** thống nhất target/selector/lineage state, reconcile atomic sau assessment batch. Chốt metadata/status reader và các ca partial-union trước khi đổi repair.
2. **H2:** tách repair policy khỏi progress warning ở cả hai nhánh, durable correction/quarantine và fallback. Kiểm accounting/final trước thử loop dài.
3. **H3:** khôi phục current-context reread và continuation purpose của candidate case; không mở rộng candidate shortlist hoặc đổi packet budget.
4. **H5:** loại pin no-op và kiểm host; sau đó chạy toàn bộ integration cùng nhau.

Main đọc evidence, chốt scope và nghiệm thu; một `implementer` sở hữu production xuyên các nhóm. `tester` hoặc `tester_advanced` theo AGENTS.md sở hữu test riêng/review độc lập, không sửa production. Tối đa hai subagent; tester phải kiểm bản code cuối. Không âm thầm đổi model nếu role hết hạn mức; Main kiểm trực tiếp phần còn lại hoặc báo rõ giới hạn. Đây là phân công dự kiến khi được giao triển khai, không phải đang chạy agent trong đợt viết tài liệu này.

Đầu ra từng nhóm: diff phạm vi nhỏ, test/repro trước-sau, production binding, status/schema changes được mô tả rõ và hạn chế. File test dự kiến: `test_source_need_reconciliation.py`, `test_bounded_input_repair.py`, `test_attribution_revisit.py`, `test_selector_resolution_recovery.py`, `test_group_root_noop.py`; ưu tiên mở rộng suite có sẵn nếu phù hợp, không test chỉ sao chép implementation.

| Gate cuối | Tiêu chí đạt |
| --- | --- |
| Năm probe audit | Các trạng thái sai cũ không còn; cập nhật acceptance riêng, giữ nguyên receipt audit cũ. Không làm audit cũ trông PASS bằng sửa lịch sử |
| query case source state | Không stale unresolved từ complete child coverage; gaps/semantic uncertainty còn thì không tự xóa; queue/search/provenance nguyên |
| Repair progression | Cùng lỗi/evidence không mở vòng sửa vô hạn; fallback thực thi được; target/corrected input mới không bị khóa nhầm |
| candidate case context availability | Context từng đọc nhưng vắng current vẫn đọc lại được; continuation tiến theo source spans, không bịa attribution |
| No-op và action consistency | Không offer pin hiện hành; schema/catalog/host guard cùng điều kiện; không có guidance trỏ tool đã bị loại |
| Runtime boundaries | Preview read-only; admission/receipt exposure phân biệt; failed batch atomic; full replay/incremental/restart cùng state; unknown không resend |
| Regression | Chạy CM4 full, shared/transport/timing/evaluator phù hợp thay đổi, source-bound cap và frozen count/send. Baseline differential chỉ loại khác biệt contract đã khai báo, không bỏ qua state quan trọng |
| Real-source scripted replay | Giữ hai pilot gốc; replay chuỗi quyết định đã ghi và probe source candidate case với hash/offsets thật. Fixture/gold/model decision được phân biệt |
| Preflight mới | Fresh namespace, code/policy/schema/tokenizer binding khớp, exact payload count/cap, 0 inference trong đợt Codex local |
| Pilot sau sửa | Người dùng/AG chạy theo phân công; báo tất cả request/token/latency/retry/error/unknown, context availability và decision coverage. Không dùng ít lượt/dừng sớm làm chứng minh recall hoặc noninferiority |

Sửa này chỉ thuộc host; không cần deploy lại worker khi API `prompt/schema/max_tokens` và reranker không đổi. Code/prompt/schema binding đổi thì prepare namespace mới; không resume STOP runs cũ. Không sửa snapshot đã seal, không commit/push hoặc gọi inference/deploy trong đợt triển khai local này. Nếu triển khai thay đổi action space, semantics repair hoặc encoded state ngoài thiết kế này, cập nhật plan/version và regression tương ứng trước nghiệm thu.

**Checkpoint nghiệm thu H1–H5 — 25/11/2026:**

- Đã triển khai ở `engine.py`, `source_gate.py`, `survey_policy.py`, `tool_repair.py`, `passage_review.py`, `runtime_snapshot.py`, `model_view.py`. Hai module regression/acceptance mới kiểm 23 ca; tổng cuối **304 CM4 + 92 shared/evaluator = 396/396 PASS**. Tester độc lập đã kiểm nhánh provenance, Main kiểm/rerun bản cuối sau khi agent hết hạn mức; không đổi model thay thế.
- H1 bổ sung `replacement_refs` và `replacement_context_parents` host-only: source need ref/stable ID/revision/**context_request_binding** của parent. Parent revision 2 được thay bởi child source IDs mới revision 1 khi lineage đúng; child/parent link/request generation cũ không resolve target mới. Chỉ stamp quyết định được chấp nhận sau request, không retrofit history hoặc dùng text đã giao/supports làm primary coverage.
- H2 `cm4-repair-v2` ghi tool/error/target/input/evidence canonical, durable qua restart. Batch lặp chuyển single fallback: `correction_allowed=false`, `fallback=single_assessment`, `retry_allowed=true` cho hành động fallback còn hợp lệ; schema và host chặn batch cùng target/evidence. Lỗi lặp không fallback dừng no_progress, validated selection giữ qua selector/provenance guard. Hai nhánh warn override đã bỏ.
- H4 `selector_resolution` phân biệt bound/none/not_found/ambiguous. Quote hợp lệ + need_more_context không tắt quote khác; failed quote đầu giữ unresolved/suggestions, lặp cùng quote/evidence chuyển bounded repair. Ref/quote mới vẫn được chọn, không fuzzy autoaccept hoặc paragraph-wide quote ban.
- H3 đọc lại attribution theo context hiện tại và giữ cursor purpose khi đổi identity/restart; kiểm thêm bytes/hash gốc `070847.txt` với retrieval/query case-decision fixture, không kết luận semantic query case → candidate case. H5 không offer root hiện hành và host từ chối no-op mà không mutate revision; pointer lịch sử không eligible được catalog/guard lọc, không tự chọn root khác.
- Baseline strict byte-parity không áp dụng nguyên xi vì metadata H3/read intent và host-only H4 guard mới. Differential 10 stage có normalization hẹp đã kiểm metadata/ref/accounting, giữ source/schema/semantic state; stage B_open tăng 9 fixture-count token được ghi đủ. Không bỏ accounting vô điều kiện hoặc gọi đây là token tiết kiệm.
- Preflight `cache/cm4-host-stall-fixes-final-20261125` có **4.930 token**, exact frozen count/source/binding verified, **0 provider calls**. Replay source T01–T04 giữ tiến trình, 1.897 assessed bytes. 225 file lịch sử được hash trước/sau và giữ nguyên. Bản audit lỗi cũ không được ghi đè; acceptance nằm ở thư mục report mới.
- Chưa có pilot live sau H1–H5, semantic/F1/noninferiority hoặc tổng usage tiết kiệm. AG prepare namespace mới theo binding cuối; không resume run/preflight trung gian. Không cần deploy lại worker cho các sửa host này; chưa commit/push.

<a id="6-host-ghi-kết-luận-b-theo-nhãn-định-danh"></a>

## 6. Host ghi kết luận candidate case theo nhãn định danh

Thiết kế ngày 23/11/2026. Dùng lượt chốt định danh hiện có. Trong lượt này, `conclude_candidate` nhận một trường `identity_relation` thuộc enum, kèm các ref trong packet và một câu đối chiếu ngắn. Host dùng duy nhất nhãn hợp lệ để suy ra quyết định. Schema lượt chốt bỏ các trường `decision` và `disposition` do model điền. Kết quả lưu vẫn có `decision` và `disposition` cho các bước đọc kết quả hiện tại.

| `identity_relation` do model trả | `decision` do host ghi | `disposition` do host ghi |
| --- | --- | --- |
| `same_decision` | `select` | `confirmed_identity` |
| `different_decision` | `not_select` | `different_decision` |
| `insufficient_evidence` | `not_select` | `insufficient_identity` |

- Model đối chiếu lời dẫn của query case với phần xác định chính candidate case và nguồn của quy tắc trong candidate case. Với `same_decision`, nêu dấu hiệu riêng nối query case với chính candidate case và đối chiếu các phản chứng hiện rõ. Với `different_decision`, nêu dữ kiện chỉ sang quyết định khác. Với `insufficient_evidence`, nêu điều còn thiếu. Cùng câu luật chỉ là dấu hiệu giống nội dung. Có thể xác nhận bằng tổ hợp số hồ sơ, người ra quyết định và kết quả khi tên án hoặc citation bị che.
- Giữ ref query case, ref định danh chính candidate case và ref quy tắc với vai trò hiện có. Khi xác nhận cùng án hoặc nêu mâu thuẫn, chỉ rõ ref query case và ref candidate case làm căn cứ cho nhận định đó. Host kiểm enum, cặp `(search_query_id, B)`, vai trò và provenance của ref, và điều kiện chưa có kết luận. Câu đối chiếu được lưu để truy vết. Phán đoán ngữ nghĩa nằm ở model.
- Nhãn ngoài enum, ref sai vai trò hoặc ngoài packet, đầu ra thiếu hay lỗi schema/transport đều giữ candidate case ở `pending`. Một kết luận hợp lệ mới khóa kết quả của cặp. Mọi bước đọc thêm diễn ra trước khi đóng băng packet. Đường loại candidate case trực tiếp khi đang review giữ theo luồng hiện tại.

Ca kiểm offline gồm đủ ba nhãn và bảng ánh xạ, đầu ra hỏng giữ pending, ref sai vai trò và gọi lại sau khi đã ghi. Replay ngữ nghĩa dùng `070847.txt` ở [5] làm ca dương, `093948.txt` ở [18] làm ca phản chứng về cấp tòa, và packet chỉ có quy tắc giống nhau làm ca thiếu định danh. Kết quả host ánh xạ đúng và kết quả model đọc đúng được đo riêng. Nếu model đọc sai rồi trả `same_decision`, host vẫn có thể ghi sai dù giao thức hợp lệ.

## 7. Chốt trực tiếp khi khớp citation của chính quyết định

Kế hoạch ngày 23/11/2026. Phạm vi đường chốt trực tiếp là citation cụ thể của một quyết định. Tên án đứng ngoài quy tắc này. Sau khi một nhu cầu nguồn đã khóa đúng citation của khối query case, host tra citation trong chỉ mục tự định danh của corpus.

### 7.1. Bằng chứng ở hai phía

1. Ở query case, citation phải được gắn rõ với đúng khối viện dẫn của nhu cầu nguồn. Lưu ref nguyên văn và phạm vi khối. Khi một vùng có nhiều khối hoặc nhiều nguồn, xác nhận ref nào chỉ tới nguồn đang tìm trước khi tra.
2. Ở candidate case, citation phải thuộc phần tự định danh của chính candidate case. Bằng chứng đủ rõ là trường citation do nguồn cung cấp và gắn với candidate case, hoặc dòng có nhãn `Citation:` trong khối tự định danh có ranh giới rõ của chính quyết định. Regex tìm và chuẩn hóa kiểu viết của số citation, gồm khoảng trắng và dấu chấm tương đương. Vai trò tự định danh dựa vào phạm vi và ngữ cảnh của trường, không suy từ việc trùng số hoặc đứng gần đầu file. Metadata được trích bằng regex cần kiểm lại ref và vị trí nguyên văn trước khi dùng.
3. Citation nằm trong thân án, mục `Cases Cited`, trích dẫn của đương sự, phần mô tả quyết định cấp dưới, hoặc khối có vai trò chưa rõ chỉ là đầu mối. Ví dụ, các số trên dòng 137 của `083611.txt` thuộc án được văn bản đó viện dẫn. File này không được chọn tự động từ các số trên dòng đó. Bản đầu chỉ dùng khớp trực tiếp sau chuẩn hóa; tra citation song song có thể thử sau.

### 7.2. Ghi kết quả và kiểm hồi quy

- Nếu cùng citation xác định duy nhất một candidate case hợp lệ trong tập ứng viên và hai ref qua kiểm nguồn, host ghi ngay `select` cho nhu cầu đó. Lưu citation đã chuẩn hóa, ref query case, ref tự định danh candidate case, hash và byte offsets hai phía, cùng nguồn kết luận là đối chiếu trực tiếp của host. Đường này kết thúc nhu cầu mà không cần tìm passage, rerank hoặc hỏi model chốt candidate case. Khóa kết luận một lần và đưa candidate case vào phép tổng hợp kết quả cuối. Thống kê riêng ca host chốt bằng citation và ca model chốt bằng packet.
- Khi thiếu bằng chứng tự định danh, có nhiều án khớp, citation ở query case chưa rõ thuộc nguồn nào hoặc có xung đột, đi qua retrieval, top 10 passage và lượt kiểm định danh đã lên kế hoạch. Coverage của query case vẫn tính theo span đã xét. Việc khớp một citation không tự xử lý các nguồn khác trong query case.
- Kiểm ca duy nhất khớp đúng citation ở hai phía, tên án trùng mà citation khác, số chỉ nằm trong thân hoặc được án cấp dưới viện dẫn, phần mở đầu có số nhưng phạm vi mơ hồ, nhiều file có cùng citation, và ref/hash sai. Kiểm kết quả chốt trực tiếp đi vào tổng hợp cuối và được giữ khi resume. Đối chiếu `315 N.R. 175` với corpus thật; chỉ báo chốt trực tiếp khi tìm được ref tự định danh của án đích.

<a id="8-tự-quay-về-danh-sách-sau-khi-chốt-b"></a>

## 8. Tự quay về danh sách sau khi chốt candidate case

Kế hoạch ngày 23/11/2026. Pilot `cm4-map-loop-fix-ag-20261122-203215184` dùng 40 lượt `return_to_candidates`, nạp 129.631 input token cho các lượt đó. Đây là chi phí đo được của luồng cũ. Tiết kiệm thực tế cần đo sau khi triển khai.

- Luồng bình thường là **đọc candidate case → ghi kết luận một lần → hiện lại trang ứng viên**. Khi host ghi thành công `select` hoặc `not_select`, payload kế tiếp tự trở về trang ứng viên của cùng lượt tìm, giữ vị trí trang và hiển thị kết luận vừa ghi trên thẻ candidate case. Model có thể mở ứng viên khác ngay. Lượt chốt không có lựa chọn ở lại candidate case và không cần thêm `return_to_candidates`.
- Model quyết định đọc đến đâu trước khi chốt. Khi candidate case còn pending, giữ đường đọc tiếp hoặc rời tạm về danh sách. Đầu ra lỗi giữ nguyên candidate case pending và ngữ cảnh cần phục hồi. Kết luận đã ghi khóa theo `(search_query_id, B)`. Nếu cùng candidate case xuất hiện trong một lượt tìm khác, model vẫn có thể xét candidate case cho nguồn của lượt đó.
- Kiểm cả `select`, `not_select` trực tiếp và `not_select` qua kiểm định danh. Sau mỗi kết luận hợp lệ, payload kế tiếp phải đúng trang, đúng trạng thái thẻ, và mở được candidate case khác ngay. Kiểm riêng rời tạm khi pending, lỗi lượt chốt và resume. So với pilot trên cùng lượng ứng viên đã chốt, báo số lượt điều hướng, token và thời gian thực tế.

## 9. Đo thời gian từng phần của pipeline

Kế hoạch đo toàn bộ lượt chạy từ khởi tạo đến khi ghi kết quả. Bên trong `compile_context`, chia nhỏ phép đo để tìm nguyên nhân của các lượt dựng payload mất khoảng 98–105 giây ở T181–T182 và T214–T215. [Trace pilot](../../../cache/cm4-map-loop-fix-ag-20261122-203215184/trace.jsonl) hiện chỉ cho biết tổng thời gian của bước này.

| Phần | Các mốc cần đo |
| --- | --- |
| Khởi tạo | Mở kho nguyên văn và index, khởi tạo tokenizer, kiểm binding. |
| Dựng context ở host | Chờ khóa SQLite nếu có, đọc và dựng trạng thái từ ledger, lấy và xác minh nguyên văn, dựng map và phần còn việc, dựng catalog và schema, compact payload và đổi ref, serialize, tokenizer, các lần thử lại để payload vừa context, ghi admission. Ghi số lần và tổng thời gian đếm token mỗi lượt. |
| Gọi controller | Thời gian client gửi và chờ receipt, thời gian xử lý do provider báo, số poll và các mốc chờ worker hoặc cold start nếu có bằng chứng. |
| Thực thi action | Xác minh reply và refs, ghi quyết định ở query case hoặc candidate case, tra citation cục bộ nếu có, embedding, truy vấn từng kênh retrieval, hợp nhất/xếp hạng kết quả, reranker và ghi diagnostics. Với dịch vụ remote, đo riêng thời gian client chờ và thời gian xử lý do dịch vụ báo. |
| Hoàn tất | Ghi ledger và kết quả cuối, thời gian giữa các chặng, thời gian toàn run. Ghi riêng các lượt lỗi, thử lại, STOP, resume và request đã gửi nhưng chưa có receipt. |

- Dùng đồng hồ đơn điệu cho thời lượng và ghép mốc theo request, action hoặc call ID. Báo thời gian tổng và thời gian riêng của từng bước, số lần gọi, trung vị, p95 và các lượt chậm nhất. Khi cộng các bước, tránh tính hai lần thời gian của phép đo lồng nhau như tokenizer trong `compile_context`. Phần remote chưa đủ mốc để tách thời gian xếp hàng thì giữ là chưa phân rã.
- Đối chiếu lượt chậm với lượt bình thường cùng chế độ đọc query case, duyệt candidate case hoặc chốt. So trước/sau theo cùng phạm vi byte query case đã xét hoặc cùng số candidate case đã chốt, kèm số lượt, token và thời gian cả run. Đo chi phí bật phép đo bằng một replay cùng đầu vào. Sau khi thấy khâu nào tốn thời gian, tối ưu khâu đó và chạy lại phép đo.
