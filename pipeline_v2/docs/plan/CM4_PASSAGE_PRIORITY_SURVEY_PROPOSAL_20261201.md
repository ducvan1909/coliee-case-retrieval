# Đề xuất ưu tiên passage và giảm token khảo sát bản án

Ngày: 01/12/2026.

Trạng thái: **đã triển khai local các phần được duyệt: nền cơ học, BM25 cục bộ, multi-span và sửa ranh giới/đọc nối tiếp câu quá dài**. Xem [báo cáo triển khai và kiểm tra](../../reviews/cm4_survey_priority_20261201/REPORT.md). Chưa deploy hoặc chạy model; chưa kết luận tiết kiệm token/chất lượng ngữ nghĩa. Tài liệu do Codex tổng hợp theo yêu cầu người dùng từ việc đọc code, artifact và nghiên cứu.

## 0. Phạm vi đã chốt trong cuộc trao đổi

Phần nền đã được người dùng đồng ý bổ sung vào kế hoạch chi tiết gồm:

1. **Chấm điểm cơ học trước khi đọc:** quét heading, citation, quotation, danh sách điều kiện để tạo điểm ưu tiên; các dấu hiệu hình thức không phải kết luận pháp lý.
2. **Chọn vùng đọc bằng hàng đợi ưu tiên:** thay lựa chọn tự động vùng pending đầu tiên bằng lựa chọn theo điểm, giữ refs, offsets và trạng thái nguồn.

Sau đó, người dùng đồng ý thêm **phần mở rộng BM25 theo nhu cầu nguồn đã biết, chỉ đổi thứ tự trong nhóm nhỏ cùng điểm cơ học**, theo đề xuất hạn chế thiên lệch về issue đã biết. Thực hiện theo hai chế độ riêng: chỉ ghi nhận trước, rồi mới thử cho tác động hàng đợi. Bản cơ học nền được giữ làm đối chứng.

Phần chi tiết để thực hiện nằm ở **mục 5**, tiêu chí kiểm tra nằm ở **mục 9**. Quy tắc, trọng số và kích thước nhóm khởi tạo là thiết kế thử có version, chưa có kết quả tối ưu hóa.

Người dùng tiếp tục yêu cầu ghi chi tiết **gộp đọc/đánh giá vào ít lượt hơn**: bổ sung bộ đóng gói nhiều span ở mục 5.14–5.22. Tách lựa chọn thứ tự khỏi cách đóng gói; giai đoạn đầu giữ tối đa ba assessment hiện có và context/output caps, sau đó mới xem xét giới hạn lớn hơn nếu có bằng chứng phù hợp. Không mặc định cứ ba paragraph là đủ ba decisions.

Tiếp theo, người dùng yêu cầu giữ nguyên câu/citation ở luồng bình thường; ngoại lệ một câu vượt input budget phải đọc nối tiếp bằng ngữ cảnh giới hạn và không dừng cả run. **Mục 5.23–5.30** thay quy tắc cắt byte của thiết kế trước: 1.024 byte là mục tiêu mềm, token/context cap là giới hạn cứng. Phần này cho phép trạng thái làm việc ngắn riêng cho chuỗi đọc nối tiếp và hoãn cục bộ có provenance, không mở thành summary toàn án.

**Không thuộc phạm vi đã chấp thuận:** lấy mẫu vùng còn lại, phân loại vai trò bằng model, phát hiện/phân nhóm legal issues bằng model, embedding/reranker để xếp hạng đoạn query case, xếp lại toàn án bằng độ liên quan với issue, gom needs theo suy đoán ngữ nghĩa của host, summary/bộ nhớ pháp lý toàn án hoặc thay policy dừng toàn run. Trạng thái làm việc giới hạn/hoãn cục bộ của câu dài là ngoại lệ được đặc tả riêng ở mục 5.26–5.28; không tự đổi coverage hoặc báo semantic complete. Tăng số assessment vượt ba hoặc tăng context/output cap chưa được chốt; chỉ kế hoạch đo và đánh giá khả năng ở mục 5.20. Nhóm BM25 là nhóm lập lịch, không phải nhóm legal issues hoặc batch request.

Sau khi duyệt kế hoạch, người dùng đã yêu cầu thực hiện riêng các phần được duyệt. Các cơ chế đọc, fit token, đánh giá ngữ nghĩa, skip/complete/resume và bookkeeping hiện có được tái dùng. Inference/deploy vẫn do người dùng hoặc AG thực hiện theo phân công hiện hành.

## 1. Mục tiêu và nhận định chính

Hai mục tiêu:

1. Agent hiểu vai trò và ưu tiên các đoạn quan trọng hơn đối với việc tìm án nguồn.
2. Model chính dùng ít token và ít lượt hơn để khảo sát bản án.

Trong phạm vi đã chốt, host dùng dấu hiệu cấu trúc để thay đổi thứ tự tự đọc. Phần mở rộng có thể dùng BM25 theo approved source needs để đổi thứ tự cục bộ trong nhóm cùng điểm; không bỏ vùng hoặc thay điểm cơ học. Model chính tiếp tục đánh giá nguyên văn bằng luồng hiện có. Các phương án thêm nhãn ngữ nghĩa hoặc chính sách chọn/bỏ vùng mới chưa được chấp thuận.

**Đổi thứ tự đọc chưa tự giảm token.** Muốn giảm lượng khảo sát, một phần văn bản phải chưa được gửi cho model chính khi nó kết thúc survey. Cần giữ rõ coverage thiếu, cơ chế mở lại và phép đo bỏ sót.

**Muốn biết đúng vai trò và độ quan trọng pháp lý trước khi model chính đọc thì cần một thành phần xử lý ngữ nghĩa.** Heading, vị trí, citation marker chỉ là tín hiệu dự đoán. Đưa toàn án cho model khác để phân loại hoặc tóm tắt vẫn là xử lý toàn án, có chi phí và lỗi riêng.

## 2. Giả định cần điều chỉnh

Không gán một mức quan trọng cố định cho mọi đoạn cùng loại. Độ ưu tiên phụ thuộc vai trò pháp lý, vấn đề đang xét và thông tin mới mà đoạn cung cấp.

| Loại nội dung | Cách hiểu độ ưu tiên |
| --- | --- |
| Legal issues, nguyên tắc, legal test | Thường hữu ích sớm để xác định nhu cầu tìm án nguồn. |
| Legal analysis/application | Cần phân biệt lời đương sự, nguồn được trích, quy tắc được tòa chấp nhận, bác bỏ hoặc phân biệt. Một nhãn “analysis/high” chưa đủ. |
| Material facts | Cao khi quyết định điều kiện áp dụng hoặc phân biệt án; thấp hơn nếu chỉ là diễn biến nền. |
| Procedural history | Có thể là trọng tâm khi tranh chấp về tố tụng, chứng cứ, thẩm quyền hoặc standard of review. |
| Disposition | Cho biết kết quả nhưng thường chưa đủ để xác định nguyên tắc dẫn tới kết quả. |
| Case identification | Ít giá trị hơn khi khám phá vấn đề trong query case; có thể rất quan trọng khi xác minh candidate case đúng là query case viện dẫn. |

Mục tiêu của pipeline là tìm quan hệ nguồn/án noticed, không chỉ tìm các bản án cùng chủ đề. Điểm ưu tiên hoặc nhãn vai trò không thay thế quyết định query case thực sự viện dẫn candidate case.

## 3. Hiện tại đã có gì?

Các nhận định dưới đây dựa trên working tree được kiểm tra trong cuộc trao đổi ngày 01/12/2026, không phải một baseline đã freeze cho thí nghiệm.

| Thành phần hiện tại | Evidence trong code | Ý nghĩa và giới hạn |
| --- | --- | --- |
| Điều hướng cấu trúc | [`QueryTree`](../../query_navigation.py), `region`, `describe`, `page` | Có intervals, paragraph/heading và snippets nguyên văn. Đây là bản đồ cấu trúc, không phải bản đồ vai trò pháp lý. |
| Tự đọc vùng query case tiếp theo | [`Engine._next_model_survey_read`](../../experiments/context_manager_v2/engine.py) | Lấy `pending[0]`; lần đề xuất đầu nằm trong paragraph và tối đa 1.024 byte rồi qua token fitting. Chưa thấy bộ ưu tiên ngữ nghĩa ở bước chọn này. |
| Đánh giá nguồn sau khi đọc | [`source_gate.assessment_properties`](../../experiments/context_manager_v2/source_gate.py) | Model trả decision, attribution, reason code và thông tin thiếu context. Không phải nhãn được tiền tính cho phần toàn án chưa đọc. |
| Survey có thể kết thúc partial | [`survey_policy.close`, `coverage`](../../experiments/context_manager_v2/survey_policy.py) | Có complete/skip/resume và lưu phần chưa assessed; không cần xây lại khả năng này từ đầu. |
| Giữ và ghép evidence | [`evidence_packet.assemble`](../../experiments/context_manager_v2/evidence_packet.py), [`passage_review._review_role_refs`](../../experiments/context_manager_v2/passage_review.py) | Giữ refs theo role và hợp các khoảng nguồn được chọn. Host không tự chứng nhận các đoạn đã đủ một legal test hoặc attribution đúng. |
| Batch và giới hạn context | [`source_gate.evaluate_batch`](../../experiments/context_manager_v2/source_gate.py), [`survey_budget`](../../experiments/context_manager_v2/survey_budget.py) | Đã có batch assessment và cơ chế fit. Cần kiểm tra giới hạn thật khi đề xuất gộp thêm, không coi batching là khả năng hoàn toàn mới. |

Các kết luận về vai trò vẫn cần model đánh giá. Không đồng nhất refs hợp lệ, offsets đúng hoặc interval đã được gửi với evidence đủ nghĩa.

## 4. Bảng phương án: so với hiện tại, yêu cầu ngữ nghĩa và phần cần làm thêm

Bảng này lưu các phương án từng được nghiên cứu. Dòng 1 được chọn làm nền; dòng 4 được chọn trong biến thể BM25 cục bộ tại mục 5.7–5.13; dòng 6 được chi tiết hóa tại mục 5.14–5.22. Các hướng khác không phải backlog đã được phê duyệt.

| Phương án | Hiện tại | Có cần xử lý ngữ nghĩa trước không? | Cần làm thêm | Lợi ích và giới hạn |
| --- | --- | --- | --- | --- |
| **1. Ưu tiên bằng dấu hiệu cấu trúc**: heading, citation, quotation, danh sách | Đã có cây điều hướng, số đoạn, heading và snippets. Luồng tự đọc lấy vùng pending đầu tiên. | **Không cần model xử lý ngữ nghĩa trước.** Các dấu hiệu chỉ dự đoán nơi đáng đọc. | **Được chọn để lập kế hoạch:** bộ chấm điểm cơ học và hàng đợi đọc ưu tiên; chi tiết ở mục 5. Không thêm lấy mẫu. | Đổi thứ tự đọc; vùng điểm thấp vẫn ở hàng đợi. Không đủ để khẳng định quan trọng pháp lý; chưa giảm token nếu cuối cùng đọc hết. |
| **2. Phân loại vai trò trước**: facts, issue, argument, legal rule, application | Model chính đánh giá attribution/reason sau khi nhận văn bản. Chưa thấy bộ phân loại toàn án chạy trước trong survey đang xét. | **Có.** Mô hình phân loại hoặc LLM phải xử lý nội dung; nhiều câu cần ngữ cảnh lân cận. | Chọn bộ nhãn; thử mô hình có sẵn trên án Canada; tạo tập đánh giá có người kiểm; điều chỉnh/huấn luyện nếu cần; lưu nhãn dự đoán, độ chắc chắn, source binding và cache. | Cho biết vai trò dự kiến trước khi model chính đọc. Bộ phân loại vẫn xử lý toàn án, có chi phí; nhãn sai có thể dẫn tới bỏ đoạn quan trọng. |
| **3. Chọn đoạn bao phủ nhiều vấn đề pháp lý** | Đọc tuần tự tạo cơ hội gặp các vấn đề khi đi qua văn bản; chưa có bộ chọn lượt đầu theo độ bao phủ issues. | **Có nếu muốn biết đúng các legal issues khác nhau.** Chia theo vị trí là cơ học; embedding phân nhóm đã xử lý ngữ nghĩa nhưng chưa chắc phân nhóm đúng legal issue. | Phát hiện issues hoặc phân nhóm chủ đề; chọn đại diện; giữ một phần vùng chưa rõ; kiểm tra vấn đề phụ bị bỏ sót. | Tránh lấy nhiều đoạn cùng một vấn đề. Không biết chắc đã bao phủ mọi issue chỉ từ một tập đoạn chọn trước. |
| **4. Xếp hạng đoạn theo nhu cầu nguồn đã biết** | Có retrieval/reranking tìm candidate case từ nhu cầu query case; chưa phải xếp hạng đoạn query case để chọn survey. | **Biến thể đã chọn không có model tiền xử lý mới:** lấy approved source needs đã có, so khớp bằng BM25 local. Nhu cầu do model chấp nhận chưa phải gold legal issue. | Thêm index BM25 query case, adapter query/revision, nhóm cố định cùng điểm và tiêu chí phụ có giới hạn; chỉ ghi nhận trước rồi mới thử tác động queue. Chi tiết mục 5.7–5.13. | Giữ điểm cơ học làm ưu tiên chính; chỉ đổi thứ tự trong nhóm nhỏ. Không tự phát hiện issue mới, không lọc vùng ít liên quan hoặc bảo đảm đủ issues. |
| **5. Gom cụm đủ nghĩa**: câu dẫn → legal test → ngoại lệ → attribution | Có giữ evidence theo role và hợp các khoảng đã chọn; không tự xác nhận quan hệ ngữ nghĩa. | **Có nếu muốn bảo đảm đủ nghĩa.** Host lấy nguyên paragraph/đoạn lân cận bằng quy tắc thì chỉ tạo cửa sổ ứng viên. | Host đề xuất cửa sổ; model xác nhận điều kiện/ngoại lệ/attribution đã đủ chưa và yêu cầu mở rộng. Muốn gom đúng trước lượt đọc cần bộ phân tích ngữ nghĩa riêng. | Hạn chế cắt test hoặc mất câu dẫn. Mỗi cụm có thể dài hơn; lợi ích có thể đến từ ít lượt bổ sung, không phải ít token mỗi lượt. |
| **6. Gộp đọc/đánh giá vào ít lượt hơn** | Có batch một đến ba assessment, input fitting và length recovery; automatic payload hiện đi qua một source window. | **Không cần tiền xử lý ngữ nghĩa** để đóng gói. Model vẫn đánh giá từng span. | **Đã bổ sung kế hoạch:** pack nhiều span theo đúng selector, exact count toàn request, manifest/coverage riêng, atomic validation và fallback nhỏ hơn. Giai đoạn đầu giữ ba decisions tối đa; mục 5.14–5.22. | Có thể giảm requests và metadata lặp; cần đo cả output length/retry. Không tự nhận biết đoạn quan trọng, không nhất thiết giảm nguyên văn duy nhất phải đọc. |
| **7. Dừng sớm và đọc bổ sung có mục đích** | Đã có complete/skip/resume và phần chưa assessed. | Ghi coverage không cần ngữ nghĩa. **Nói đủ evidence cho một issue cần đánh giá ngữ nghĩa**, nhưng không nhất thiết có model tiền xử lý riêng. | Tận dụng công cụ hiện có; thêm thông tin issues đã xử lý, thiếu evidence gì, vùng nên mở tiếp; đánh giá các quyết định dừng. | Biến ưu tiên thành giảm lượng đọc. Không chứng minh đã phát hiện mọi issue khi còn văn bản chưa đọc. |
| **8. Tóm tắt/bộ nhớ ngắn** | Có trạng thái source needs và refs; chưa tương đương bản tóm tắt pháp lý toàn án. | Tóm tắt toàn án trước: **có**, bộ tóm tắt đọc toàn án. Bộ nhớ từ phần đã đọc không cần đọc trước phần còn lại, nhưng vẫn xử lý ngữ nghĩa. | Tách hai cách; gắn nhận định với refs; giữ điều kiện/ngoại lệ/uncertainty; tính token tạo và cập nhật summary. | Giảm nội dung gửi lại. Dùng cùng model lớn tóm tắt toàn án có thể chỉ chuyển chi phí sang bước khác. |

### Các phân biệt bắt buộc

- “Có citation marker” không chứng minh đoạn chứa nguyên tắc quyết định hoặc cùng một authority với đoạn lân cận.
- “Cùng chủ đề” không đồng nghĩa cùng legal issue; “cùng legal issue” không đồng nghĩa cùng nguồn viện dẫn.
- “Cửa sổ theo paragraph” không đồng nghĩa legal test/quotation đã đầy đủ.
- “Đủ evidence cho issue đã biết” không đồng nghĩa đã khám phá mọi issue trong toàn án.
- Một khoảng chưa đọc vẫn chưa assessed dù bộ phân loại dự đoán nó ít quan trọng.
- Loại bản sao cùng ref/interval có thể làm cơ học. Không tự gộp hai đoạn khác nguồn/offset vì giống chữ hoặc gần nghĩa; attribution và provenance có thể khác nhau.

## 5. Kế hoạch chi tiết: thứ tự đọc và gộp nhiều span

Mục 5.1–5.6 đặc tả nền `mechanical_priority_v1` khi đọc một window. Mục 5.7–5.13 thêm BM25 cục bộ; mục 5.14–5.22 thêm đóng gói nhiều span qua config riêng. **Mục 5.23–5.30 cập nhật boundary/fitting cho mọi mode mới**: giữ nguyên câu khi fit; chỉ dùng continuation fragment khi một câu nguyên vẹn không fit. Giữ single-window/legacy làm đối chứng và không sửa comparator nền.

### 5.1. So sánh hành vi và ranh giới thay đổi

| Thành phần | Hiện tại | Hành vi dự kiến sau triển khai |
| --- | --- | --- |
| Điểm vùng query case trước khi đọc | Chưa có điểm cơ học phục vụ lựa chọn tự đọc. | Tính điểm từ bốn nhóm dấu hiệu literal, có version và lý do truy được về span nguồn. |
| Lựa chọn tự động | `_next_model_survey_read` chọn `pending[0]`. | Lấy vùng hợp lệ có điểm cao nhất; bằng điểm thì theo thứ tự nguồn. |
| Vùng điểm thấp/0 | Được gặp khi đi tuần tự tới đó. | Vẫn nằm trong hàng đợi, đến lượt sau vùng điểm cao; không loại hoặc tự skip. |
| Đọc cụ thể do model yêu cầu | Có explicit read, continuation và context request. | Giữ ưu tiên và hành vi hiện có; hàng đợi chỉ chọn khi tới nhánh tự đọc. |
| Quyết định và trạng thái nguồn | Model assess; host kiểm refs/offsets và receipt. | Giữ nguyên. Điểm không tạo decision, không làm một byte thành received/assessed. |
| Fit và kích thước lượt đọc | Giới hạn paragraph/1.024 byte ban đầu rồi fit. | Thiết kế cập nhật giữ 1.024 byte làm mục tiêu mềm, ưu tiên nguyên câu theo mục 5.23–5.30. Multi-span mở rộng danh sách windows sau boundary fitting; không đổi context/output caps. Legacy cũ chỉ giữ làm đối chứng. |

### 5.2. Phần 1 — Bộ chấm điểm cơ học

**Đầu vào:** nguyên văn UTF-8 của query case đã kiểm hash; canonical paragraph spans/handles và headings quan sát được. Quét local toàn văn bằng quy tắc, không gọi model/embedding/reranker. Không lấy gold, output model của án khác hoặc dữ liệu ngoài corpus làm đặc trưng.

**Đơn vị chấm điểm:** paragraph theo handle và khoảng nguồn canonical, không dùng số `[n]` in trong án làm ID vì số đó có thể lặp trong quotation. Mỗi đơn vị có điểm cố định trong một phiên bản cấu hình; phần pending còn lại trong cùng đơn vị kế thừa điểm đó.

Đặc tả khởi tạo `mechanical_priority_v1`:

| Feature | Điều kiện cơ học | Điểm khởi tạo | Ràng buộc |
| --- | --- | --- | --- |
| `heading_hint` | Heading literal khớp allowlist về issue/reasons/analysis/law. | 2 | Chỉ gán cho đơn vị chứa heading hoặc paragraph đầu liền sau; không tự suy phạm vi cả section. Allowlist và phép chuẩn hóa được version. |
| `citation_hint` | Có reporter/neutral citation nhận diện được hoặc marker nguồn bị che trong body. | 2 | Tái dùng detector literal hiện có khi tương thích; marker không xác nhận đúng danh tính án hoặc quan hệ viện dẫn. |
| `quotation_hint` | Có dấu quotation/câu dẫn thuộc danh sách literal hoặc định dạng block quote nhận diện được. | 1 | Chỉ nhận diện hình thức; không suy tòa đồng ý với lời trích hoặc quotation đã đủ. |
| `enumeration_hint` | Có cấu trúc liệt kê như `(a)/(b)`, `(i)/(ii)` theo mẫu định dạng đã chốt. | 1 | Không tính marker paragraph `[n]` hoặc số điều luật là danh sách; không gọi danh sách đó là legal test đã xác minh. |

`score = 2*heading_hint + 2*citation_hint + quotation_hint + enumeration_hint`, mỗi feature chỉ nhận 0/1. Nhiều citation hoặc nhiều dấu quote trong một paragraph không cộng vô hạn; không ưu tiên paragraph dài chỉ vì chứa nhiều lần cùng dấu hiệu.

Các điểm trên là cấu hình v1 để có hành vi tái hiện được, chưa là trọng số tối ưu và chưa có claim chất lượng. Mọi thay đổi allowlist, regex, trọng số hoặc cách gán heading phải đổi binding/version; không học hoặc điều chỉnh theo gold của án đang chạy.

**Đầu ra host:** `source_hash`, `unit_handle`, `span_bytes`, `features`, `score`, `matched_spans` và `rules_fingerprint`. Các matched spans trỏ đúng nguyên văn; không tạo nhãn `facts`, `issue`, `court_rule` hoặc confidence ngữ nghĩa.

Tính bảng điểm một lần cho source/config hợp lệ, tái dùng trong memory của run. Không quét/đọc lại toàn file ở mọi `prepare`. Nếu cần cache bền vững sau này, cache phải kiểm hash/version; v1 không bắt buộc thêm kho cache riêng. Bảng điểm được kiểm binding khi load/restore, không được thay source bytes hoặc offsets.

### 5.3. Phần 2 — Hàng đợi chọn vùng tự đọc

Hàng đợi là view dẫn xuất từ **pending intervals hiện hành** và bảng điểm. Không xây một state machine thứ hai để tự quản lý assessed/skipped/received.

Thứ tự xử lý:

1. Giữ nguyên các điều kiện bảo vệ hiện có: phase/stage, repair, length recovery, draft và phần context đang chờ quyết định.
2. Giữ nguyên đường explicit read, continuation và context request hiện có; không để điểm cao ở nơi khác chen vào cắt phần nguồn model vừa yêu cầu đọc tiếp.
3. Khi đến nhánh tự chọn vùng mới, lấy pending hợp lệ từ `survey_policy.pending_intervals`.
4. Giao pending với các đơn vị chấm điểm, giữ mọi khoảng còn lại. Trường hợp không có metadata/feature phù hợp thì điểm 0, không làm mất interval.
5. Với chế độ nền `mechanical_priority_v1`, sắp theo `(-score, start_byte, end_byte, unit_handle)`; không random, lấy mẫu, aging hoặc thêm quota theo vị trí. Chế độ mở rộng có comparator cục bộ riêng tại mục 5.9; không sửa ngầm comparator nền.
6. Lấy phần pending sớm nhất của đơn vị thắng; chọn boundary nguyên câu với mục tiêu mềm 1.024 byte và fitter chính xác theo mục 5.23–5.30. Không thay selector chỉ để tìm đoạn dễ fit. Đường legacy giữ giới hạn cũ làm đối chứng.
7. Khi có assessment/skip/reopen/revision được chấp nhận, derive lại eligibility từ trạng thái canonical. Không đánh dấu hoàn tất khi chỉ preview, admission hoặc request chưa có receipt.

Trong khi đang xử lý một paragraph, giữ đường continuation và chặn đổi vùng hiện có; không nhảy qua lại giữa các đoạn chỉ vì vừa fit được một prefix. Một phần đã received nhưng chưa assessed vẫn tuân theo nghĩa vụ xử lý hiện tại, không bị xóa khỏi pending bằng cờ riêng của queue.

**Bảo toàn tập công việc:** hợp các intervals ở hàng đợi phải bằng tập pending đầu vào; không mất byte, không thêm byte ngoài domain, không tạo hai nghĩa vụ đọc cho cùng byte do trùng metadata. Vùng 0 điểm vẫn được chọn sau các vùng điểm cao nếu survey tiếp tục. Explicit skip có hiệu lực như policy hiện tại; queue không tự tạo skip.

**Không fit:** dùng đường lỗi/fallback đã có và ghi rõ nguyên nhân; không âm thầm bỏ ứng viên điểm cao để làm queue trông đã xử lý hết. Không thay context cap để che lỗi.

### 5.4. Config, trace và resume

- Dự kiến có lựa chọn `survey_read_order` gồm `source_order`, `mechanical_priority_v1`, `mechanical_need_observe_v1`, `mechanical_need_local_v1`. Mặc định `source_order` giữ baseline/legacy; mode observe chọn đúng như nền cơ học và chỉ thêm diagnostic; mode local mới áp dụng mục 5.9. Chỉ bật mode mới trong cấu hình run mới được chuẩn bị cho thay đổi này.
- Config/rules và source module mới phải nằm trong fingerprint/code pins thật của run. Source/config khác không được tái dùng bảng điểm hoặc queue cũ; không rebind snapshot sealed vào code mới.
- Queue có thể derive lại sau restore từ nguồn đã pin và canonical pending; không cần persist một heap có cờ trạng thái riêng. Cùng source/config/state phải chọn đúng cùng vùng trước và sau restart.
- `prepare`/preview là read-only. Khi admission đóng băng view được chọn, các lần preview/restore không tự chọn lại vùng khác cho request đã admitted. Request unknown giữ nguyên cách xử lý hiện hành, không resend vì queue đã đổi.
- Ghi diagnostic **host-side**: mode, rules fingerprint, pending count, vùng được chọn, score/features và matched spans; có thể giới hạn top vài ứng viên để tránh log toàn hàng đợi mỗi lượt.
- Nền và BM25 không thêm điểm, bảng xếp hạng hoặc nhãn ngữ nghĩa mới vào prompt/response schema. Mode multi-span cần projection/metadata và ref choices cho nhiều windows như mục 5.17; vẫn không đưa điểm ưu tiên vào prompt hoặc đổi nhãn quyết định ngữ nghĩa.

### 5.5. File dự kiến và các bước thực hiện khi được giao code

| Bước | Scope dự kiến | Đầu ra/tiêu chí |
| --- | --- | --- |
| 1. Freeze baseline và xác nhận detector | Đọc `engine.py`, `survey_policy.py`, `query_navigation.py`, các detector nguồn hiện có; không sửa artifacts lịch sử. | Chỉ rõ detector tái dùng, quy tắc mới và baseline source-order; đủ bindings để kiểm parity. |
| 2. Viết scorer/selector thuần | Module mới dự kiến `context_manager_v2/survey_priority.py`. | Feature/score có provenance, chọn vùng deterministic, bảo toàn pending, không provider hoặc mutation. |
| 3. Tích hợp đúng nhánh tự đọc | `context_manager_v2/engine.py`; chỉ thêm config plumbing tối thiểu tại `live.py`/runner/worker thực sự tạo Engine nếu cần. | Đổi lựa chọn vùng ở nhánh automatic; explicit/continuation/context request/fit/semantic decision giữ hành vi. Không sửa deployment/model/index. |
| 4. Binding và diagnostic | Nơi định nghĩa config/fingerprint/source pins và trace của đường chạy được chọn. | Bảng điểm không stale; selected view bền qua admission/restore; không thêm lượt model hoặc prompt metadata. |
| 5. Kiểm thử độc lập | Tests mới dự kiến `tests/test_survey_priority.py` và integration liên quan survey. | Đạt checklist mục 9, có lệnh tái hiện và report local. |

Tên file/config là thiết kế dự kiến, cần khớp construction path thật lúc triển khai. Không mở rộng sang worker/deployment khác chỉ để đồng bộ hình thức.

Khi có yêu cầu triển khai đáng kể, Main giao implementer ownership production files và tester hoặc tester_advanced ownership kiểm tra độc lập theo AGENTS.md. Các agent chỉ được mở khi bắt đầu công việc code, không coi kế hoạch này là đã giao code hoặc đã chạy kiểm thử.

### 5.6. Kết quả mong đợi và giới hạn

Kết quả trực tiếp có thể nghiệm thu: cùng tập pending, host chọn thứ tự dựa trên các dấu hiệu được khai báo, giữ nguyên nguồn và trạng thái. Vùng không có tín hiệu vẫn còn trong queue.

Chưa cam kết giảm token: nếu model vẫn khảo sát hết, lượng nguyên văn duy nhất không giảm. Nếu policy dừng hiện có khiến model dừng sớm ở thứ tự mới, cần đo tác động chất lượng trong một thử nghiệm riêng được giao; không tự thêm sampling hoặc stop rule để đạt con số tiết kiệm.

### 5.7. Mở rộng — mục tiêu và ranh giới với nền cơ học

Phần mở rộng dùng tín hiệu liên quan với nhu cầu nguồn đã biết để sắp thứ tự **cục bộ**, sau ưu tiên cơ học. Không xếp lại toàn bộ query case theo issue, không thêm bước để model hiểu toàn án trước.

| Thành phần | Nền đã duyệt | Phần mở rộng được bổ sung vào kế hoạch |
| --- | --- | --- |
| Điểm cơ học | Bốn nhóm feature và trọng số v1. | Giữ nguyên; BM25 không cộng vào hoặc sửa điểm này. |
| Thứ tự cùng điểm | Theo offsets nguồn. | Chỉ mode local mới được đổi thứ tự trong nhóm cố định nhỏ; giữa các nhóm vẫn theo nguồn. |
| Tín hiệu từ model | Quyết định/source needs từ quá trình đọc hiện có. | Tái dùng approved needs có source binding/revision; không thêm lượt sinh query hay schema issue mới. |
| Bộ so khớp | Chưa cần. | BM25 local trên query case, không embedding/reranker. |
| Tập pending | Giữ mọi vùng hợp lệ. | Giữ nguyên, kể cả vùng không khớp query. |
| Fit và nghĩa vụ đang đọc | Như mục 5.3. | Giữ nguyên; BM25 không chen ngang explicit/continuation/context requests. |

`approved source need` là nhu cầu model đã chấp nhận, không phải legal issue có gold hoặc nhãn được xác minh độc lập. Diagnostic và tên field phải giữ phân biệt này.

<a id="58-query-và-chỉ-mục-bm25-của-a"></a>

### 5.8. Query và chỉ mục BM25 của query case

**Query:** adapter lấy các source-gate rows đang có hiệu lực và `status=approved` của chính query case. Dùng `source_gate.query_text` hoặc projection tương đương đã kiểm parity: proposition nguyên văn và supports thuộc scope hiện có. Mỗi query gắn source hash, need ref, decision revision và fingerprint text/supports.

Không lấy `unresolved`, `no_search_needed`, `grouped` child hoặc `superseded` làm query độc lập. Root approved đã gom có thể chứa group supports theo contract hiện hành. Không suy một need thành issue mới, không tự paraphrase, mở rộng từ khóa bằng LLM hoặc lấy gold. Nhu cầu sai vẫn có thể được approved; đó là hạn chế của tín hiệu, không được coi approved là semantic PASS.

Nếu tập needs được revise/group/defer theo trạng thái hiện hành, adapter phải cập nhật đúng eligibility và fingerprint; không giữ query đã mất hiệu lực. Quy tắc active/deferred phải khớp contract lúc triển khai, không tự tạo vòng đời need thứ hai. Không có query hợp lệ hoặc query rỗng sau analyzer thì dùng thứ tự cơ học.

**Index:** xây local một lần trên các canonical paragraphs thuộc domain query case; lưu handle/source hash/spans và mapping về nguyên văn. Analyzer chuẩn hóa bản sao phục vụ tính điểm, không thay raw source. Các paragraph đã đọc vẫn giữ trong index để thống kê BM25 cố định; chỉ pending quyết định vùng nào được chọn.

Tái dùng implementation BM25 local hiện có nếu độc lập và tương thích. Phải pin analyzer, variant IDF, tham số và version trong cấu hình mở rộng; không sửa BM25/corpus index dùng để tìm candidate case. Chỉ mục query case là tài nguyên local của selector, không tạo collection Qdrant mới.

**Kết hợp nhiều needs:** với mỗi query q, lấy `positive(q,p)=max(0, BM25(q,p))`; chuẩn hóa bằng điểm positive lớn nhất của q trên **toàn index query case cố định**. Nếu max bằng 0 thì query đóng góp 0. Điểm liên quan của p là giá trị chuẩn hóa lớn nhất giữa các queries, không phải tổng. Như vậy số lượng needs gần giống nhau không tự cộng dồn ưu thế.

Đây là phép so khớp từ vựng, không phải xác suất liên quan hoặc confidence ngữ nghĩa. BM25 âm/0 không được dùng làm hình phạt hoặc lý do bỏ vùng. Nếu mọi ứng viên trong nhóm có điểm 0 thì chọn theo offsets nguồn. Chỉ recompute điểm liên quan khi query binding thay đổi; không rebuild toàn index mỗi lượt `prepare`.

### 5.9. Nhóm cố định và comparator chỉ áp dụng cục bộ

Kích thước khởi tạo `group_size=3`, là cấu hình thử được version, chưa có evidence tối ưu. Cách lập nhóm:

1. Dùng toàn bộ canonical units trong query case và bảng điểm cơ học cố định.
2. Trong từng mức điểm, sắp units theo `(start_byte, end_byte, unit_handle)`.
3. Chia liên tiếp thành nhóm 3; nhóm cuối có thể ít hơn. Gắn `group_id` từ source/config/score và ordinal nhóm.
4. Giữ nhóm cố định suốt run. Không chia lại từ danh sách pending sau mỗi lượt hoặc khi query đổi. Phần pending của một paragraph luôn thuộc nhóm của paragraph đó.
5. Với đơn vị fallback thiếu metadata, phải gán identity/group ổn định lúc xây bảng nguồn; không tạo nhóm khác mỗi lần interval bị cắt.

Sau các guards và nghĩa vụ đọc hiện có, mode local chọn mức điểm cơ học cao nhất còn pending, sau đó nhóm có ordinal nhỏ nhất còn pending ở mức điểm đó. **Chỉ trong nhóm ấy** mới chọn paragraph có điểm liên quan cao hơn; bằng điểm liên quan thì theo offsets/handle. Phần pending sớm nhất của paragraph thắng đi vào fitter cũ.

Comparator khái niệm: `(-mechanical_score, group_ordinal, -need_relevance, start_byte, end_byte, unit_handle)`. `group_ordinal` được xét sau score; không so ordinal giữa các mức điểm để vượt ưu tiên cơ học.

Trong khi paragraph đang được xử lý, continuation và nghĩa vụ chưa settle giữ ưu tiên; không dùng query mới để cắt ngang. Group/query binding của view được chọn phải đóng băng theo admission; preview sau đó không thay view của request đã admitted.

Ví dụ **chỉ minh họa thứ tự**, không phải passage pháp lý tự tạo:

| Nhóm | Thứ tự nền, tất cả cùng điểm | Tín hiệu liên quan | Thứ tự local có thể chọn |
| --- | --- | --- | --- |
| 1 | P1, P2, P3 | P3 cao nhất; P1/P2 đồng điểm. | P3 → P1 → P2. |
| 2 | P4, P5, P6 | P6 cao nhất. | Chỉ tới sau nhóm 1: P6 → P4 → P5 nếu điểm còn lại bằng nhau. |

P6 không được vượt P1/P2. Một paragraph trong nhóm 3 có thể bị tối đa hai peer trong chính nhóm vượt trước do BM25 khi eligibility ổn định và không có explicit reopen/revision; không suy giới hạn này thành bảo đảm bao phủ toàn án khi model dừng hoặc thay đổi công việc rõ ràng.

Nhóm là đơn vị giới hạn đổi thứ tự, **không phải batch request**: BM25 không tự đọc ba paragraph trong một lượt, không tăng token/context caps, không gom ngữ nghĩa và không lấy mẫu. Kích thước cửa sổ do boundary policy mục 5.23–5.30 quyết định, không do BM25. Nhóm trước hết pending thì sang nhóm sau; vùng explicit skipped vẫn theo policy hiện có, không tự coi là assessed.

### 5.10. Hai chế độ và cách triển khai theo giai đoạn

| Mode | Thứ tự thực tế | Diagnostic và mục đích |
| --- | --- | --- |
| `mechanical_priority_v1` | Comparator cơ học nguyên bản. | Đối chứng, không cần chạy BM25. |
| `mechanical_need_observe_v1` | **Đúng như cơ học**, không dùng BM25 để chọn view. | Tính lựa chọn local giả định, ghi khác biệt và chi phí. Xác minh selector và hạn chế scope; không chứng minh chất lượng lựa chọn giả định. |
| `mechanical_need_local_v1` | Comparator cục bộ mục 5.9. | Chỉ thử sau khi chế độ ghi nhận và local invariants đạt; quyết định model có thể khác vì evidence đến theo thứ tự mới. |

Giai đoạn ghi nhận không tạo nghĩa vụ model phải đọc thêm và không đưa đề xuất BM25 vào prompt. Chưa chạy model mới chỉ để thu diagnostic. Khi cần kiểm sự khác nhau của quyết định model giữa mode cơ học và local phải là thí nghiệm được giao riêng; scripted replay không tạo được kết luận phản thực về model.

### 5.11. Cache, trace và resume của phần mở rộng

- Pin source hash, rules fingerprint, grouping config, BM25/analyzer profile và query-set fingerprint. Query-set fingerprint chứa refs/revisions/text bindings đã được chấp nhận, không chỉ số lượng needs.
- Index và groups cố định theo source/config; relevance scores cache theo query-set fingerprint. Eligibility derive từ canonical pending, không có cờ received/assessed riêng của index hoặc nhóm.
- Trace host-side gồm baseline choice, local proposed choice, applied mode, score/group/need relevance và query binding. Giới hạn diagnostic; không ghi toàn bảng BM25 mọi lượt hoặc thêm metadata vào prompt/schema.
- Preview không ghi state. Sau admission giữ selected source view và binding đã freeze. Unknown/retry giữ contract hiện hành, không resend do need revision mới.
- Restore cùng source/config/state chọn cùng kết quả; nếu không rebuild được cache thì tính lại từ bindings đã xác minh, không dùng index/query stale hoặc đổi mode âm thầm. Thiếu tài nguyên/không thể xác minh là lỗi rõ ràng; trường hợp query hợp lệ nhưng không có match chỉ fallback thứ tự nguồn như mục 5.8.

### 5.12. Rủi ro được hạn chế và phần chưa giải quyết

| Rủi ro | Biện pháp trong scope | Giới hạn còn lại |
| --- | --- | --- |
| Issue đầu tiên chi phối toàn án. | Giữ score cơ học và group ordinal trước relevance. | Chưa phát hiện issue ở phần model chưa tới trước khi dừng. |
| Một issue có nhiều needs tương tự. | Chuẩn hóa từng query rồi lấy max, không cộng dồn. | Một query sai vẫn có thể đổi thứ tự trong nhóm. |
| Need bị sửa nhưng query cũ còn tác động. | Adapter active/revision và query-set fingerprint. | Không tự sửa lỗi semantic của need. |
| Vùng không trùng từ vựng bị mất. | Điểm 0 vẫn pending và không bị loại. | Có thể không được ưu tiên sớm dù liên quan về ý nghĩa. |
| Vùng ít liên quan bị đẩy lùi mãi. | Groups cố định, không cho nhóm sau vượt nhóm trước. | Guard đọc hiện hành, explicit reopen và model dừng vẫn quyết định tiến trình thực tế. |

Không thêm stop rule “hết match BM25 thì hoàn tất survey”. Không có tuyên bố nhóm nhỏ bảo đảm đủ mọi issue hoặc giữ nguyên COLIEE recall.

### 5.13. Scope file và đầu ra cần làm thêm

| Phần việc | Scope dự kiến | Tiêu chí đầu ra |
| --- | --- | --- |
| Adapter và index query case | Module mới dự kiến `context_manager_v2/survey_need_priority.py`; tái dùng scorer nền. | Source-bound queries và BM25 local độc lập index candidate case; không provider. |
| Grouping và lựa chọn local | Scorer/selector mới và nhánh chọn automatic của `engine.py`. | Giữ comparator nền, group IDs ổn định, không làm mất pending hoặc vượt nhóm. |
| Config/bindings/trace | Các construction paths thực sự dùng Engine, như scope mục 5.5. | Tách observe/local, pin profile/query revisions, restore/admission ổn định; không sửa deployment. |
| Kiểm thử | Tests mới dự kiến `tests/test_survey_need_priority.py` và survey integrations. | Đạt mục 9.4; ghi nhận parity với nền và chi phí CPU/index/query scoring. |

Đây là phần thêm vào kế hoạch thực hiện, không phải code đã viết hoặc thí nghiệm đã chạy. Khi triển khai, phân quyền production/tests theo mục 5.5 và AGENTS.md; phạm vi batching mới được tách riêng ở mục 5.14–5.22, không gộp thành thay đổi ngầm của BM25. Không mở rộng sang classifier, embedding/reranker hoặc stop policy.

### 5.14. Gộp đọc/đánh giá — hiện trạng và thay đổi thực sự

| Khía cạnh | Code hiện tại được kiểm tra | Thay đổi cần làm |
| --- | --- | --- |
| Số decisions/action | Schema `assess_source_needs` mặc định tối đa 3; `source_gate.evaluate_batch` hard-limit 1–3 và cấm spans overlap. | Giai đoạn đầu giữ giới hạn 3; không chỉ sửa schema để quảng cáo nhiều items hơn host chấp nhận. |
| Nguồn đưa vào lượt tự đọc | `_next_model_survey_read` và `_query_leaf_payload` chọn một source window; `survey_read`/coverage có nhiều điểm giả định một window. | Planner/payload/manifest hỗ trợ danh sách windows riêng biệt từ query case, không nối qua gap thành một raw excerpt giả. |
| Input fitting | Có projection/aliasing và `InputPolicy.prepare`/tokenizer đã pin. | Exact count toàn request sau khi thêm từng window, gồm schema/refs/feedback; không cộng số token của các request đơn để quyết định fit. |
| Output và context | `CONTROLLER_OUTPUT_TOKEN_CAP=1024`; deployment hiện khai báo context 12.288, output tối đa 1.024; budget Engine kiểm tra hiện là input 8.500. | Giữ caps của run/profile được pin; kiểm input+reserved output theo config thật. Output đủ/không đủ cho nhiều decisions phải đo, không suy từ input còn trống. |
| Recovery | `finish_reason=length` có receipt xác minh có thể giảm offered item limit; malformed/overlap có repair/fallback single-assessment. | Giữ receipts/cost, nối recovery với pack limit/scope mới; không parse hoặc commit một phần JSON bị cắt. |

Các con số trên là giá trị code kiểm tra ngày 01/12/2026, không phải yêu cầu tăng tài nguyên. Khi triển khai phải kiểm config/spec thật. Batch assessment hiện có không đồng nghĩa đã có bộ tự đọc nhiều vùng ưu tiên trong một lượt.

Hai giới hạn độc lập:

- `max_primary_windows`: số cửa sổ nguồn mục tiêu có thể đưa vào payload.
- `max_assessment_items`: số quyết định model được phép trả về trong action.

Một paragraph có thể có nhiều propositions, nên hai đại lượng không tương đương. Không yêu cầu model gom các mệnh đề khác nhau thành một decision chỉ để vừa số items.

### 5.15. Config và thứ tự thực hiện

Thêm config orthogonal dự kiến `survey_pack_mode = single_v1 | multi_span_v1`; `single_v1` giữ đối chứng. `survey_read_order` vẫn điều khiển selector theo các mode trước, không bị packer thay thế.

Khởi tạo thử cho `multi_span_v1`: tối đa **2 primary windows**, mỗi window theo boundary policy mục 5.23–5.30 với 1.024 byte là mục tiêu mềm, tối đa **3 assessment items** hoặc ít hơn nếu recovery đang giảm. Sau khi local và thử nghiệm được giao cho thấy phù hợp mới khảo sát `max_primary_windows=3`; không tự tăng output/context cap. Đây là tham số thử, không phải bằng chứng 2 hoặc 3 tối ưu.

Các giai đoạn:

1. Audit baseline: đếm distribution số decisions/lượt, tokens, window sizes, length errors và malformed, từ artifact hợp lệ; không gọi inference chỉ để có baseline.
2. Local planner/manifest/coverage cho 2 windows, decisions cap giữ 3, các trường hợp fallback xuống 1; kiểm parity `single_v1`.
3. Khi được giao model experiment, so single và multi trên cùng selector/config; đo chất lượng và tổng chi phí gồm recovery.
4. Chỉ sau evidence mới quyết định thử 3 windows hoặc đề xuất giới hạn assessment lớn hơn theo mục 5.20.

### 5.16. Planner lấy prefix theo selector, không đổi ưu tiên

Planner làm việc trên bản sao read-only của state và query binding ở đầu `prepare`:

1. Nếu đang có explicit read/context request, unfinished continuation, draft/repair hoặc batch recovery cần xử lý thì phục vụ nghĩa vụ đó; v1 không chèn lookahead mới vào cùng lượt.
2. Chọn primary window đầu đúng selector đang bật. Không thay thứ tự bằng cách chọn đoạn ngắn hoặc dễ fit hơn.
3. Chỉ cân nhắc thêm window mới khi phần pending của paragraph trước có thể đưa đầy đủ trong giới hạn window/fitting hiện hành. Nếu paragraph đầu còn unread tail hoặc phải trim theo cap thì dùng một window và giữ continuation; không lấy paragraph sau lấp chỗ trống.
4. Xem ứng viên kế tiếp bằng selector trên view giả định đã lấy các targets trước ra khỏi danh sách **chỉ để lập packet**; không ghi chúng thành assessed trong state thật.
5. Với mode BM25 local, chỉ pack trong group cố định đầu còn pending. Không đưa group sau vào payload chỉ vì group đầu đã được đóng gói nhưng chưa assessed. Với nền cơ học, chọn prefix cùng mức điểm; không kéo đoạn điểm thấp lên để đủ số lượng.
6. Thêm ứng viên kế tiếp nếu window nguyên câu và toàn request fit. Nếu không fit thì bỏ ứng viên cuối khỏi packet, không bỏ qua nó để tìm ứng viên thấp ưu tiên nhưng ngắn hơn. Không chia câu để nhét window phụ; ngoại lệ câu quá dài phải được xử lý riêng khi tới đầu hàng đợi bằng mục 5.25–5.28, không thêm window sau nữa.
7. Dừng khi đạt max windows, giới hạn input/output hoặc không còn ứng viên được phép. Không bắt buộc payload phải đủ 2/3 windows.

Packing không gọi model hoặc phân loại ngữ nghĩa. BM25/query set được freeze ở đầu request; không giả sử model đã approved một need trong window đầu để xếp hạng window sau cùng payload. Need mới chỉ ảnh hưởng packet tiếp theo sau accepted decisions.

Groups của BM25 vẫn là nhóm lập lịch; bật multi-span mới cho phép gửi nhiều peers cùng nhóm trong một lượt. Không suy các peers là cùng legal issue, cùng citation hoặc một legal test.

### 5.17. Manifest nhiều windows và fit chính xác

Mỗi window có identity riêng, gồm source hash, canonical unit handle, `requested_span`, `offered_span`, phần pending/tail, raw ref, origin và vị trí trong packet. `requested` phải là scope thực sự cần đọc của window, không bao phủ các gap giữa hai windows.

Thiết kế host dự kiến có `survey_read_batch` chứa version/binding và danh sách windows; vẫn đọc được single-window record cũ. Không lưu bản sao raw text dài trong context; canonical catalog và request manifest giữ nguồn/refs đúng contract hiện hành.

- Payload có nhiều raw excerpts và bảng visible paragraphs/segments gắn đúng từng window. Số `[n]` in trong quotation có thể lặp, nên dispatch bằng canonical refs/handles và source offsets.
- Không tạo một excerpt `[min_start,max_end)` khi không gửi những byte ở giữa. Nếu hợp overlap/adjacent để tránh trùng raw thì giữ lineage và role/scope từng window; không gộp theo chữ giống nhau.
- Giữ supports/attribution context đã được yêu cầu theo contract hiện hành, không loại để nhét thêm primary window. Supports được hiển thị không tự trở thành assessed.
- Exact fitting dùng toàn payload cuối: projection/aliases, ref choices/schema, instructions/chat template, feedback và reserved output. Final frozen spec và manifest phải cùng bytes/tokens/bindings được admit; không chỉ đo raw text hoặc cộng count của các windows riêng lẻ.
- Nếu full packet không fit, bỏ window cuối được thêm và rebuild/count lại; không trim/bỏ evidence của các windows trước để ưu tiên windows sau. Nếu một window còn không fit thì dùng đường fallback/lỗi có sẵn.
- Cần cache các phần chung và bounded planning để không tái dựng payload/catalog không giới hạn. Báo số projections/exact counts và host latency; không coi ít requests hơn là đủ nếu prepare tăng mạnh.

Không thêm nhãn legal role hoặc yêu cầu model tin vào ranking. Descriptor cần chỉ rõ refs nào được assess và offered max items thực tế; không thay bộ nhãn semantic, mở thêm phase hay sửa model/reranker.

### 5.18. Decisions và coverage riêng từng span

Model vẫn chọn action đánh giá một hoặc nhiều visible spans độc lập. Batch hợp lệ có thể ít hơn số windows; các spans còn lại vẫn pending, không sinh mặc định `no_search_needed`.

Mọi batch cần:

1. Validate toàn bộ items theo schema/refs hiện tại, source hash, exact offsets, visibility, revisions và offered item limit.
2. Kiểm duplicate/conflicting/overlapping **decision spans** trên cùng source; supports có thể dùng chung nếu contract cho phép nhưng không tự settle scope được support.
3. Evaluate toàn bộ items trên context đầu batch rồi mới commit; không commit một prefix trước khi biết item cuối hợp lệ. Audit đường transaction hiện có và giữ/hoàn thiện tính atomic khi thêm multi-window.
4. Commit từng kết quả với provenance riêng trong cùng accepted action; reconcile context requests/grouping/needs sau batch theo contract hiện hành.
5. Chỉ những spans của accepted decisions được assessed theo quy tắc hiện có. Receipt xác nhận raw windows đã received không tương đương model đã đánh giá chúng.

Nếu một item sai, không tự giữ các item còn lại như đã được chấp nhận. Dùng feedback/repair hiện hành để model sửa hoặc assess nhỏ hơn. Không host tự sửa attribution/decision hoặc rút kết luận từ JSON thiếu.

Sau action, planner ưu tiên xử lý các nghĩa vụ của active packet chưa settle trước khi mở rộng packet mới. Nếu model chỉ assess window đầu, window sau đã received nhưng chưa assessed phải vẫn có đường đọc/đánh giá tiếp, kể cả khi query-set BM25 thay đổi. Explicit skip/defer/complete giữ policy hiện hành; không bắt buộc model đánh giá toàn bộ byte chỉ vì chúng đã được đưa vào payload.

### 5.19. Length, malformed và trường hợp cần thêm context

| Trường hợp | Hành vi dự kiến |
| --- | --- |
| Input packet không fit | Giảm số windows từ cuối, giữ thứ tự; còn một window thì dùng fitter/lỗi single hiện có. |
| Terminal `finish_reason=length` có receipt đủ chứng minh | Không parse/commit draft JSON; ghi toàn usage/error và áp dụng recovery giảm items hiện có, đồng thời giảm lookahead windows cho scope đang xử lý. Requests sau có binding mới; không xóa request lỗi. |
| JSON/schema/overlap không hợp lệ | Tái dùng bounded repair và single-assessment fallback hiện có; không thêm vòng tự retry vô hạn hoặc commit một phần. |
| `need_more_context` ở một target | Giữ chính xác target/context request và các peers chưa assessed; đọc thêm theo scope hiện có, không tiếp tục lookahead vì còn chỗ. |
| Unknown provider result | Giữ in-flight/call ID/reserve, collect cùng call theo contract; không gửi lại chỉ vì packer đã giảm windows. |
| Chỉ có thể trả một decision trong output cap | Cho phép action một item và giữ phần còn lại pending; giảm độ rộng nếu evidence cho thấy batch gây nhiều recovery. Không bắt model rút ngắn reasoning đến mất điều kiện/attribution. |

Giảm batch là thay đổi chỉ cho những request tiếp theo chưa admitted, không đổi payload/schema của request cũ. Recovery phải tồn tại qua restore, gồm offered limits và active-window bindings; không nhờ reset run để xóa cost/error.

### 5.20. Tăng giới hạn assessment chỉ sau kiểm tra input và output

Không sửa `maxItems` từ 3 lên số lớn hơn rồi coi xong. Nếu phép đo cho thấy nhiều windows còn dư input nhưng cap 3 decisions là bottleneck thật, cần một thay đổi phiên bản riêng, đồng bộ ít nhất:

- Host validator `evaluate_batch`, schema emitter, single/batch paths và limits từ context/config.
- Catalog/phase descriptors, kể cả chuỗi hard-code “one to three” và điều kiện recovery đang so với 3.
- Length recovery, malformed fallback và offered max trong manifest/frozen spec.
- Output budget: tokenizer đúng cho sample responses hợp lệ ở nhiều loại decision, raw generation thực nếu được giao; input fit không chứng minh output sẽ fit.
- Compatibility với structured output grammar của provider; local JSONSchema PASS chưa chứng minh remote grammar support.
- Rollback mode giữ cap cũ và source/schema/config bindings riêng.

Chưa chốt số mới như 4 hoặc 6, chưa đề xuất tăng `MAX_OUTPUT_TOKENS`/context cap hoặc deploy. Mục này xác định công việc cần đánh giá nếu cap 3 thật sự hạn chế, không cho phép âm thầm tăng caps để đạt mục tiêu batching.

### 5.21. Admission, restore và diagnostic cho multi-span

`survey_pack_mode`, max windows/items, planner version, selector/query/group bindings và exact frozen spec thuộc run/request fingerprint. Không resume sealed single-window snapshot bằng code mới mà không qua contract tương thích đã kiểm.

Preview không đổi state, không pop targets khỏi queue thật. Admission pin toàn packet và thứ tự windows. Receipt cập nhật received coverage đúng windows đã gửi; action result cập nhật assessed riêng từng decision. Crash giữa admission/receipt/action phải được replay như contract hiện có, không đánh dấu toàn packet complete từ một cờ chung.

Diagnostic host-side cần có: planned/offered window count và bytes/tokens, offered item cap, actual returned/accepted item count, pending targets, input/output usage, fit attempts và nguyên nhân giảm packet/recovery. Không log toàn lịch sử vào prompt. Không cộng diagnostic/scripted actions vào provider usage.

### 5.22. File dự kiến và nghiệm thu phần batching

| Phần việc | Scope dự kiến | Đầu ra |
| --- | --- | --- |
| Planner đa span | Module mới dự kiến `context_manager_v2/survey_packet.py`, dùng selector cơ học/BM25 đã tách. | Prefix ổn định, không vượt group, không gọi provider, không mutation hoặc chọn đoạn dễ fit sai ưu tiên. |
| Payload/manifest/coverage | `engine.py`, projection trong `model_view.py`/`survey_budget.py`, `survey_policy.py` và runtime snapshot nếu cần. | Nhiều windows có refs/coverage/continuation riêng; single-window parity, exact token fitting và restore đúng. |
| Catalog/validation/recovery | `catalog_descriptor.py`, `source_gate.py`, `tool_repair.py`, descriptors/profile liên quan khi thực sự cần. | Cap offered nhất quán, không overlap/partial commit, limits/recovery bền qua restart; giai đoạn đầu giữ max 3. |
| Config/binding/trace | Construction paths đúng như các phần trước. | Pack mode orthogonal, fingerprint rõ, không sửa deployment/index candidate case/model. |
| Kiểm thử độc lập | Tests mới dự kiến `tests/test_survey_packet.py` và các integration batch/coverage/recovery phù hợp. | Đạt mục 9.5, có lệnh tái hiện/actual-source refs và report chi phí; không provider trong local tests. |

Khi triển khai, Main giao implementer production và tester/tester_advanced kiểm tra độc lập, ownership không overlap. Tài liệu này chỉ lập kế hoạch. Lợi ích dự kiến là ít lần gửi instructions/schema/metadata và ít round trips; không cam kết giảm nguyên văn duy nhất hoặc chất lượng giữ nguyên trước khi thử.

### 5.23. Sửa boundary — nguyên tắc đã được chốt

**Mặc định không cắt giữa câu; không cắt giữa từ hoặc tách nhầm citation/reporter.** Không dùng ngoại lệ câu quá dài để tiếp tục cắt tùy ý mọi cửa sổ. Thứ tự ưu tiên là nguyên câu → nguyên mệnh đề/mục → ranh giới từ chỉ khi bắt buộc do một câu không fit.

| Trường hợp | Quy tắc mới |
| --- | --- |
| Câu nguyên vẹn fit payload | Gửi nguyên câu, dù dài hơn mục tiêu 1.024 byte. Nếu nhiều câu thì chọn các câu hoàn chỉnh gần mục tiêu, không cố lấp đầy cap. |
| Reporter/citation xuống dòng | Nhận diện vùng literal được bảo vệ; không coi dấu chấm bên trong là cuối câu. Raw text/offsets giữ nguyên. |
| Quotation gồm nhiều câu | Chia ở ranh giới câu, giữ câu dẫn/attribution cần thiết hoặc trạng thái thiếu attribution; không tự gom các câu thành một need. |
| Một câu nguyên vẹn không fit request tối thiểu | Dùng bounded continuation, ưu tiên mệnh đề hoặc mục liệt kê; ranh giới từ chỉ là phương án cuối. Ghi rõ fragment và phần còn tiếp. |
| Đã đọc thêm nhưng chưa đủ nghĩa | Giữ draft/uncertainty hoặc hoãn cục bộ có lý do, tiếp tục phần khác; không coi là `no_search_needed` và không dừng run chỉ vì câu dài. |

Ranh giới cơ học đúng chưa chứng minh proposition đủ nghĩa hoặc attribution đúng. Model vẫn đánh giá điều kiện/ngoại lệ/quan hệ nguồn. Không hứa giữ toàn citation trong một request nếu chính citation lớn bất thường hơn ngân sách tối thiểu: trường hợp ngoại lệ cũng phải đánh dấu thiếu và đọc nối tiếp, không tạo citation identity từ fragment.

### 5.24. Bộ boundary dùng chung, bảo vệ reporter và offsets

Tạo module dự kiến `context_manager_v2/source_boundaries.py`, dùng chung cho window planner, `survey_budget.prefix_ends`, `source_gate.segments` và các đường context/explicit/continuation liên quan. Không để một bước nhận diện hết câu nhưng bước sau lại cắt bằng regex khác.

1. Phân tích nguyên paragraph hoặc phạm vi canonical cần thiết trước khi chọn window; không coi cuối mảnh visible là cuối câu nếu nguồn còn tiếp.
2. Tạo boundary index và các protected spans trên raw UTF-8 source. Nhận diện reporter/neutral citations, initials/judicial titles, decimal numbers và cấu trúc liệt kê bằng quy tắc có version.
3. Với whitespace xuống dòng bất thường, dùng view chuẩn hóa chỉ phục vụ phân tích, kèm mapping về raw byte ranges. Ví dụ raw `D.L\r\n.\r\nR (4th ) 139` cần được nhận ra là một reporter expression; không sửa corpus thành chuỗi mới hoặc dùng offsets của view chuẩn hóa làm offsets nguồn.
4. Không cắt ở punctuation nằm trong protected span. Không dùng quy tắc quá rộng “mọi chữ hoa quanh dấu chấm đều không tách”; phải kiểm negative cases để vẫn tách câu bình thường.
5. Phân biệt sentence boundary, clause/list boundary và word boundary; không gọi dấu `;` tự động là hết câu hoặc đủ proposition. Paragraph marker `[n]` không tự chứng minh hết quotation; label trùng giữ identity riêng.
6. Tính một lần theo source hash/rules binding rồi tái dùng; không quét toàn nguồn mỗi fit probe. Thay rules hoặc mapping phải đổi fingerprint.

Tái hiện local trong cuộc trao đổi đã cho thấy `source_gate.segments` chia [25] của 053591 thành segment đầu `[10475,10635)` kết thúc sau `D.L\r\n.\r\n`, segment sau `[10635,10892)` bắt đầu `R (4th )... Décary`. `prefix_ends` cũng có thể chọn ngay điểm cuối window 1.024 byte trước các sentence boundaries. Đây là evidence cơ học, không chứng minh mọi decision sai do host hoặc xác minh tỷ lệ 10/15 queries.

### 5.25. Window planner và exact fitting theo ranh giới

Trình tự mới sau khi selector chọn paragraph:

1. Nếu bắt đầu từ đầu câu, chọn một hoặc nhiều câu nguyên vẹn gần mục tiêu 1.024 byte. Nếu câu đầu dài hơn mục tiêu, thử nguyên câu, không cắt trước chỉ vì vượt byte target.
2. Dựng payload với supports/attribution cần giữ và exact count toàn rendered request, cả schema/feedback và output reservation.
3. Nếu không fit, giảm số **câu nguyên vẹn từ cuối**, sau đó bỏ optional windows/metadata phụ theo chính sách rõ; không cắt nửa câu để giữ đủ số windows.
4. Chỉ kết luận “câu quá dài” sau khi thử một câu với packet tối thiểu hợp lệ: không có lookahead, paging metadata gọn và working context đúng cap. Không dùng ngoại lệ do window phụ hoặc lịch sử phình to.
5. Khi một câu vẫn không fit, bước vào long-sentence continuation mục 5.26. Clause/list boundary được ưu tiên, sau đó word boundary; giữ UTF-8 và protected spans trong khả năng ngân sách. Không cắt âm thầm giữa chữ để tận dụng token còn dư.
6. Nếu điểm bắt đầu đã ở giữa câu do historical assessed span hoặc explicit scope, thêm context đầu câu/refs nếu fit và đánh dấu phần thiếu; không giả đầu scope là đầu câu. Context đã assessed không tự bị assessed lại.

`logical_scope`, `requested_span`, `offered_span` và pending tails phải phản ánh lựa chọn mới. Boundary index tham chiếu source thật, không biến phần cuối packet thành dấu hết câu. Single và multi mode mới cùng dùng policy này; giữ legacy window behavior để đo đối chứng riêng.

### 5.26. Câu quá dài — đọc nối tiếp không tích lũy input vô hạn

Không yêu cầu gửi tích lũy `query case`, rồi `query case + candidate case`, rồi `A+B+C` của cùng câu. Dùng `working context có giới hạn + fragment nguyên văn mới`, với cursor tiến theo raw offsets.

Trạng thái cục bộ dự kiến `long_sentence_draft` gồm source/scope/rules binding, cursor đã received, refs tới phần đã đọc, boundary flags, revision và ghi chú tạm được model chấp nhận. Host chỉ cập nhật trạng thái cơ học từ receipt/action hợp lệ, không tự viết kết luận semantic.

| Thành phần | Quy tắc |
| --- | --- |
| Attribution | Giữ câu dẫn literal ngắn hoặc refs; nếu chưa rõ thì giữ `unknown`. Không tự gán toàn khối cho một authority. |
| Mệnh đề đang xây dựng | Ghi chú tạm của model có refs, đánh dấu provisional; không dùng thay nguyên văn nguồn. |
| Điều kiện/ngoại lệ đang chờ | Giữ rõ nội dung hoặc refs và trạng thái chưa giải quyết; không xóa để làm draft fit mà vẫn nói hoàn chỉnh. |
| Raw overlap | Chỉ phần nối cú pháp/context cần thiết, có cap; không gửi lại toàn bộ prefix. |
| Fragment mới | Span nguồn liên tiếp theo cursor, có `missing_prefix`/`missing_suffix`, boundary kind và provenance. |

Các trường ghi chú semantic là phần bổ sung có schema/output budget rõ, ưu tiên đi cùng lượt đánh giá hiện hành; không thêm một model tóm tắt riêng, không sinh summary toàn án. Chưa có field đã được model cung cấp thì host không tự tạo “đã đủ test”.

Working context, refs đang hiển thị và overlap có token caps được pin trong config. Chi tiết đầy đủ giữ ở host và mở theo refs/paging. Khi giới hạn buộc thu gọn, model có thể giữ refs/uncertainty rồi tiếp tục hoặc hoãn; không bắt buộc một bản tóm tắt ngắn phải lưu đủ mọi quan hệ của câu dài tùy ý. Summary drift là rủi ro cần đánh giá, không gọi cơ chế này là lossless.

### 5.27. Được assess mệnh đề đủ nghĩa, không cấm mọi fragment

Không áp dụng quy tắc cứng “mọi mảnh của câu dài đều không được search_needed”. Một câu có thể chứa mệnh đề tự đứng được. Model có thể chọn mệnh đề đó khi thực sự đủ nghĩa và có conditions/attribution cần thiết; boundary flags vẫn giữ trong evidence.

- Mảnh bị host cắt đầu/cuối không mặc nhiên được coi proposition hoàn chỉnh; model phải có lựa chọn read-next, retain draft hoặc defer rõ ràng.
- Ref và quote selectors phải dùng cùng visibility/boundary metadata; không để đường nhập quote bỏ qua việc đoạn đang thiếu phần trước/sau.
- Need được duyệt phải trỏ raw refs/spans đã received theo contract; ghi chú tạm không thay proposition nguyên văn hoặc query source-bound.
- Nếu phần tiếp sau có thể giới hạn/đảo ý đang đọc, giữ draft cho đến khi đủ căn cứ. Nếu cần sửa một need đã accepted, dùng revision hiện có, không sửa lịch sử.
- Không tự gộp những câu cùng khối quotation hoặc cùng citation thành một need. Giữ câu dẫn trong working context giúp model, không phải host xác minh attribution hoặc số nguồn.

Các bổ sung controls/descriptors chỉ phục vụ boundary/continuation/draft; giữ nhãn semantic và pha survey→retrieval hiện có. Không mở search candidate case giữa pha survey.

### 5.28. Tiến triển, hoãn cục bộ và tiếp tục run

Mỗi lượt đọc nối tiếp cần có tiến triển quan sát được: received thêm raw span mới, accepted assessment/draft revision có thay đổi thực, hoặc chuyển scope sang trạng thái hoãn cục bộ có lý do. Gửi lại cùng evidence với cùng draft không được tính là tiến triển chỉ vì request mới.

Nếu lặp không tiến triển hoặc đã đọc hết scope nhưng chưa kết luận được, dùng một transition hoãn cục bộ đã kiểm contract hoặc bổ sung rõ nếu đường hiện có chưa hỗ trợ. Giữ source scope, refs, cursor, unresolved reason và nghĩa vụ chưa làm; scheduler chuyển sang công việc khác thay vì tự chọn lại ngay scope đó.

Không dùng transition hoãn để tự ghi `no_search_needed`, assessed hoặc đủ evidence. Tách cursor đọc khỏi semantic coverage: đã streamed hết câu không chứng minh đã assessed mọi byte. Không giấu source unresolved khỏi báo cáo cuối; nếu hoàn tất công việc khác mà còn scope hoãn thì báo partial/semantic unresolved theo contract, không giả whole-case complete.

Phải kiểm interactions với current guards, source-gate unresolved/drafts, group eligibility và completion reducer: chỉ thêm một cờ defer mà guards vẫn chọn lại cùng scope không đạt mục tiêu chạy liên tục. Khi không còn việc runnable, run kết thúc theo trạng thái partial được định nghĩa rõ, không treo vô hạn hoặc hỏi người dùng vì nội dung câu quá dài.

Model được quyền quay lại scope hoãn với evidence mới hoặc yêu cầu rõ. Scheduler không tự reopen nó mọi lượt. Nếu cần giới hạn no-progress/resume attempts thì pin trong config và lưu counters qua restart; elapsed time đơn thuần không phải căn cứ bỏ evidence.

Đây là điều chỉnh scheduler cục bộ để đáp ứng yêu cầu vận hành, không tăng quota hoặc bỏ các stop conditions do provider/budget/source drift. Unknown provider call vẫn collect đúng cùng call; không resend hoặc đổi grant/budget để tiếp tục.

### 5.29. Bảo đảm input cap và state bền qua resume

Invariant trước admission: `actual rendered input tokens <= configured input cap` và `input + reserved output <= model context cap`. Không dùng byte count hoặc tổng count từng phần làm bằng chứng fit.

Thiết kế phải giới hạn cả instructions/catalog/menus/refs/feedback/working draft, không chỉ raw fragment. Chuẩn bị sẵn đường điều khiển tối thiểu với bounded refs và schema hợp lệ, đã kiểm bằng tokenizer thật trên states lớn; payload này phải còn chỗ cho fragment mới và output theo cap hiện hành.

Thứ tự giảm payload: bỏ windows phụ → phân trang metadata không cần ở lượt hiện tại → giới hạn working context bằng refs/paging mà giữ uncertainty → giảm raw mới tới boundary hợp lệ. Không âm thầm bỏ attribution/điều kiện để giữ lượng raw hoặc số windows. Không admit request chưa fit; cấu hình có control payload tối thiểu không fit là lỗi cấu hình cần phát hiện local trước run, không coi là nội dung khó rồi retry model.

Output fields của working draft có giới hạn độ dài/số refs rõ; length/malformed giữ quy tắc không parse JSON thiếu, bounded recovery và cost accounting đã nêu. Khi thu gọn draft không fit output, cho phép defer và tiếp tục, không lặp vô hạn để ép model tạo JSON lớn hơn output cap.

Pin boundary policy/rules, draft schema/caps, source/query/group bindings, cursor và selected packet trong admission. Cursor chỉ tiến theo receipt hợp lệ, semantic status theo accepted action; preview không cập nhật chúng. Crash/restore không mất draft refs, không double assess và không biến scope hoãn thành pending tự đọc ngay. Giữ raw refs/history canonical để audit; projection nhỏ không xóa evidence đã lưu.

### 5.30. Scope triển khai, thứ tự và giới hạn nghiệm thu

| Thứ tự | File/scope dự kiến | Đầu ra |
| --- | --- | --- |
| 1. Boundary/protected spans | Module mới `source_boundaries.py`, detector literal hiện có khi tương thích. | Sentence/clause/word boundaries với raw offset mapping; reporter xuống dòng không bị tách sai. |
| 2. Window và segments | `engine.py`, `survey_budget.py`, `source_gate.py`; đường automatic/context/explicit/remaining selectors liên quan. | 1.024 byte soft target, không cắt câu fit; segment không tự hoàn chỉnh ở mép window; protected spans nhất quán. |
| 3. Context và long-sentence state | `survey_policy.py`, projection/runtime snapshot, descriptors/schema cần thiết và module draft nếu phù hợp. | Bounded context, model draft refs/uncertainty, cursor và metadata fragment bền; không summary toàn án. |
| 4. Hoãn cục bộ và progression | Source/survey scheduler, guards và completion projection liên quan. | Scope không tiến triển được park rõ, công việc khác tiếp tục, unresolved không bị tính complete hoặc tự lặp. |
| 5. Tích hợp packing | `survey_packet.py` dự kiến và selector integrations. | Ngữ cảnh bắt buộc đứng trước optional windows; giảm windows thay vì cắt câu để đủ batch. |
| 6. Kiểm độc lập | Tests boundary/streaming/coverage/restore/real tokenizer. | Đạt mục 9.6; lệnh tái hiện actual-source, no provider trong local tests. |

Giữ nguồn/hashes/offsets và snapshots cũ; code/config mới có pins riêng. Khi được giao code, phân ownership implementer/tester theo AGENTS.md. Nghiệm thu local chứng minh fit/state/protocol và boundary trên fixtures, chưa chứng minh model hiểu đúng mọi câu, giảm 10/15 queries hoặc tăng COLIEE F1.

## 6. Chi phí phải tính đầy đủ

Tổng chi phí mới = tiền xử lý + khảo sát của model chính + đọc bổ sung + lỗi/retry.

Trong phạm vi đã chốt, tiền xử lý là host scan/score, derive queue và, ở mode mở rộng, build index BM25 query case/grouping/query scoring. Đo CPU time/memory cùng tác động lên `prepare`, không thêm inference. Báo riêng index build một lần và recompute theo need revision; observe cũng có chi phí dù không đổi thứ tự. Nếu một hướng tham khảo được chấp thuận sau này thì phải tính cả classifier, embedding/reranker hoặc LLM summary. Cache phải gắn source hash và cấu hình/schema tương ứng; không ghi vào nguồn canonical.

Với multi-span, tính thêm planner/projection/exact-count CPU cost, tổng output và mọi lượt recovery. So cùng selector giữa single và multi để tách lợi ích đóng gói khỏi việc đổi thứ tự. Giảm requests không đủ nghiệm thu nếu total tokens/latency tăng hoặc mất điều kiện/attribution.

Với boundary/streaming, tính thêm boundary index/mapping, raw overlap, câu dẫn được gửi lại, working draft input/output và các lượt continuation/defer/revisit. Báo lượng nguyên văn mới riêng lượng overlap. Không coi park unresolved hoặc dừng partial là tiết kiệm đạt chất lượng.

Phân biệt:

- Token nguyên văn duy nhất được model chính đọc.
- Tổng input/output của mọi lượt, gồm instructions, schema, metadata, văn bản gửi lại và malformed/retry.
- Requests, preprocessing latency, host latency, provider latency và thời gian chờ quan sát được.
- Chi phí chuẩn bị một lần và chi phí thực tế mỗi án.

Không mặc định ít token nguyên văn đồng nghĩa tổng latency thấp hơn. Một pipeline tiền xử lý nhiều lượt có thể triệt tiêu phần tiết kiệm.

## 7. Evidence nội bộ và ví dụ nguồn thật

### Survey lịch sử 021095

Theo [audit survey 25/11/2026](../../reviews/cm4_survey_semantic_20261125/REPORT.md): 142 controller requests, 794.926 input tokens, 27.818 output tokens gồm malformed, và coverage đầy đủ trên paragraph domain. Audit vẫn phát hiện thiếu tiêu chí legal test và lỗi attribution. Đây là artifact lịch sử, không chứng minh code hiện tại chắc chắn có cùng lỗi.

Trong cuộc trao đổi này, Codex đếm local văn bản gốc bằng tokenizer Qwen đã pin: 11.506 token cho raw source 48.635 byte. SHA-256 `a2d761afdaad90294cd8cc595dee8c3d2229902c8b0b0570beea04b6be2da3bf`.

Không chia tổng input cho token nguồn để coi toàn bộ phần chênh là lãng phí: chúng đo hai đại lượng khác nhau. Số liệu cho thấy cần đo cả số lượt và overhead gửi lại, ngoài việc chọn ít nguyên văn hơn.

### Minh họa thủ công trên 053591

Nguồn: [`053591.txt`](../../../data/task1_train_files_2026/cases/053591.txt). SHA-256 `3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989`; xem [selection artifact](../../reviews/cm4_fresh_053591_20261201/selection.json).

| Cụm đoạn in trong án | Nội dung quan sát được |
| --- | --- |
| [15] | Standard of review và câu hỏi áp dụng đúng legal test. |
| [17]–[19] | Procedural fairness khi dùng thông tin bên ngoài; có lập luận đương sự, nguyên tắc được trích và nhận định của tòa. |
| [20]–[23] | Phân biệt risk trong PRRA với hardship trong H&C; có quy tắc và áp dụng. |
| [24]–[26] | Best interests of the child và việc cân trọng số. |
| [27]–[28] | Khiếu nại sai sót về facts; là một nhánh riêng cần xem xét. |

Đoạn [21], bytes UTF-8 `[8591,9920)`, chứa câu:

> Thus the focus is on hardship, which has a risk component, not on risk as such.

Đây là câu nằm trong phần tòa dẫn phân tích của Justice Lagacé và các trích dẫn lồng bên trong. Không dùng riêng câu này để tự xác định query case dẫn candidate case nào.

Phép đếm local trong cuộc trao đổi bằng tokenizer đã pin:

- Toàn raw source: 3.055 token.
- Chọn thủ công [15], [17], [18], [20], [21], [24], [25]: 1.310 token, giảm khoảng 57% phần nguyên văn.
- Tokenizer asset SHA-256: `5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42`; dùng `add_special_tokens=False`, không truncation/padding.

Đây chỉ là minh họa dung lượng, không phải kết quả của selector tự động. Tập chọn thiếu nhánh [27] và nhiều đoạn application; không coi 57% là mức tiết kiệm giữ nguyên chất lượng hoặc giảm 57% tổng input.

Run 053591 hiện đã có [báo cáo hậu kiểm](../../reviews/cm4_053591_postrun_20261201/REPORT.md). Phép chọn thủ công trên không phải ablation của run đó và không giải thích nguyên nhân các lỗi semantic trong run.

## 8. Nghiên cứu tham khảo và giới hạn suy rộng

| Nguồn | Evidence liên quan | Giới hạn khi áp dụng |
| --- | --- | --- |
| [LegalSeg, NAACL 2025](https://aclanthology.org/2025.findings-naacl.63/) | Hơn 7.000 bản án, khoảng 1,4 triệu câu gán bảy vai trò; dùng ngữ cảnh và cấu trúc có lợi hơn chỉ xét từng câu riêng. | Án Ấn Độ; phải đánh giá chuyển miền sang án Canada. Phân loại vai trò chưa chứng minh chọn đủ evidence cho COLIEE. |
| [Leveraging Rhetorical Role-Based Summarization for Legal Case Retrieval, COLIEE 2025, trang 23](https://coliee.org/documents/Proceedings/2025-Proceedings.pdf#page=29) | Phân loại vai trò rồi tạo query/case ngắn từ các câu facts. Tác giả báo cáo kết quả official chưa tốt. | Không lấy sự tồn tại của phương pháp làm bằng chứng cắt theo một vai trò là đủ; đây không phải ablation cô lập cho thiết kế đang đề xuất. |
| [DoSSIER, COLIEE 2021](https://arxiv.org/abs/2108.03937) | Trong thí nghiệm của tác giả, retrieval paragraph-level tốt hơn document-level; kết hợp lexical/dense retrieval. | Evidence về retrieval, không phải chứng minh dừng survey sớm giữ nguyên recall. |
| [LongLLMLingua, ACL 2024](https://aclanthology.org/2024.acl-long.91/) | Cho thấy nén context có thể giảm token và cải thiện kết quả trong benchmark được thử. | Không chuyển tỷ lệ tiết kiệm của benchmark thành cam kết COLIEE/Qwen; bộ nén vẫn có chi phí và nguy cơ mất thông tin. |
| [Sufficient Context, ICLR 2025](https://research.google/pubs/sufficient-context-a-new-lens-on-retrieval-augmented-generation-systems/) | Tách lỗi context thiếu khỏi lỗi model không tận dụng được context đã đủ. | Không chứng minh một confidence score hay lời model nói “đủ” bảo đảm đã khám phá mọi issue chưa đọc. |
| [Query-driven Relevant Paragraph Extraction from Legal Judgments, LREC-COLING 2024](https://aclanthology.org/2024.lrec-main.1177/) | Nghiên cứu tìm paragraph pháp lý theo query và quan sát khoảng cách zero-shot/fine-tuned, cùng khó khăn chuyển miền ở query. | Không dùng điểm liên quan để khẳng định đủ evidence; paper không kiểm chứng thuật toán nhóm 3/BM25 cục bộ đang đề xuất. |

Nhận định thiết kế rút ra từ các nguồn: ưu tiên chọn evidence theo cấu trúc/vấn đề và giữ nguyên văn để model kiểm chứng; chưa có bằng chứng để chốt trọng số cố định theo loại đoạn hoặc tỷ lệ cắt tối ưu.

## 9. Kiểm chứng cho scorer và hàng đợi khi được giao triển khai

### 9.1. Local, không provider

| Nhóm kiểm tra | Tiêu chí đạt |
| --- | --- |
| Feature extraction | Đúng fixture có/không heading, citation, quotation, enumeration; không tính `[n]` là list; matched spans khớp nguồn, có UTF-8/CRLF và số đoạn lặp. |
| Điểm và tie-break | Tính đúng công thức v1, mỗi nhóm chỉ tính một lần; tất cả điểm 0 thì thứ tự bằng source-order; cùng điểm chọn theo offsets ổn định. |
| Eligibility | Assessed/skipped/reopened/revised và phần received-chưa-assessed tuân theo policy hiện có; queue không tự settle hoặc skip. |
| Bảo toàn intervals | Hợp queue bằng hợp pending sau mọi transition; có gaps, partial paragraph và metadata thiếu; không bỏ byte hoặc trùng nghĩa vụ. |
| Tôn trọng luồng đang chạy | Explicit read, pending continuation, context request, unresolved/draft/repair không bị priority chen ngang hoặc thay scope. |
| Fit/boundary | Legacy giữ fitter cũ làm đối chứng; mode mới dùng mục 5.23–5.30, nguyên câu khi fit và continuation khi câu quá dài; giữ token caps/pending, không âm thầm bỏ vùng. |
| Preview/admission/resume | Preview không mutation; admitted view không đổi; restore chọn đúng cùng vùng; nguồn/config thay đổi bị nhận diện; unknown không resend. |
| Legacy | `source_order` giữ hành vi cũ; snapshot cũ không tự bật priority; config mới không được gắn vào sealed history. |

Các fixture cần thay đổi trạng thái thật hoặc integration với Engine, không chỉ tự tính lại công thức scorer. Kiểm actual-source read-only để xác minh hash/offset/features; mọi nhãn về ý nghĩa trong report chỉ là chẩn đoán, không gold.

### 9.2. Chi phí host và nghiệm thu scope

- Đo riêng build-score một lần và selection/prepare lặp; bảng điểm không bị rebuild ở mọi lượt.
- So source-order với priority trên cùng immutable state/source; ghi sample count, median/p95, memory nếu đo được và phần cache build tính riêng.
- Kiểm tra scope gồm nền cơ học, BM25 cục bộ, multi-span và boundary/long-sentence continuation tại mục 0; không sampling/classifier/model changes. Khai báo riêng bounded draft/defer scheduler, schema/descriptor phục vụ fit/state; không mở thành summary toàn án hoặc semantic prompt iteration.
- Chốt local khi invariants và compatibility đạt, hoặc báo blocker có bằng chứng. Không gọi local PASS là giảm token hoặc semantic/F1 PASS.

### 9.3. Thử model chỉ khi có yêu cầu riêng

Nếu được giao chạy thực nghiệm, tách hai phép so sánh: (a) source-order/cơ học/BM25 với pack mode cố định; (b) single/multi-span với selector cố định và item cap ban đầu giữ 3. Giữ model, context/output caps, semantic instructions/labels, stop/coverage policy, corpus/chunk/retrieval/reranker; khai báo khác biệt descriptors/manifest nếu có. Mỗi cấu hình có code/config bindings riêng; model decisions có thể khác. Mode observe không thay run thật khi đánh giá tác động semantic.

Báo tổng input/output/requests/latency/cost gồm lỗi/retry/unknown, coverage khi kết thúc và gold retention/output quality offline nếu có. Không lấy gold làm đặc trưng chấm điểm. Không tự thêm model run hoặc sửa stop rule để đo đủ mọi biến thể tham khảo.

### 9.4. Kiểm tra bổ sung cho BM25 cục bộ

| Nhóm | Tiêu chí đạt |
| --- | --- |
| Query adapter | Chỉ lấy approved needs có binding hợp lệ; revise/group/defer/supersede làm query fingerprint cập nhật đúng; không tạo query từ unresolved hoặc text không có provenance. |
| Index cố định | Raw/hash/offset không đổi; thống kê không đổi khi pending thay đổi; không rebuild mỗi lượt; không tác động index candidate case hoặc gọi provider. |
| Kết hợp queries | Positive/max normalization đúng; không cộng dồn duplicate needs; mọi score 0, query rỗng hoặc không có query thì fallback thứ tự nguồn. |
| Grouping | Group size 3 và membership cố định theo source/score/config, kể cả sau partial assessment/skip/reopen/restore; số đoạn in lặp không trùng identity. |
| Comparator | Điểm cơ học và group ordinal luôn trước relevance; P6 không vượt P1/P2 trong ví dụ; không mất vùng 0 điểm hoặc thêm batch request. |
| Đổi query giữa nhóm | Áp dụng query-set revision mới cho lựa chọn mới; không đổi view đã admitted hoặc chen ngang continuation. |
| Observe parity | Cùng state thì chọn cùng view/refs/fit như nền cơ học; không thêm prompt/schema fields hoặc nghĩa vụ đọc; diagnostic giả định không thành action/delivery. |
| Pending và resume | Invariants mục 9.1 vẫn đạt cho mọi mode; group eligibility derive canonical state; index/query stale bị phát hiện, không âm thầm đổi mode. |
| Chi phí | Báo build index/groups, recompute queries, repeated prepare/selection và cache reuse riêng; tests không tự gọi paid inference. |

Mode local chỉ được nghiệm thu local sau khi các invariants và observe parity đạt. Không suy phép kiểm thuật toán này thành evidence giảm token, khám phá đủ issues hoặc nâng F1.

### 9.5. Kiểm tra bổ sung cho gộp đọc/đánh giá

| Nhóm | Tiêu chí đạt |
| --- | --- |
| Single parity | `single_v1` giữ source windows, schema/limits và coverage cũ trên cùng config; không tự bật multi cho legacy snapshots. |
| Thứ tự và groups | Chọn đúng prefix selector; không vượt nhóm BM25 hoặc bỏ ứng viên dài để lấy ứng viên thấp hơn; query mới trong packet chưa được dùng trước accepted action. |
| Partial đầu/giữa packet | Window đầu còn tail thì không lookahead; không cắt câu để nhét window cuối. Câu quá dài xử lý riêng theo mục 5.25–5.28; peers received-chưa-assessed không biến mất. |
| Exact tokens | Toàn rendered request nằm trong input cap và input+output reservation đúng; test sát biên bằng tokenizer thật, schema/refs/feedback/profile cùng frozen spec. |
| Output/recovery | Length terminal không commit JSON thiếu; offered items/windows giảm cho request sau; malformed fallback bounded, không retry unknown. |
| Atomic decisions | Item cuối sai thì không commit các item đầu; duplicate/overlap bị chặn; shared support không tự assessed; partial valid response để peers pending. |
| Raw/provenance | Noncontiguous windows không lấp gap; paragraph labels lặp/UTF-8/CRLF giữ đúng refs, hash, offsets và lineage. |
| Context request | Request thêm context của một target giữ các peers chưa assess và các controls đọc cần thiết; không dùng toàn packet để thay scope target. |
| Admission/resume | Freeze toàn packet/limits/binding; crash-replay ở admission/receipt/action không double assess hoặc tự hoàn tất peers; preview read-only. |
| BM25 mode và pack mode | Kiểm các kết hợp single/multi với cơ học/observe/local, giới hạn trong group và parity observe trên cùng pack mode. |
| Chi phí/chất lượng | Local đo số fit/projection/count và CPU; nếu có model experiment thì báo total token/requests/latency/recovery, issue/test completeness và gold offline ở đúng mức evidence. |

Nghiệm thu giai đoạn đầu không yêu cầu tăng item cap hoặc deploy. Nếu gộp gây output length/repair nhiều hơn hoặc làm thiếu điều kiện/attribution, giữ bằng chứng, giảm max windows hoặc quay về single bằng config version rõ; không bỏ run lỗi ra khỏi phép so chi phí.

### 9.6. Kiểm tra boundary, câu quá dài và chạy tiếp

| Nhóm | Tiêu chí đạt |
| --- | --- |
| Tái hiện nguồn thật | Kiểm [21]/[25] của 053591, điểm cắt 1.024 byte và `D.L\r\n.\r\nR...`; sau sửa không tách bên trong reporter hoặc cắt câu fit, raw/hash/offset giữ nguyên. |
| Ranh giới dùng chung | Window/segment/fit dùng cùng protected spans và sentence IDs; test viết tắt, citations lồng, initials, decimals, ellipsis, Unicode/CRLF, negative cases phải tách và paragraph labels trùng. |
| Soft byte target | Câu >1.024 byte nhưng fit token cap vẫn được gửi nguyên; nhiều câu vượt cap thì bỏ câu cuối; không kích hoạt fragment exception do optional windows chiếm chỗ. |
| Long-sentence exception | Một câu không fit control packet tối thiểu thì clause/list boundary trước word boundary; flags/cursor/tail đúng; không cắt UTF-8/từ âm thầm hoặc giả fragment đủ nghĩa. |
| Ref/quote paths | Cả hai selector nhận boundary/visibility metadata; mệnh đề đủ nghĩa được model quyết định, ghi chú draft không thay raw proposition và không tự group authorities. |
| Token control | Kiểm full rendered input và input+reserved output sát biên bằng tokenizer thật; metadata/refs/draft/overlap bounded trên states lớn, control payload tối thiểu còn chỗ cho tiến triển; không gửi over-cap. |
| Context/provenance | Giữ attribution unknown, điều kiện/ngoại lệ đang chờ và refs khi draft thu gọn; phần ngữ cảnh cũ không tự assessed lại. Missing-prefix/suffix không bị mất qua projection. |
| Progress/defer | Chuỗi câu dài tiến cursor hoặc accepted revision; lặp cùng evidence/draft thì hoãn cục bộ rõ và chọn việc khác, không quay lại vô hạn, không sinh no_search/assessed giả. |
| Completion | Hoãn không tạo semantic complete; công việc khác chạy tiếp, cuối cùng có thể partial với scope unresolved rõ. Không đổi pha survey→retrieval hoặc cho search sớm; test guards/drafts/group eligibility không khóa vô hạn. |
| Restore/unknown | Preview read-only; admission pin packet/draft; cursor theo receipt, decisions theo action; restart không bỏ tail/double assess/tự reopen scope park; unknown không resend. |
| Packing | Khi context/câu dài chiếm budget thì giảm windows trước; mọi tổ hợp selector/pack/boundary modes giữ group order và unresolved peers. |
| Chi phí | Đo raw mới/overlap/draft tokens, requests/length/repair/defer/revisit và CPU count; không loại các run lỗi hoặc partial khỏi báo cáo. |

Các fixtures dài tổng hợp chỉ kiểm token/state và phải ghi rõ synthetic; ví dụ pháp lý minh họa/evidence lấy nguồn thật. Scripted local tests không xác minh tính đầy đủ của bản ghi chú model hoặc chất lượng semantic; khi có yêu cầu inference riêng mới đánh giá các nội dung đó.

## 10. Phạm vi công việc hiện tại

Đã triển khai local nền cơ học/hàng đợi, BM25 cục bộ, multi-span và boundary/long-sentence continuation. Mặc định chế độ mới giữ nguyên câu/citation khi fit; câu quá dài đọc nối tiếp với bounded context, hoãn cục bộ thay vì dừng run chỉ vì thiếu nghĩa. Giữ token caps, source provenance, unresolved và phases. BM25 có mode ghi nhận; single/legacy giữ đối chứng và batch cap 3 ở giai đoạn đầu. Không bật tự động cho namespace lịch sử; không sửa snapshots/decisions đã seal.

Code, options, kết quả kiểm, hai mục skip do thiếu artifact lịch sử và microbenchmark nguồn thật được ghi ở [REPORT](../../reviews/cm4_survey_priority_20261201/REPORT.md), [validation](../../reviews/cm4_survey_priority_20261201/validation.json), [source audit](../../reviews/cm4_survey_priority_20261201/source_audit.json). Đã kiểm local với mạng bị cấm; chưa deploy/gọi inference, chưa đo giảm token toàn run, bỏ sót ngữ nghĩa hoặc F1. Reviewer độc lập hết usage trước nghiệm thu cuối; Main chạy bộ kiểm cuối. Phần không được duyệt tại mục 0 không được triển khai.
