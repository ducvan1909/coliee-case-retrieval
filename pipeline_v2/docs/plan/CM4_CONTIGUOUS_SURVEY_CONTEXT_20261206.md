# Kế hoạch context survey liền mạch theo paragraph

Ngày: 06/12/2026. Trạng thái: **PLAN_ONLY**. Theo yêu cầu hiện tại, chỉ ghi kế hoạch riêng; chưa triển khai runtime, thay cấu hình mặc định, deploy hoặc chạy inference.

## 1. Mục tiêu và giới hạn

Khi model xét một vùng trong query case, ưu tiên đưa paragraph chứa vùng đó một cách liền mạch để model đọc được phần giới thiệu, câu nối, quotation và citation trong cùng paragraph. Tránh packet chỉ giữ hai đầu nhưng mất phần giữa, hoặc ghép các primary xa nhau làm context của nhiều nhu cầu lẫn nhau.

Host dựa vào paragraph boundaries và source offsets đã có. Host **không biết chắc authority đang tìm**, không tự xác nhận attribution, không tự suy rằng các câu cùng paragraph thuộc một authority. Đưa nguyên paragraph chỉ bảo đảm văn bản liền mạch hơn, không chứng minh đã đủ context về ngữ nghĩa; antecedent hoặc citation có thể nằm ở paragraph khác.

Không thêm lượt model xác định authority, không thêm field giải thích hoặc reason dài. Model tiếp tục chọn proposition và viết `retrieval_query` trong lượt survey hiện có.

## 2. Hiện trạng đã kiểm

Các điểm triển khai liên quan:

- `context_manager_v2/engine.py::_query_leaf_payload`: đóng primary windows, bổ sung context rồi dựng packet/schema.
- `evidence_continuity.py::survey_prefix_spans`: khi primary bắt đầu giữa paragraph, giữ câu đầu và câu ngay trước/prefix; không mặc định giữ mọi câu nằm giữa.
- `source_gate.py`: có lựa chọn proposition refs, literal quote và `a_supports`; source query gồm proposition cùng supports được chọn, có kiểm budget.
- `shared_query_source_context.py`: giữ các query-case excerpts thực visible trong accepted writer request, rồi đưa vào assessment và final review. Với writer batch có nhiều vùng xa nhau, context của mỗi need có thể chứa cả những vùng đó.
- Cấu hình hiện hành có multi-span/sentence survey và token caps; chúng không bảo đảm packet chỉ gồm các vùng liền nhau.

Vì vậy, “trước chỉ đưa đúng đoạn model chọn” là mô tả không đúng: input hiện đã có context bổ sung. Vấn đề cần thử sửa là **tính liền mạch và phạm vi packet**, không phải thêm context từ con số không.

## 3. Hành vi đề xuất

| Thành phần | Hiện tại | Đề xuất trong kế hoạch này |
|---|---|---|
| Context đọc hiểu | Primary và một số mảnh context có thể rời nhau | Ưu tiên toàn paragraph chứa primary, nếu actual prompt vừa budget |
| Batch primary | Có thể gồm các vùng xa nhau | Các primary trong cùng paragraph; paragraph khác xử lý ở packet khác |
| Phần giữa các spans | Có thể không xuất hiện | Nếu dùng toàn paragraph làm context thì phần giữa hiện nguyên văn, đúng thứ tự |
| Chọn nhu cầu tìm | Model chọn proposition/ref/quote và query | Giữ cơ chế hiện có; không tự coi paragraph là một need |
| Source search query | Proposition + supports được chọn | Giữ nguyên contract; context thêm không tự động trở thành search query |
| Reviewer context | Writer-visible context được giữ | Giữ cùng bộ context writer đã thấy; cải thiện phạm vi ngay khi đóng writer packet |

Phiên bản đầu ưu tiên **một paragraph cho một vùng context**. Đây là ranh giới cơ học rõ, chưa tự mở rộng sang nhiều paragraph liền kề hoặc nối tới một citation xa. Nếu bằng chứng kiểm local cho thấy cần ngoại lệ, phải ghi lại trường hợp và đánh giá riêng; không âm thầm mở scope.

### Ví dụ paragraph [21]

Packet rời có thể gồm:

```text
[Giới thiệu Lagacé] … thiếu phần giữa … [Quote có “supra”]
```

Packet đề xuất, khi vừa budget:

```text
Context: [Giới thiệu Lagacé → giới thiệu Harrington → các đoạn quote/supra]
Primary: vùng đang chờ model đánh giá trong paragraph đó
```

Model vẫn quyết định tìm authority nào và chọn phạm vi phù hợp. Host không gộp Lagacé và Harrington thành một authority, không tự tạo thêm query.

### Ví dụ paragraph [18]

Đưa paragraph [18] liền mạch để “In Level…” và quotation bên trong cùng xuất hiện. Không mang thêm paragraph [25] chỉ vì vùng đó có priority cao hoặc còn chỗ trong batch.

### Hai spans xa nhau

Nếu model hoặc scheduler đang xét [18] và [25], không đưa toàn bộ [19]–[24] vào để “nối khoảng trống”. Chúng thành các packet context riêng. Không thực hiện phép lấy khoảng từ offset nhỏ nhất tới lớn nhất trên toàn batch.

## 4. Primary và context phải giữ hai vai trò khác nhau

1. **Primary** là vùng đang được đề nghị đánh giá trong lượt survey.
2. **Context** là nguyên văn bổ sung để hiểu primary; không tự đánh dấu đã assessed, tạo need, cấp permit hoặc kết luận không cần tìm.
3. Không tự biến mọi câu trong context thành proposition selectable. Chỉ những lựa chọn được cấp đúng theo source-gate contract mới được dùng; muốn xét phần chưa thuộc primary thì dùng navigation/read hiện có.
4. Không coi model đã đọc qua context là model đã quyết định search/no-search cho vùng đó. Coverage exposed và assessed tiếp tục tách biệt.
5. Phần context không tự được ghép vào source branch hoặc query rerank. Muốn đổi contract chọn source/query là công việc khác, chưa nằm trong kế hoạch này.

Điểm 5 là giới hạn thực tế: `a_supports=[]` vẫn có thể xảy ra; model có thể thấy đủ paragraph nhưng chọn một mảnh không đủ nhận diện authority. Kế hoạch này giảm mất/lẫn context do pipeline, **không giải quyết chắc chắn lỗi chọn nguồn hoặc suy luận của model**.

## 5. Budget và paragraph dài

- Giữ token caps hiện hành; tính trên actual projected prompt, instructions, schema và tokenizer đã pin, không chỉ đếm số byte context.
- Ưu tiên packet có primary và toàn paragraph. Không thêm primary ở paragraph khác để tận dụng chỗ trống.
- Context và primary chồng nhau phải được biểu diễn/dedup có provenance rõ, tránh gửi lặp cùng văn bản. Không làm đổi offsets hoặc mất khả năng phân biệt phần nào được assessed.
- Nếu toàn paragraph không vừa, dùng các cửa sổ **liền mạch** theo boundaries hiện có và đường đọc tiếp. Không ghép câu đầu với câu cuối rồi mô tả như paragraph đầy đủ.
- Ghi rõ phạm vi thực đã giao và phần chưa giao. Không coi câu bị cắt hoặc context chưa đủ là lỗi của model đã thấy đầy đủ evidence.
- Nếu không có packet source-bearing hợp lệ vừa budget, báo unfit/đi đường xử lý hiện có; không tăng trần hoặc âm thầm bỏ context để báo đạt.
- Kiểm fit cả writer và các review packets chịu ảnh hưởng: giữ writer context sang review có thể làm prompt downstream lớn hơn. Không âm thầm cắt context tại reviewer để giữ nguyên số token cũ.

Không hứa tiết kiệm: paragraph context có thể tăng token mỗi need, giảm mức đầy của batch và tăng số lượt survey; đồng thời có thể giảm đọc lại hoặc bớt nhu cầu bị chia mảnh. Phải đo tổng chi phí mới biết tác động.

## 6. Phạm vi code dự kiến khi được giao triển khai

| Khu vực | Trách nhiệm dự kiến |
|---|---|
| `engine.py`, survey packet/planner và helper context | Lấy paragraph chứa primary; đóng batch cùng paragraph; thử fit và fallback cửa sổ liền mạch |
| Projection/source-gate dispatch | Hiển thị context nguyên văn nhưng chỉ primary có quyền assessed phù hợp; giữ exposed/assessed riêng |
| Shared writer context | Giữ đúng context thực đã giao; xác minh review vẫn nhận được nguyên văn. Không tự chọn authority hoặc context “có liên quan” bằng suy đoán |
| Version/config binding | Nếu triển khai, policy mới phải có binding riêng để không đổi cách hiểu artifact cũ |
| Tests và offline review probes | Kiểm literal parity, primary/context roles, batch locality, token fit và downstream visibility |

Phải kiểm lại code và cấu hình thực tế trước triển khai vì các nhánh thử nghiệm khác có thể đã thay đổi. Không sửa current default hoặc artifact đã seal chỉ vì tài liệu này được tạo.

## 7. Trình tự kiểm và tiêu chí nghiệm thu

### Bước 1 — Tái hiện input hiện tại, không gọi model

- Dùng nguồn thật của query case `053591.txt`, các paragraph [18], [20], [21], [25], source hash và offsets từ audit.
- Chọn các packet đã biết mất phần nối hoặc chứa primary xa nhau; ghi before packet, primary/context spans, writer-visible text và review-visible text.
- Không bịa đoạn án, không dùng gold để host tự gán authority.

### Bước 2 — Biên dịch packet đề xuất offline

- So context cũ với paragraph context mới trên cùng primary.
- Khi vừa budget, text toàn paragraph phải hiện đúng thứ tự, khớp byte/source hash.
- Không xuất hiện paragraph xa không thuộc context packet; không nối khoảng trống giữa [18] và [25].
- Phần chỉ đọc không tạo assessment/need/permit, không làm coverage đã assessed tăng.
- Preview/fit không mutate ledger hoặc tạo receipt giả; context được giữ chỉ theo accepted request thực.
- Long-paragraph/UTF-8/boundary/overlap cases phải giữ đúng bytes và báo thiếu/unfit thật.
- Review packet không làm mất context writer đã thấy; không mở rộng selected citation target một cách tự động.

### Bước 3 — Đo chi phí trước khi chạy provider

Ghi token writer và reviewer, số primary mỗi packet, số packet survey dự kiến, context bytes/tokens, phần trùng được loại, số packet unfit và số bước đọc thêm dự kiến. Chưa thể suy số lượt model thực hoặc tiết kiệm từ phép biên dịch offline.

### Bước 4 — Thử hữu hạn nếu sau đó được giao

Codex chuẩn bị gói, AG/user chạy. Giữ cùng model, corpus, retrieval/reranker và cutoffs. Không đổi prompt quyết định/search policy khác cùng lúc để rồi quy lợi ích cho context.

Đo số needs, mức chia mảnh, attribution/support/grouping được model thực dùng, source/query fidelity, từng tầng gold coverage và quyết định cuối; báo cả lỗi/retry/unknown cùng token/request/latency. Không yêu cầu cứ ít needs hơn là tốt hơn, vì một paragraph có thể có nhiều authority thật.

Thử context đầy đủ trên các paragraph này là kiểm tính năng, không tự chứng minh kết quả tổng quát; cần báo riêng source ambiguity và lỗi suy luận khi context đã đủ. Không phát hành lệnh deploy/inference trong giai đoạn chỉ lập kế hoạch.

## 8. Những việc không đưa vào kế hoạch này

- Không sửa map/cây paragraph/chunks, source IDs/hash/offsets, corpus hoặc vector index.
- Không tự xác định outer/inner authority, suy nối “supra”, gộp needs theo chủ đề hoặc chọn gold bằng host.
- Không tự ghép toàn context vào source search query.
- Không ép `a_supports` thành field bắt buộc hay thêm lượt/field để model giải thích authority.
- Không thêm bộ kiểm citation bịa, đổi decision prompt, reranker, top-k, allowance hoặc cơ chế stop/autopark.
- Không tái cấu trúc toàn bộ shared-context contract hoặc sửa kết quả lịch sử.

Nếu cần các hạng mục trên, lập/duyệt phạm vi riêng; không xem chúng đã được chốt cùng đề xuất context này.

## 9. Tài liệu đối chiếu

- [Audit fresh 053591](../../reviews/cm4_paired_fresh_audit_20261206/REPORT.md): packet gaps, writer context và ranh giới suy luận/pipeline.
- [Các source needs thực tế](../../reviews/cm4_paired_fresh_audit_20261206/SOURCE_NEEDS.json).
- [Kế hoạch shared writer context](CM4_SHARED_QUERY_SOURCE_CONTEXT_20261205.md): giữ nguồn writer đã thấy sang reviewer; tài liệu mới này thay đổi cách đóng input đầu vào, chưa thay thế contract lịch sử.

Chốt của tài liệu: **thử đóng context cùng paragraph một cách liền mạch, giữ primary/assessment riêng, không để host giả định biết authority; trước mắt chỉ lập kế hoạch.**
