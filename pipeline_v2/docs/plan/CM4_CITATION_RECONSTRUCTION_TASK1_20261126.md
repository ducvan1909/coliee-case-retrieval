# CM4 — Khôi phục quan hệ viện dẫn cho COLIEE Task 1

Ngày: 26/11/2026. Trạng thái cập nhật sau khi người dùng giao triển khai: **runtime citation_v1 và bộ thử P0 đã triển khai/kiểm local; chưa chạy model thật theo phương án này**. [Report và giới hạn nghiệm thu](../../reviews/cm4_citation_contract_20261126/REPORT.md), [validation](../../reviews/cm4_citation_contract_20261126/validation.json), [lệnh AG](../../reviews/cm4_citation_contract_20261126/AG_RUN.md).

Bản gốc là đề xuất sau thảo luận với hai subagent. Nội dung nghiên cứu, số liệu và fingerprints lúc lập kế hoạch bên dưới giữ theo thời điểm đó. Phần triển khai hiện hành xem mục 19; không sửa snapshot lịch sử hoặc gold. Inference/deploy vẫn do người dùng hoặc AG thực hiện theo phân công hiện hành.

## 1. Phương án được đề xuất

**Tìm rộng để không bỏ sót; chốt theo quan hệ query case thực sự viện dẫn candidate case.** Không dùng mức độ liên quan làm tiêu chí chọn cuối. Không bắt phải tìm được citation rõ tên/số trước khi được retrieval.

Luồng đề xuất:

```text
Đọc query case, ghi vùng có thể có nguồn án hoặc cần tìm đầu mối
                         ↓
Retrieval rộng từ nguyên văn/ngữ cảnh/mệnh đề, giữ provenance
                         ↓
Đọc query case và candidate case; xác định phạm vi nguồn query case đang nhắm tới
                         ↓
Đóng packet theo giả thuyết nguồn đó và candidate case
                         ↓
Một lượt chốt: cites_B / cites_other / unresolved + refs + một câu reason
                         ↓
Lưu cạnh viện dẫn có phạm vi; hợp candidate case có cites_B thành prediction
```

Điều thay đổi hoàn toàn là **contract mục tiêu và nguồn tạo prediction**, không phải viết lại mọi công cụ tìm/đọc. Giữ retrieval tương đồng để tìm đầu mối, bỏ tương đồng khỏi đường chốt. Không thêm judge, không thêm ba bài giải thích identity, không chạy song song hai tiêu chí chọn trong cùng một run.

Hai điều kiện quan trọng:

1. `cites_B` và `cites_other` phải gắn với một nguồn được query case nhắm tới đã có phạm vi, không phải một câu pháp lý bất kỳ.
2. Nếu chưa xác định được nguồn/phạm vi đó, giữ `unresolved`; không cấm retrieval, không coi chưa tìm ra citation là bằng chứng query case không viện dẫn candidate case.

## 2. Căn cứ từ mục tiêu chính thức

Theo [COLIEE 2026 Task 1](https://coliee.org/COLIEE2026/tasks/task1), mục tiêu là tìm các noticed cases trong pool, trong đó noticed được định nghĩa qua việc query case viện dẫn quyết định đó; references trong query case bị che. Điều này ủng hộ việc đặt câu hỏi cuối là query case có viện dẫn candidate case không. Trang task không yêu cầu hệ thống phải có citation tên/số đầy đủ hoặc một span annotation chuẩn trước khi truy hồi.

[Evaluation chính thức](https://coliee.org/COLIEE2026/evaluation) dùng micro precision, recall và F1 trên các query. Vì vậy chỉ giảm false positive bằng cách trả phần lớn thành unresolved có thể làm recall và F1 giảm. Gold cấp case pair vẫn là đáp án benchmark; mô hình suy ra citation edge không thay thế gold.

[Task 2](https://coliee.org/COLIEE2026/tasks/task2) tìm đoạn entails một decision fragment khi đã có noticed case. Không đưa yêu cầu phải chứng minh candidate case entail quyết định của query case vào selector Task 1. Cũng không yêu cầu query case đồng tình hoặc áp dụng thành công candidate case để mới được chọn; attribution và cách nhắc candidate case được giữ để hiểu quan hệ, không thêm một điều kiện relevance ngoài task/gold.

Định nghĩa task là căn cứ chọn hướng; chưa chứng minh kiến trúc cụ thể này sẽ cho F1 cao hơn. Các lựa chọn về unit, grouping, packet và ba nhãn bên dưới là thiết kế đề xuất, cần kiểm bằng dữ liệu và model thật.

Các trang chính thức đã được đọc lại ngày 26/11/2026. Chế độ benchmark phải tự động; không sửa hệ thống sau khi đọc test query. Toàn bộ chẩn đoán hiện tại dùng training/discovery đã biết nhãn, không phải đánh giá mù.

## 3. Hiện tại đã có gì, còn sai ở đâu?

Không mô tả pipeline hiện tại thành một hệ thống chỉ hỏi hai án có liên quan. `prompt_profiles.py` hiện đã dặn query case phải dẫn/dựa vào chính candidate case, phân biệt similarity và cả hai cùng dẫn C; `identity_only` đã yêu cầu so nguồn query case với candidate case. `passage_review.py` đã có frozen identity packet, ba nhóm refs và ba nhãn identity.

Những khác biệt thực chất cần sửa:

| Thành phần | Checkout hiện tại | Hướng đề xuất |
|---|---|---|
| Nhiệm vụ survey/search | Source need khóa proposition/citation/support; một số need chỉ là mệnh đề hoặc rule | Discovery có thể rộng, nhưng claim viện dẫn được bind rõ vào nguồn query case đang nhắm tới trước final |
| Đối tượng final | `(search query/need, B)` + identity relation | `(source hypothesis revision của query case, candidate case)` + citation relation |
| Output | `identity_relation`, `bridge`, `reason`, ba nhóm refs | `citation_relation`, ba nhóm refs, **một** `reason`; bỏ bridge lặp |
| Chuyển thành assessment | Select → `supported`; negative → `similarity_only` trong `_case_assessment` | Citation edge là kết quả chính; negative không còn bị gọi chung là similarity |
| Prediction/evaluator | Có đường aggregate assessment; replay evaluator kiểm thêm union selected | Profile mới tính unique candidate case trực tiếp từ edge `cites_B`; evaluator dùng cùng reducer |
| Thiếu nguồn | Có nguy cơ bác vì header/citation thiếu hoặc need nhắm sai nguồn | Phân biệt discovery chưa bind, pending, unresolved và bằng chứng nguồn khác |
| Tính đúng | Protocol/ref/source checks đã có | Giữ checks; không coi chúng là semantic verification |

Giữ tên hàm nội bộ `conclude_candidate` ở bản đầu để giảm thay đổi cơ học không có nghĩa giữ bài toán cũ. Prompt, schema, record và aggregator của profile mới chỉ có citation contract. Các module shared của pipeline khác có thể giữ nguyên; profile mới không được fallback sang nhãn `supported/similarity_only` để chọn candidate case.

## 4. Bài học đã kiểm từ run thực tế

### 4.1. Retrieval và review đang hỏng ở các tầng khác nhau

Run `cache/cm4-dual-review-replay-021095-final-20261125` và [metrics frozen](../../reviews/cm4_dual_review_replay_20261125/eval-20261126-025224226-metrics.json):

| Tầng | Số đã quan sát | Ý nghĩa và giới hạn |
|---|---|---|
| Input | 58 permit, 290 need–candidate case pairs, 166 candidate case, 472 passage hits | Không được gọi 58 permit là 58 citation occurrences đã đúng |
| Hợp shortlist | 4/5 gold, recall 0,8; precision khoảng 0,0241; F1 khoảng 0,0468 | Một gold ngoài shortlist là lỗi trước bước final, final schema không cứu được |
| Review | 257 final pairs, 33 chưa final, 146 candidate case có raw exposure | Pair chưa final không phải model negative |
| Positive | 16 lượt select → 14 candidate case unique | Duplicates theo need khác nhau phải khử trùng cấp candidate case |
| Prediction | 14 candidate case, 0/5 gold | Review không giữ được gold nào trong prediction của case này; không suy mọi gold pair đã xét đúng source target |
| Usage review | 833 requests; 1.854.184 input / 86.120 output token; 0 retry, 0 unknown receipts | Survey/search/reranker lịch sử được báo riêng; không cộng nhầm vào requests review |

Đây là **một** case discovery đã lộ gold. Kết quả này đủ yêu cầu xem lại reader/decision và source need, không đủ chứng minh mọi model hoặc mọi query sẽ tốt hơn khi siết citation.

[Thử tổng hợp offline MAX/need-RRF](../../reviews/cm4_no_review_aggregation_20261125/REPORT.md) cho thấy cả năm gold có trong union scored pool, nhưng top5/permit union dual chỉ còn bốn và global MAX/RRF top20 chỉ giữ một gold. Án nhận nhiều phiếu do xuất hiện ở nhiều need có thể chỉ lặp quy tắc chung. Vì vậy không dùng max score hay số lần lặp trong need để thay citation judgment; cũng không bỏ broad retrieval vì nó đã tìm được các đầu mối.

### 4.2. Bộ ca chẩn đoán phải được dùng đúng cấp chứng cứ

[Bộ chẩn đoán](../../reviews/cm4_decision_diagnostic_20261126/README.md) có 38 hồ sơ: 16 select pairs, 17 cặp thuộc bốn gold shortlist, 5 negative controls Q58. Có 37 final decisions và một pending `Q39_087624`; 140 payload lịch sử và nguồn/hashes/offsets đã lưu.

| Ca | Bài học thiết kế | Không được suy quá mức |
|---|---|---|
| Q57 → 011064 | query case khác ID candidate case không phải lý do bác; phải so nguồn query case dẫn với candidate case | Bỏ reason sai không có nghĩa phải chọn candidate case cho đúng need đó |
| Q52 → 038636 | `[78]` query case về reply affidavit; candidate case quote `[78]` về cylinder heads/Atlantis Two | Số đoạn không là khóa identity |
| Q22 → 032817 | candidate case dẫn công thức từ nguồn FCA; câu trùng không định danh candidate case | Không biến mọi candidate case quote C thành negative |
| Q34/Q40 → 008851 | Có bridge nguyên văn mạnh với candidate case [3] | Strong text link hiện chưa phải binary human gold |
| Q39 → 008851 | query case nhắm para.7; candidate case chỉ [1]–[6], nội dung khác | Cùng candidate case ở Q34/Q40 không cho phép reuse positive vô điều kiện |
| Q39 → 050313; Q45 → 027999 | Cùng Hargrave/chủ đề/năm chưa phân biệt được các quyết định | Thiếu bridge không tự thành bằng chứng khác án |
| Q38 → 020605 | Reed/Walker/para.4 và lời trực tiếp là bridge cụ thể hơn topic | Cần giữ làm ca chống recall collapse sau adjudication |
| Q49 → 087624 | query case có thể dẫn candidate case [9], trong đó candidate case dẫn Cote cho ba tests | Cote là C không làm candidate case tự bị loại; giữ tranh luận nếu reporter chưa xác minh |
| Q07 → 028933 | Permit chỉ Rules 51/312 có thể không định vị nguồn án cần tìm | Gold cấp case không khiến permit này thành positive citation |
| Q39 → 087624 | Shortlist nhưng chưa raw exposed/chốt | Không chế tạo output/token hay gọi là not_select |

Năm Q58 là controls `not_select` theo need cụ thể, không chứng minh query case không dẫn những candidate case đó ở mọi chỗ. `Q58_003112` có metadata sai trong reason model (gán Ontario case); không coi toàn bộ reason cũ đúng chỉ vì kết quả bác có căn cứ.

### 4.3. Tối ưu host đã nghiệm thu không chứng minh chất lượng semantic

[Progress guard](../../reviews/cm4_progress_guard_20261126/REPORT.md) đã có 54/54 local tests, cache parity 3.451 events, 832/832 outcomes khớp trace và prediction giữ nguyên; guard snapshot đầu/giữa/cuối giảm thời gian offline. Phải giữ các invariant này khi thêm citation-edge projection. Không đổi threshold để model được phép bỏ unresolved, không ghi lại full query history mỗi action, không gọi tốc độ host là cải thiện F1.

## 5. Các lựa chọn đã phản biện

| Phương án | Ưu điểm | Rủi ro | Quyết định |
|---|---|---|---|
| Chỉ đổi tên ba nhãn final | Ít sửa, dễ query case / candidate case test | Current prompt đã citation-aware; có thể chỉ đổi cách gọi, source target và aggregation vẫn cũ | Chỉ dùng làm thí nghiệm final contract, không gọi là chuyển toàn luồng |
| Citation occurrence rõ trước mọi retrieval | Dễ truy vết và thu nhỏ bài toán | References bị che, supra/quote lồng; chặn tìm trước khi có đủ bằng chứng sẽ làm mất recall | Không chọn làm hard gate |
| Whole-case query case–candidate case binary từ đầu | Không bắt tách citation trước, output ngắn | Model dễ lấy topic/quote giống làm bằng chứng; một packet local không phủ cả query case; negative bị suy rộng | Không chọn làm quyết định thiếu phạm vi |
| Bắt viết phân tích query case identity/candidate case identity/quote chain dài | Audit thuận lợi | Output dài, vẫn có thể hợp lý hóa nhầm; tăng việc model | Không chọn bản đầu |
| Broad discovery → bind nguồn → compact citation decision | Giữ đầu mối cho recall, final có phạm vi và evidence, output gọn | Phải thiết kế binding/revision/resume và đánh giá phần chưa bind | **Đề xuất chính** |

“Tìm rộng” nói về bằng chứng tìm kiếm, không tạo một tiêu chí chọn relevance song song. `discovery_unbound` là trạng thái chưa đủ claim, không là loại positive.

## 6. Contract source hypothesis: tìm trước, khóa phạm vi trước khi chốt

### 6.1. Bốn thành phần phải phân biệt

- **Discovery lead:** vùng query case/ngữ cảnh/mệnh đề có ích để tìm nguồn; chưa cam kết nó là một citation đã xác định.
- **Source hypothesis:** mô hình xác định query case đang nhắm tới một quyết định ở một hoặc nhiều chỗ có quan hệ tham chiếu cụ thể. Có thể chưa biết tên/reporter.
- **Search job:** một truy vấn retrieval theo lead/hypothesis; không đồng nhất với một citation hoặc một kết luận. Có thể tái dùng kết quả khi input thật sự trùng.
- **Citation decision:** phán đoán cho một hypothesis revision và candidate case, kèm refs. Chỉ loại record này tạo edge positive.

Host lưu `hypothesis_id`, revision, query case case/source hash, target query case spans/refs, context/support spans, liên kết search jobs và `target_status=unbound|bound`. ID được cấp ngay từ scope proposal của discovery dù nguồn còn chưa rõ; trạng thái bound không đồng nghĩa đã biết candidate case là ai. IDs/hash do host tính từ binding ổn định; model không phải gõ lại hashes/offsets. Tên của án được dẫn có thể để chưa biết. Không dùng mô tả text do model viết làm định danh duy nhất.

### 6.2. Khi nào coi là đã bind?

Model chọn refs query case để chỉ một nguồn đang được nhắm tới; host kiểm chúng thuộc query case, có provenance, đúng revision và hiện được phép dùng. Host không tự suy một source target từ câu giống hay regex.

Có thể bind ngay trong bước chuẩn bị packet hiện có, bằng các query case refs đã chọn và khai báo scope/readiness của bước đó; không thêm bắt buộc một model call để mô tả hypothesis. Bước chuẩn bị packet ghi nhận model đang nhắm tới một nguồn logic, rồi host chuyển `target_status` sang bound sau khi kiểm refs/binding. Host không xác minh được semantic assertion chỉ bằng hash. Nếu query case refs đang chỉ nhiều nguồn khác nhau mà chưa phân biệt, đọc thêm hoặc giữ unbound và chốt unresolved. Không yêu cầu “biết chính xác tên quyết định” mới bind được.

Phiên bản đầu yêu cầu **một logical source target trong final packet cho cả positive và negative**; nhiều spans/occurrences được phép nếu model đã xác nhận cùng nguồn. Không có ngoại lệ “chọn candidate case vì khớp một nguồn nào đó trong packet nhiều nguồn chưa tách”. Packet unbound vẫn được chốt unresolved và dùng cùng `hypothesis_id`; không cần một loại ID hay response schema khác.

Một đoạn có thể dẫn nhiều quyết định cho cùng rule. Tách source targets khi evidence phân biệt được; khi chưa tách được thì giữ ambiguity. Không bắt chỉ một candidate case được chọn cho toàn đoạn, không coi chọn được một candidate case là đã giải quyết mọi nguồn trong đoạn.

### 6.3. Supra, lặp lại và nhóm

Giữ từng occurrence/span. `supra` có thể cần ref trước đó để biết đang trỏ ai; đưa các refs đó vào scope. Nhiều occurrence có thể là cùng source hypothesis nếu model xác nhận bằng chứng, nhưng giữ member provenance và revision.

Gom retrieval vì raw query trùng không tự gom citation decisions. Không gom chỉ vì cùng topic, reason, judge, parties hoặc quotation. Nhiều candidate case của cùng vụ án có thể là các quyết định khác nhau.

### 6.4. Nếu trong candidate case tìm được đầu mối tới chỗ khác của query case

Cho phép tìm/đọc query case rồi tạo hoặc bind hypothesis phù hợp với chỗ đó. Không ép candidate case phải được query case dẫn tại need gốc vốn chỉ là một rule chung. Mọi chuyển scope diễn ra trước final packet hoặc thành revision/hypothesis mới rõ ràng; không lén thay query case span trong kết luận cũ.

Đây là cách giữ broad discovery mà không chọn bằng similarity. Candidate do một câu chung tìm ra vẫn có thể được xác nhận qua một chỗ query case viện dẫn khác đã mở và bind.

## 7. Lượt chốt mới: một câu hỏi, một reason

Prompt đích, chưa là instructions đã triển khai:

> Determine whether the source targeted by the supplied query case reference context is this candidate case. Return cites_B only when that context refers to the candidate case itself; cites_other when evidence identifies a different decision for that target; otherwise unresolved. Similar wording is a retrieval clue, not proof. The candidate case quoting a third case does not exclude the candidate case if the query case actually references it. Missing identifiers are not contradictions. Use offered refs and one short reason.

Thông tin hypothesis/packet ID, revision, query case / candidate case case IDs do host giữ trong payload/binding, không bắt model viết lại. Lượt cuối vẫn là một lượt `conclude_candidate`; bỏ `identity_relation`, `bridge`, model-authored `decision` và `disposition` khỏi schema mới.

```json
{
  "action": "conclude_candidate",
  "args": {
    "citation_relation": "cites_B",
    "a_refs": ["<offered query case ref>"],
    "identity_refs": ["<offered candidate case identity ref>"],
    "b_refs": ["<offered candidate case content/context ref>"],
    "reason": "One short source-grounded explanation."
  }
}
```

Đây là ví dụ cấu trúc với placeholder, không phải nguyên văn án hay nhãn fixture thật. Dùng enum refs/aliases đang có. Bản đầu giữ reason 4–240 ký tự để hạn chế viết; refs có giới hạn theo packet/profile hiện hành, không buộc một ref duy nhất hoặc tự hạ caps đã chốt mà chưa đo.

Điều kiện role của **contract mới**:

- `cites_B` và `cites_other`: `a_refs` và `identity_refs` không rỗng, có evidence đã nhận ở đúng phía; `target_status=bound`.
- `b_refs` có thể là `[]` nếu chứng cứ nhận diện/citation đã đủ và không cần dùng đoạn doctrine/quotation của candidate case. Task 1 không bắt một đoạn candidate case entail query case hoặc quote khớp. Khi có claim về đoạn trùng/quote C, phải dùng candidate case content/context refs thích hợp.
- `unresolved`: có ít nhất một query case scope anchor thật; cho phép thiếu identity/content role để thể hiện khoảng trống. candidate case chưa mở/chưa có evidence review nào vẫn pending, không ép thành một final unresolved giả. Nếu candidate case đã mở nhưng opening bị che/identity chưa đủ, có thể chốt unresolved sau quy trình readiness/release có ghi lý do.
- Nới điều kiện cả ở entry/readiness của packet và final validation trong profile mới; không chỉ đổi schema cuối trong khi entry vẫn bắt đủ ba role không rỗng. Không duplicate một identity ref sang b_refs chỉ để lách điều kiện cũ.

Không yêu cầu thêm `other_source_name`, danh sách court/date/docket hoặc phân tích quotation thành các field bắt buộc. Khi cần, một reason ngắn nêu đúng dấu hiệu nối, phản chứng hoặc chỗ thiếu. Không cho một reason gồm “same rule” đứng thay evidence trong đánh giá semantic, nhưng host không dùng keyword heuristic để tự phán model đúng/sai.

### Bảng nghĩa và phạm vi

| Nhãn | Claim thật | Cập nhật prediction |
|---|---|---|
| `cites_B` | Nguồn query case đang nhắm tới ở scope này là candidate case | Thêm candidate case vào union positives |
| `cites_other` | Có chứng cứ nguồn đó là quyết định khác candidate case; không cần biết corpus ID của nguồn khác | Không thêm candidate case từ scope này; không xóa positive scope khác |
| `unresolved` | Thiếu bridge, thiếu context hoặc còn ambiguity; chưa đủ xác nhận cũng chưa đủ phản chứng | Không thêm candidate case; giữ lý do thiếu chứng cứ và việc chưa giải quyết |

Không có claim “query case không hề viện dẫn candidate case ở toàn văn” từ một negative packet. Không tạo edge query case→C chỉ vì model trả cites_other hoặc vì candidate case có dẫn C. query case → candidate case và candidate case→C không tự sinh query case→C; nếu query case có reference tới C cần evidence riêng trong query case. Embedded/nested citations của query case còn tranh luận theo rubric/gold thì giữ ghi chú, không auto-expand graph.

## 8. Evidence packet và các ranh giới model/host

Checkout đang có `evidence_packet.py` v1, `passage_review.py` v5, draft giữ refs theo vai trò, requested spans, readiness/missing_reason và union rows. Dùng lại cơ chế đó; **không viết một evidence manager mới** hoặc giả định bản lịch sử đã có chúng. Chỉ tồn tại code không chứng minh thay đổi evidence mới đã được model thật nghiệm thu.

Packet cần phục vụ các loại chứng cứ sau khi có nhu cầu, không bắt mọi loại đều hiện diện cho mọi nhãn:

1. query case reference context đủ để hiểu nguồn đang dẫn, kể cả attribution và supra ở vùng khác.
2. Chứng cứ tự nhận diện candidate case, không lấy header của C làm header candidate case.
3. candidate case passage/attribution context để hiểu câu trùng thuộc lời candidate case hay quotation C.

Đây là vai trò dữ liệu, không là ba đoạn trả lời bắt buộc. Missing reporter/docket không là lỗi schema nếu refs nguồn hợp lệ vẫn có; model có thể unresolved. candidate case identity có thể được chứng minh từ opening hoặc self-context trong body, không nhất thiết là header có reporter. Nếu chưa có đoạn nhận diện đủ, giữ role thiếu và unresolved theo contract mới; có thể lưu opening có thật làm evidence về giới hạn, không giả tạo marker identity đã xác minh hoặc lấy identity của C điền vào candidate case.

Host kiểm cặp query case / candidate case, hypothesis revision, packet version, ref role/delivery, hashes/UTF-8 offsets, duplicate refs, enum, schema và một final commit hợp lệ. Host không kiểm “đây chắc là án được dẫn” bằng so ID query case / candidate case, court name regex hay bắt mọi metadata khớp.

Nếu có cơ chế direct citation match của host ở code thực tế, phải inventory/pin và tắt cho thí nghiệm chỉ xét model này, hoặc đánh dấu thành một arm riêng có provenance; không trộn positive từ heuristic vào citation edge rồi báo là model quyết định. Đây là bước kiểm tra khi triển khai, không khẳng định mọi kế hoạch direct-match cũ đã được cài.

## 9. Trạng thái, prediction và resume

### 9.1. Record canonical mới

Một decision record chứa:

```text
contract_version, hypothesis_id/revision, target_status, A_source_hash,
candidate_id/B_source_hash, packet_id,
citation_relation, a_refs, identity_refs, b_refs, reason,
request_id, action_id, ledger_seq, final_status
```

Không đổi raw source hashes/offsets hay ref provenance. Model chỉ trả relation/refs/reason; host bổ sung binding đã kiểm, không bắt model quản lý ID dài.

### 9.2. Truth table lifecycle

| Tình huống | Trạng thái |
|---|---|
| Discovery chưa khóa nguồn query case | Hypothesis `target_status=unbound`, vẫn có thể tìm/đọc; chưa có model decision |
| candidate case chưa mở hoặc packet chưa chốt | `pending`, không phải negative |
| Output đủ, refs đúng, relation unresolved | Final model decision `unresolved` trên hypothesis unbound hoặc bound; giữ riêng target_status và lý do thiếu |
| Output cites_other, target bound, đúng protocol | Final decision cho scope đó; không kết luận query case–candidate case âm ở toàn án |
| Output cites_B, target bound, đúng protocol | Final positive edge; semantic accuracy vẫn do evaluation kiểm |
| Malformed/length/ref sai | Chưa có final hợp lệ; bounded repair theo receipt/lifecycle hiện hành |
| Unknown submitted request | Giữ unknown; poll/reconcile cùng call, không tự gửi lại |
| Crash sau commit | Resume thấy đúng một decision; không gọi lại hoặc cộng edge hai lần |
| STOP/quota/provider failure | Giữ positives đã có, báo partial/failure và pending/unresolved riêng |

`unresolved` là một phán đoán thật, khác với chưa có response. Nó không đóng nhu cầu nguồn theo nghĩa đã giải quyết thành công. Vẫn cho xử lý các candidate case/hypothesis khác; không lặp đọc vô hạn chỉ vì còn unresolved.

Giữ khóa kết luận của packet/revision hiện có. Có evidence mới sau final thì chỉ đi qua hành động reopen/revision rõ ràng trong một scope được cho phép, lưu supersession, không ghi đè lịch sử. Bản đầu không tự thêm vòng auto-rejudge; nếu chưa triển khai revision sau final thì báo unresolved và để thử nghiệm sau, thay vì ngầm mở lại.

### 9.3. Prediction

```text
prediction(query_case) = unique candidate_case có ít nhất một citation decision cites_B hợp lệ
                trong các hypothesis revisions đang hiệu lực của run
```

Q39 negative không xóa Q34/Q40 positive của cùng candidate case. Ngược lại một positive không tự đánh dấu mọi need khác về candidate case là đã giải quyết. Nếu một revision bị supersede qua action hợp lệ, reducer chỉ dùng decision đang hiệu lực và giữ audit record cũ; không dùng cả bản cũ/mới hai lần.

Profile mới có citation-edge reducer riêng được engine final và evaluator dùng thống nhất. Các fields `decision=select/not_select` có thể xuất như view tương thích cho UI/report, nhưng không vòng lại shared relevance selector làm nguồn quyết định. Nếu vẫn cần assessment mirror cho hạ tầng shared, gắn rõ là derived/non-authoritative và kiểm nó không thể thay prediction.

Run mới mang contract/profile version mới; loader từ chối trộn với namespace cũ. Giữ reader lịch sử để xem oldrecords. Không tự map same_decision→cites_B rồi gọi đó là model run mới.

## 10. Tối ưu host và kiểm nguồn phải giữ

- Không truy cập getter `state.catalog`/assessments nhiều lần trong loop; dùng collections một lần hoặc private projections đã kiểm.
- Runtime áp suffix events một lần; rebuild khi invalidation, không double-apply action hoặc cạnh viện dẫn.
- Progress guard đếm công việc thật; đổi reason/ref alias không thành thêm coverage. Final unresolved được ghi là quyết định đã thực hiện nhưng không thành resolved source.
- Trace thường xuyên delta/counters; full checkpoint ở startup/resume/định kỳ/cuối run, giữ prefix hash/seq/request/action/evidence refs.
- Bổ sung citation counters vào projection, không reserialize mọi query/conclusion mỗi action.
- Replay profile cũ vẫn khớp outcomes/prediction lịch sử. Profile mới so uninterrupted/resume và reducer oracle; không yêu cầu bytes old/new bằng nhau vì schema/semantics đã đổi có chủ ý.

## 11. Kiểm token và schema trước provider

37 historical final replies có output min/median/max **155/205/288 token**; cap cũ 1.024. Trong 37 packet này tối đa mỗi role là ba refs; **đây không phải cap checkout hiện hành**. Evidence manager mới cho phép tám refs/role, 16 unique refs; phải đo cả packet thực tế và biên có nhiều refs.

Preflight bắt buộc:

1. Pin model/revision/tokenizer/template/backend/sampling/output cap đang thực dùng; không copy function ID lịch sử sang profile khác mà chưa kiểm.
2. Freeze/render chính payload/schema/instructions sẽ gửi; đếm input bằng tokenizer pin và kiểm total context allowance.
3. Đo output mẫu cả ba nhãn, reason biên, nhiều refs và alias decode; sample schema fit chỉ là lower-level feasibility.
4. Kiểm required/additionalProperties/enum/ref role/dedup/version/pair/revision và frozen send-body parity.
5. Không tự cắt evidence để input vừa, không tự tăng cap/sửa prompt giữa experiment. Nếu unfit, ghi đúng unfit và thiết kế/prepare revision mới.
6. Finish_reason length hoặc JSON cụt không tạo decision; full raw reply/usage/receipt lưu cả lỗi. Syntax-complete nhưng source refs sai cũng không commit.

Giữ cap hiện hành ở arm đầu nếu preflight đạt. Bỏ bridge lặp có thể giảm output, nhưng phải đo thực tế cả lỗi/retry. Không đặt trước lời hứa tiết kiệm token hoặc accuracy.

## 12. Thí nghiệm phải tách contract, evidence và toàn pipeline

### 12.1. P0 — Chỉ đổi câu hỏi/schema ở lượt chốt

Input là đúng **37 frozen final packets** trong diagnostic, không thêm offline source context vào model payload. 38th pending case không có final payload thật nên không bịa packet; giữ để thử online.

Hai arm cùng evidence bytes/roles:

- query case: contract identity hiện hữu đã pin, sinh lại với model/backend pin hiện tại.
- candidate case: contract citation gọn mới, cùng model/backend/cap/settings.

Nếu historical full instructions khác current contract, khai báo rõ baseline là historical frozen-contract replay hay current contract, không tráo hai tên. Old responses đã lưu chỉ là reference mô tả; so oldresponse với newresponse khác deployment không chứng minh causal improvement.

Kế hoạch cơ sở có **37 × 2 = 74 initial submissions** để có 37 cặp quyết định; failures/repair cũng tiêu budget và phải báo trong tổng attempts, không nằm ngoài cap chi phí. Khóa tổng budget cùng repair/stop policy trước khi AG chạy. Trước đó smoke 6–8 packet đại diện, counterbalance thứ tự query case / candidate case; nếu smoke được freeze theo đúng protocol cuối thì có thể nằm trong 74, không tự trả phí chạy lại. Đây là ước lượng thiết kế, không phải authorization gọi provider.

P0 là **response probe riêng**, lưu output trong namespace experiment, chưa publish cạnh vào production citation reducer. query case refs và permit lịch sử chỉ xác định phạm vi câu hỏi của probe, không tự được chứng nhận thành một target bound đúng của runtime mới. Adjudication trước run đánh dấu packet có đủ một logical source target hay chưa; ghi chú đó không cấp model. Packet chỉ chứa rule fragment và không đủ định vị nguồn vẫn được phép trả unresolved; không tự coi đó là lỗi model hoặc ép nó thành positive để đạt recall. Các raw nhãn positive/negative trên packet chưa đủ scope được báo riêng, không tự biến thành canonical edge hợp lệ. Việc chuyển unbound→bound qua lựa chọn evidence/readiness thật được thử ở P1/P2.

Điểm đo: completion/truncation/invalid refs/label, changed decisions, lỗi query case-vs-candidate case, lẫn candidate case/C, thiếu metadata bị gọi contradiction; output tokens/latency cả attempt lỗi. P0 không kiểm survey mới hoặc retrieval recall.

### 12.2. P1 — Kiểm đóng góp của evidence mới, khi có lý do

Nếu P0 cho thấy packet lịch sử thiếu query case citation context/candidate case identity/attribution, dùng cơ chế evidence packet hiện tại dựng một bộ mới từ nguồn gốc, có hash/offset/read receipts. Đóng băng rồi mới chốt; giữ cả old/new payload và lý do thay đổi.

Tối thiểu so old/new evidence dưới cùng citation contract để đo phần bổ sung evidence. Nếu cần kết luận cả interaction contract×evidence, chạy đủ 2×2; **không bắt buộc nhân bốn số call ngay từ đầu**. Không so một arm vừa đổi evidence vừa đổi schema rồi quy tất cả cải thiện cho output mới.

Các packet bổ sung nhờ biết gold thuộc oracle diagnostic, không là evidence runtime tự tìm được. Muốn đánh giá source selection của host/model, phải để runtime tự chọn/đọc; báo riêng được yêu cầu/đã giao/được dùng.

### 12.3. P2 — Review trên cùng frozen candidate pool

Dùng 58 old needs/290 pairs/166B làm input discovery được reuse, **không relabel chúng thành 58 citations đã bind đúng**. Runtime có thể bind lại source scope bằng refs query case hiện có/đọc thêm, rồi chốt citation. Giữ shortlist/top5/pool/scored hits cho phép đo này; không rerun retrieval/reranker âm thầm.

Theo dõi mỗi candidate case được retrieval, mở, có evidence đủ, có decision, được chọn. 33 pending cũ không bị giả làm negative. Nếu cả bốn gold đã có shortlist vẫn rơi vì bind sai/không đọc/unresolved, báo đúng điểm rơi. `073900` ngoài shortlist vẫn là false negative ở metric case-level, không bỏ khỏi denominator.

P2 đo review và lifecycle trong pool cố định; chưa chứng minh generation source needs mới đúng hoặc xử lý được unseen query.

### 12.4. P3 — Pipeline mới trên nhiều training queries đã khóa trước

Đề xuất pilot khoảng 10 query train/dev, chọn IDs bằng quy tắc reproducible trước khi mở kết quả: split theo query, kiểm duplicate/linked case exposure, manifest IDs/source hashes/code/settings/candidate universe. Số query cuối và ngân sách do người dùng/AG chốt trước run. Không tự hứa 10 query đủ chứng minh superiority.

`021095` và mọi dossier/gold đã xem thuộc development/exposed, không holdout. Nếu không còn tập chưa bị dùng trong thiết kế, nói rõ không có holdout sạch thay vì đổi tên dev thành holdout. Không đọc test query để sửa hệ thống.

Để so chất lượng toàn pipeline, cần **hai arm baseline hiện hành và pipeline citation mới trên cùng query IDs**, cùng raw sources/candidate universe, model/chunk/reranker/sampling và budget policy đã khai báo. Pin baseline trước triển khai (code hoặc worktree/namespace độc lập), không dùng kết quả case khác hay deployment khác làm paired baseline. Chạy survey/discovery/retrieval/review/final cho hai arm; cơ chế nguồn/citation là treatment, search texts/needs phát sinh khác nhau là kết quả cần đo. Đếm cả chi phí hai arm và mọi failure. Không đổi runtime source của arm đang chạy.

Nếu budget chỉ cho chạy arm mới, P3 chỉ là **absolute pilot**, chưa được nói tốt hơn baseline hoặc chọn winner. Kết quả P0/P2 không thay thế phép so toàn pipeline vì không đo lại discovery/retrieval recall. Chỉ thay contract nguồn/citation; các ablation retrieval K/RRF/query strategy khác thực hiện sau, protocol khác; không tune theo vị trí gold của case vừa xem.

Kết quả chính: micro P/R/F1 cấp `(A,B)` trên toàn denominator, kể cả missing retrieval và partial runs. Báo thêm per-query và paired changes để biết một case có đang che mất regression trên case khác. Không lấy trung bình F1 từng permit thay metric chính thức.

## 13. Nhãn kiểm thử semantic: chưa có gold thì không giả có

Gold query case → candidate case cấp case không xác nhận citation occurrence, attribution hoặc paragraph mapping. Non-gold candidate case cũng không tự cung cấp một proof local rằng query case không dẫn candidate case. Các strong-link và disputed cases trong annotation giữ `null` tới khi adjudicate từ nguồn.

Trước khi xem new outputs, đóng băng một bảng kiểm chứng riêng:

- Positive đáng tin: query case reference/context xác định candidate case, candidate case identity/context đủ phân biệt, byte spans/hashes; ghi evidence có nằm trong packet model không. Gold cấp case dùng kiểm benchmark, không thay chứng minh occurrence.
- Negative đáng tin: evidence nguồn query case đang nhắm tới khác candidate case, chẳng hạn Q52; hoặc fiveQ58 controls theo đúng source scope. Giữ metadata errors trong oldreason riêng.
- Unresolved/disputed: thiếu reporter/quote-chain ambiguity; không ép binary expected label.

Adjudication độc lập có thể dùng người review nguồn trước experiment. Không thêm model judge trong runtime; model self-confidence/self-agreement không thành human gold. Nếu không có positive controls đủ tin cậy, chỉ chốt protocol và ghi chưa đủ semantic acceptance, không báo “bác đúng hết” như thành công.

## 14. Điều kiện qua từng gate và dừng thử

| Gate | Điều kiện | Không được gọi PASS từ |
|---|---|---|
| G0 Contract | Scope/ba nhãn/prediction/partial/version đã rõ; inventory oldpaths | Đổi tên fields đơn thuần |
| G1 Local | Ref/source/version validation, union reducer, pending/unresolved/negative khác nhau, replay/resume/idempotency | Mock model trả đúng labels |
| G2 Token | Exact input fit và sample outputs đủ schema; real send parity | Token ước tính theo ký tự |
| G3 Smoke thật | Mọi attempt có receipt; không commit truncated/invalid; packet và usage audit được | Chỉ một output đẹp |
| G4 Semantic diagnostic | Không sinh positive ở controls negative đã adjudicate; không mất positive controls đủ tin cậy; disputed vẫn separate | Fewer selects hoặc high abstention |
| G5 Multi-query | Case-level micro metrics, coverage/loss funnel, chi phí/partial trên tập pin; có paired baseline cùng query khi kết luận superiority | Một case gold-exposed tốt lên, hoặc chỉ arm mới không comparator |

Các điều kiện G4 là go/no-go conservative cho diagnostic nhỏ, không là lời hứa mô hình sẽ đạt zero error trên tập mới. Một thất bại thật phải được ghi và quyết định sửa phiên bản sau, không loại ca khỏi bảng.

Stop P0 smoke khi truncation/schema failure lặp hoặc evidence packet không dùng được để kiểm mục tiêu; giữ receipts, không dùng cap/prompt mới trong cùng arm. Provider/quota/GPU blocker không là semantic failure; vẫn phải tính chi phí đã tiêu và không resend unknown. Nếu schema hoàn chỉnh nhưng model vẫn dùng query case!=candidate case, quote trùng hoặc cùng judge làm proof, ghi thất bại semantic; không chữa bằng chồng thêm reasoning fields vô hạn.

Sau kết quả multi-query, lựa chọn đưa vào run chính phải dựa F1 và tradeoff precision/recall có evidence. Không đặt một ngưỡng cải thiện tùy ý sau khi đã thấy kết quả; khóa tiêu chí ra quyết định trước run. Nếu chỉ dễ audit hơn mà F1 không tốt hơn hoặc chưa đủ mẫu, ghi đúng giới hạn đó.

## 15. Metrics và cách quy lỗi

Các số phải báo tách:

1. Candidate recall: gold có trong pool/scored/shortlist.
2. Reading coverage: candidate case có raw exposure; context cần thiết có được giao không.
3. Source binding: có định vị đúng source target của query case hay vẫn discovery_unbound.
4. Decision coverage: pending/unresolved/cites_other/cites_B, không gộp ba loại đầu thành cùng model negative.
5. Selection: unique positives, precision/recall/F1 theo gold cấp case.
6. Semantic diagnostics: lỗi attribution/identity/quote chain/số đoạn/missing metadata, adjudicated vs disputed.
7. Chi phí: survey/search/rerank/review riêng; logical/physical calls, input/output/latency, lỗi/retry/unknown, host phase timings.

`unresolved` không vào prediction nên vẫn có thể làm gold case thành false negative. Báo gold thất thoát vì abstention riêng; không loại khỏi mẫu để precision nhìn tốt hơn. Một gold candidate case có nhiều scope âm nhưng một scope positive vẫn là case-level TP; đừng tính mỗi need thành một FN cấp case.

Tối thiểu bảng loss funnel cho mỗi gold miss: outside pool, cut at shortlist, not read, wrong/unbound query case target, insufficient evidence, wrong decision, commit/protocol failure. Nếu không biết nguyên nhân thì ghi unknown, không suy từ reason model bị cắt hoặc suy gold tức là đã có đủ evidence.

## 16. Phạm vi file và trình tự triển khai đề xuất

| Bước | File/module chính | Đầu ra nghiệm thu |
|---|---|---|
| Inventory/pin | settings, code binding, current evidence_packet và reader lịch sử | Snapshot/hash + bảng old/new route; không sửa bản cũ |
| Contract cuối | `passage_review.py`, `prompt_profiles.py`, full instructions trong `live.py`, model view/catalog nếu cần | Schema compact mới, refs đúng vai trò, không oldlabel/bridge ở newprofile |
| Binding nguồn | `source_gate.py`, `engine.py`, `evidence_packet.py` | Discovery và hypothesis tách biệt, bind ở existing reviewstep, revisions/supra/multi-source rõ |
| Lưu/aggregate | `engine.py`, `query_review.py`, `runtime_snapshot.py` | Citation-edge reducer là authority; prediction union đúng; performance/resume |
| Replay/evaluate | `cm4_review_replay` adapter/live/evaluate và shared uncapped evaluator khi thực dùng | Same reducer, oldrunreader giữ, 37pair/P2 fixtures, no hidden legacyfallback |
| Test/preflight | Tests schema/view/packet/engine/runtime/evaluator, runner experiment mới | G1/G2, lệnh AG chạy, fresh namespace binding |

Nếu một file shared không cần sửa, giữ nguyên; bảng là scope khảo sát, không yêu cầu chạm hết. Không tự đổi embedding/reranker/chunk/querytopK/hostdeadline. Không thêm index/direct source heuristic trong cùng thay đổi.

Theo AGENTS: Main khóa contract/acceptance; implementer sở hữu production files; tester_advanced kiểm độc lập logic/source binding/state/retrieval và test code cuối. Không để hai agent cùng sửa một file. Nếu chia implementation, chia theo các bước phụ thuộc, không chạy song song engine/schema/state đang dùng cùng contract chưa chốt.

Các mốc bàn giao:

- D1: contract/schema/state truth table + source snapshot pin, local-only.
- D2: implementation và local/regression/token receipts; report không ghi semantic PASS.
- D3: namespace/lệnh AG cho smoke/P0, manifest experiment và cost accounting.
- D4: report model thật từng case/arm, failures và điều kiện sang P1/P2.
- D5: multi-query train/dev report cùng gold/exposure manifest, quyết định đưa vào run chính hoặc giữ experimental.

## 17. Các quyết định rút ra từ trao đổi subagent

Hai subagent `tester_advanced` được yêu cầu phản biện read-only, một nhánh kiến trúc và một nhánh empirical/evaluation. Không dùng chúng như hai model judges cho candidate; đây chỉ là review thiết kế.

| Vấn đề thảo luận | Phản biện | Quyết định của Main |
|---|---|---|
| Có phải đổi từ relevance sang citation hoàn toàn mới? | Current CORE/identity prompt đã citation-aware | Nói rõ đổi source lifecycle/record/aggregator; không phóng đại đổi nhãn |
| Bắt citation rõ trước retrieval? | Redaction làm mất recall; Q07 need chỉ rules | Giữ broad discovery, bind khi có evidence trước final |
| Whole-case negative từ local packet? | Q39 âm không phủ cả query case; các occurrence khác vẫn có thể dẫn candidate case | Negative chỉ cho target scope; không xóa cạnh dương khác |
| candidate case quote C | Có thể query case dẫn candidate case truyền quotation C; Q49 cần phân biệt | Không veto theo quote; source relationship model xét |
| Đổi schema và thêm evidence một lúc? | Historical packet khác current evidence_packet v1 | P0 same evidence; P1 evidence ablation riêng, không bắt 2×2 tốn phí ngay |
| 16 select/17 gold pairs có là nhãn mới? | Gold cấp case, 38 diagnostics còn disputed; một pending | Chỉ adjudicated controls làm gate, không ép binary các ca còn tranh luận |
| Final mới không còn relevance selector? | `_case_assessment` và evaluator vẫn phụ thuộc assessment path | Thêm citation reducer authority; sharedlegacychỉ dùng đọc/khácprofile, không fallback |
| Một case cải thiện đủ chọn phương án? | Single case đã lộ gold, highabstention có thể hại recall | G5 nhiều query pin trước, microF1 và loss funnel, không tuyên bố winner sớm |
| Chưa bind thì final unresolved lưu ở đâu? | Nếu ID chỉ có sau bound sẽ mất dấu discovery thiếu nguồn | Cấp hypothesis ID từ scope proposal; host giữ target_status; chỉ bound mới được positive/cites_other |
| Multi-query mới tốt lên so với gì? | Chỉ arm mới chưa chứng minh cải thiện toàn pipeline | Hai arm cùng query/corpus/settings; thiếu budget comparator thì chỉ absolute pilot |
| Bắt đoạn candidate case khớp doctrine mới được chọn? | Task 1 có thể xác minh citation/identity mà không cần đoạn entailment | b_refs được rỗng theo contract; nới cả packet entry, bỏ phụ thuộc assessment cũ |

Main giữ phương án có ít output và ít call bổ sung nhất nhưng phải thay đúng nguồn tạo prediction. Nếu thử thật cho thấy contract mới không cải thiện semantic, không tự quay về relevance để báo thành công; lưu kết quả và quyết định bước tiếp theo từ evidence.

Review cuối sau khi sửa draft: cả hai subagent đã đọc lại phần phụ trách và không còn nêu blocker thiết kế trong phạm vi kiến trúc/contract và empirical/evaluation. Các điểm họ yêu cầu sửa (unbound ID, single target, role candidate case có thể rỗng, P0 không publish edge, paired whole-pipeline baseline và tổng budget failures) đã được đưa vào bản này. Đây là chấp nhận **đề xuất để triển khai/thử nghiệm**, không phải G1–G5 đã đạt, không xác nhận code mới hoặc F1 tốt hơn.

Kiểm tài liệu local: 13 liên kết tương đối tồn tại; JSON ví dụ parse được; bảy source fingerprints trong bảng dưới vẫn khớp checkout tại lúc chốt. Chỉ thêm proposal này và link vào index kế hoạch. Không chạy tests production hoặc provider trong lần viết kế hoạch này vì không sửa runtime.

## 18. Nguồn, snapshot và mức tin cậy

### Nguồn chính thức

- [COLIEE 2026 Task 1](https://coliee.org/COLIEE2026/tasks/task1): mục tiêu referenced/notice và redaction, automation.
- [COLIEE 2026 Evaluation](https://coliee.org/COLIEE2026/evaluation): micro precision/recall/F1.
- [COLIEE 2026 Task 2](https://coliee.org/COLIEE2026/tasks/task2): paragraph entailment để phân biệt phạm vi.

### Evidence local đã đọc

- [Diagnostic index](../../reviews/cm4_decision_diagnostic_20261126/index.json), [annotations](../../reviews/cm4_decision_diagnostic_20261126/evaluation/annotations.json), [validation](../../reviews/cm4_decision_diagnostic_20261126/final_validation.json). Hash/offset chính xác nằm trong từng case; annotation vẫn có uncertainty.
- [Review run metrics](../../reviews/cm4_dual_review_replay_20261125/eval-20261126-025224226-metrics.json), [no-review reason/dual](../../reviews/cm4_no_review_20261125/REASON_DUAL_REPORT.md), [offline aggregation/FP audit](../../reviews/cm4_no_review_aggregation_20261125/REPORT.md). Report trước inference là lịch sử, kết quả metrics/freeze mới dùng cho con số run.
- [Host progress guard acceptance](../../reviews/cm4_progress_guard_20261126/validation.json).
- [Rubric noticed nghiên cứu](../research/NOTICED_CASE_CRITERIA.md): nguồn tham khảo nội bộ trên ít query, không thay official task/gold.
- [Evidence retention/readiness/fit plan](CM4_EVIDENCE_PACKET_RETENTION_READINESS_FIT_20261126.md): kế hoạch liên quan; inspect current code trước triển khai vì trạng thái tài liệu/index có thể chậm hơn checkout.

Fingerprint snapshot đọc khi lập kế hoạch (SHA-256; không tự cấp quyền resume artifact nào):

| File | SHA-256 |
|---|---|
| `passage_review.py` | `b673c7d587d32055fddcbe7c969695080008e7c1c41adb0d806ccff4fcd2a262` |
| `evidence_packet.py` | `bd417cdc8847da78ee62fc373b6584a51e0ec6ea63cb92db3d800729e546b496` |
| `prompt_profiles.py` | `f1c53d75a9d7674d173eeb084c918e59da428e101b9c9b926ac4bfd88530075b` |
| `engine.py` | `dfdc52f68200b94f1d9ff8d8dabe472e37dc981d8dcac7bb9a534f101fa26f2a` |
| `source_gate.py` | `fa2cd5e32f33fc9eae8b4de0b2e0adb1576552525c71675369f2e1eecfb41b89` |
| `query_review.py` | `54ffcd0d0fe3237aa2ef76f7651948814502b2238d18973464fcd301665600ef` |
| `runtime_snapshot.py` | `89fd60987476e5a4774fb4e7475117910aa6b005106a3a2c3e8c74e1d47a023f` |
| Diagnostic `index.json` | `2461f5064582985451cc9bf5e6971fe4c702d673c08c1f5ffd4d53a6adf2eb37` |
| Review metrics JSON | `32a986f81f487131de7d68a8407ae34f9f513d08883b654bcb5dc9486e204333` |

Source có thay đổi sau thời điểm đọc thì pin mới trước triển khai/test, không sửa hashes này để làm lịch sử trông đồng nhất. Không ghi credentials hoặc `.env` vào proposal/artifacts.

## 19. Checkpoint triển khai local — 26/11/2026

Đã thay mục tiêu final/record/reducer bằng `citation_v1`, giữ phases và lượt `request_identity_check` hiện có, không thêm judge. Khóa source hypothesis từ query case refs + source hash/byte spans và assertion bound/unbound; final chỉ `citation_relation`, ba nhóm refs và một reason. Prediction hợp unique candidate case từ `cites_B`; shared legacy vẫn dành cho caller khác, không fallback trong run citation mới.

Các điều chỉnh triển khai so với phác thảo:

- Giữ direct negative một lượt ở review hiện có để không thêm call bắt buộc: `cites_other` là assertion bound target; `unresolved` là unbound proposal. Cùng validation received refs/readiness và local source scope; positive vẫn qua frozen packet hiện có.
- Điều hướng query case ở xa dùng thêm target/page handles trong chính `read_query_citation_context`, 12 preview vùng mỗi trang. Page preview không giả raw delivery.
- candidate case identity/rule roles có thể rỗng khi thiếu chứng cứ; final chỉ được unresolved nếu chưa bound hoặc không có candidate case identity refs. `b_refs` không bắt buộc cho positive khi không cần đối chiếu nội dung.
- Bản đầu khóa final theo `(query,B)`, không có auto-rejudge/supersession. Cạnh khác ở target/need khác vẫn được hợp; negative không phủ toàn query case.

**145/145 local PASS**, gồm 4 native integration trên citation schema; replay read-only 3.451 event/832 guard outcomes giữ state, usage, prediction và queries lịch sử. Tokenizer/template thật kiểm fit, nhưng remote structured decoder compile và model completion chưa chạy. P0 đã prepare 37 completed decisions × 2 arm = 74 initial submissions trên cùng historical evidence, 0 provider calls; không publish canonical edge. Native shortlist preflight 58 permit/290 pairs, input đầu 1.976 token, 0 provider requests.

G0/G1 và phần local của G2 có evidence trong report. **Send parity/G3/G4/G5 chưa đạt** vì chưa inference/semantic/multi-query. Tester độc lập không hoàn tất do model usage limit; Main chốt code và local checks, không tuyên bố independent review cuối PASS. Không commit/push/deploy; AG prepare namespace mới nếu code/pin đổi, không resume seal cũ.

Cập nhật blocker P0: AG phát hiện default loader dùng sai `Function.from_id`/kiểu remote trước khi gửi request. Đã sửa resolve Qwen class instance, kiểm method ID theo plan; 9/9 test P0 PASS gồm ba ca mới qua `transport=None` với SDK stub. [Report](../../reviews/cm4_citation_probe_loader_20261126/REPORT.md). Namespace mới `cache/cm4-citation-p0-loaderfix-20261126` giữ nguyên 74 payload/schema/spec, 0 provider calls; namespace cũ giữ hash và không resume bằng code mới. Native binding không đổi. Checkpoint 145 tests trước đó không kiểm được default loader; G3/G4/G5 vẫn chưa chạy.

## 20. Kết quả P0 v1 và thử prompt v2 — 26/11/2026

AG hoàn tất 74/74 requests v1/legacy với schema/decoder/ref/token/runtime pin PASS. Cost thật 158.226 input + 14.641 output token; provider latency 1.464.312,23 ms. Distribution v1 có 24 cites_B/11 cites_other/2 unresolved, legacy 10 same/11 different/16 insufficient. Không gọi sự tăng positive này là false-positive metric: chỉ 5 Q58 đã adjudicate binary negative (đều đạt), 32 case còn lại vẫn null. Có factual/attribution errors kiểm được trên excerpts Q52/Q47/Q19/Q22, nên giữ native chưa chạy và positive semantic acceptance chưa đủ. Prompt causality chưa được chứng minh từ một lượt coupled treatment.

[P0 v2 report/validation](../../reviews/cm4_citation_v2_20261126/REPORT.md) thêm prompt-only `citation_v2` để kiểm positive evidence burden và attribution, giữ schema năm fields/cap/model/source payload. Đây là prompt version, **chưa đổi `decision_contract='citation_v1'` hoặc native registry**. 37 calls mới, comparator 74 responses đã khóa được reuse thay vì generate lại. Schema và full non-prompt payload khớp 37/37, native code/evidence/host binding không đổi; 15/15 local PASS và independent review không còn confirmed blocker. Namespace `cache/cm4-citation-p0-v2-20261126`, 0 new provider calls tại lúc bàn giao.

AG thực hiện [lệnh mới](../../reviews/cm4_citation_v2_20261126/AG_RUN.md), báo negative controls, disputed/strong links và actual reason/ref fidelity riêng; ít selects hơn không đủ qua gate. G3 của arm v1 đã có evidence; G3 v2/G4 positive acceptance/G5 vẫn pending. Chưa promote v2 sang native hay so F1; giữ các số liệu/checkpoint trước theo lịch sử.

## 21. P1 evidence sau khi P0 v2 complete — 26/11/2026

P0 v2 đã complete37/37 (94.357input/6.348output, protocolPASS) nhưng còn inference/unsupportedidentityclaims, nên chưa native. Theo lệnh tiếp tục, triển khai [P1 evidence ablation](CM4_CITATION_P1_EVIDENCE_20261126.md) trong package riêng, giữ promptv2 và outputfields/model/caps; không thêm promptv3/judge hoặc sửa nativevalidator. Schema enumrefs thay theo evidence, cấu trúc giữ nguyên.

**29/29 local PASS**, independent review không còn blocker host/protocol. Namespace `cache/cm4-citation-p1-context-20261126` có37jobs/0calls;222newexcerpts, input3.342–6.680/tổng179.480, outputmẫu178–371;781referencefiles/24rawsourcespin và oldnamespaces/nativebindingkhôngđổi. [Report](../../reviews/cm4_citation_p1_20261126/REPORT.md), [lệnh AG](../../reviews/cm4_citation_p1_20261126/AG_RUN.md). Native290pairs/P1model/semantic/F1 cònpending; P1offlinekhôngchứngminhruntime tự chọnđúngevidence.

## 22. P1 complete và chốt giới hạn — 26/11/2026

AG hoàn tất37physicalcalls,36strict+1offlineformatrecovery (parentinvalidkhôngsửa),179.480input/9.594output; continuationkhôngresend10parent. [Auditfinal37](../../reviews/cm4_citation_p1_results_20261126/REPORT.md) kiểmprotocol/source/cost vàreview37case, giữ32binarynull. Labels19cites_B/16other/2unresolved;5Q58not_selectgiữ. Cầnphânbiệtdiagnosticlabels/groundingvớiF1/gold.

NgữcảnhmớigiúpQ49/Dubépara9,Q18/Noëlpara19vànhiềunegativesourceattribution;nhưngQ56/Q39/Q52vẫncites_Bdùcounterevidenceđãgiao,Q21đổi nguồnnhắmtới sangneighbor. Vìvậykhôngthểchỉquychothiếucontext,khôngtựthêmpromptv3haymở290. Bốnotheremptyidentityrefs cầnprotocolalignmentconditonalminItems,khôngnớivalidatorhaythêmjudge/fields. Sourcebinding/controls vàpositiveacceptancecònthiếu. G3cóevidence;G4positive chưađủ,G5chưa. Lượt auditkhôngsửaproduction/khôngnewcalls;chưacólệnhinference mới.

## 23. P2 schema alignment và native7pairs — 26/11/2026

Người dùng giao tiếp tục: đã triển khai [P2 nhỏ](CM4_CITATION_P2_NATIVE_SMALL_20261126.md), không full290. Nativeargs `citation_native_refs_v2` ràng label/Bidentityrefs quaanyOf, giữ5fields/b_refsoptional/nojudge vàhostchecks. `final_fields`historicalP0P1giữnguyên; promptv2opt-in đượcpinởnativeInputPolicy/registry/engineconfig, khôngpromptv3. Schema/model realdecoder cònchờAG.

7pairsdevelopment cóstronglinks/counterevidence/sourcedrift, derivedsnapshot chỉreviewoneB/job, fulloriginalclosure58/sourcegate nguyênvẹn. Native loopoptionalboundaryhookdừngsaferesult7queries, khônggánfullcasecompletehayfake51permitsconsumed; partial/unresolvedgiữnguyên,sourceAselectedscopesauditdescriptive vàcitationreducer tạo prediction.

**96/96localPASS**,reviewđộclậpkhôngblocker. [Report](../../reviews/cm4_citation_p2_20261126/REPORT.md), [AGlệnh](../../reviews/cm4_citation_p2_20261126/AG_RUN.md). Namespace `cache/cm4-citation-p2-native-small-20261126`7pairs/7B/10hits,firstinput1323/0providerrequests;28scriptedpayloadsreal-tokenizer1213–6461/7finalsfit. Requestlimit200,pollsamecallnodeadline. ChưaP2model/semantic/G4/G5/F1;khôngtựpromotefull290. OldP0/P1sources/results/namespacesgiữbytes,oldnativepreflightkhôngresumevìcodebindingđổi.

## 24. P2 thực chạy hoàn tất — audit 27/11/2026

AG đã chạy 7 cặp native/22 requests: 22 success/stop, parity và schema PASS, không retry/unknown. 61.683 input/2.089 output token, provider 249.896,58 ms; prediction diagnostic `[020605.txt]`, 1 cites_B/5 cites_other/1 unresolved. Safe experiment scope/review complete; native_case_complete=false/native_final=null đúng phạm vi, 51 permit/283 cặp ngoài scope chưa xử lý.

[Audit kết quả](../../reviews/cm4_citation_p2_results_20261127/REPORT.md) kiểm seal/binding/105 events, 22 raw wire responses và 27 excerpt rows/hash/UTF-8 offsets. Protocol/decoder PASS cho đường thực chạy, gồm 8 requests có nested anyOf; không tuyên bố tất cả branch/read paths đã thực nghiệm. Q38 bridge và Q21 local distinction có căn cứ; Q58 giữ unresolved/binary negative control. Q39/Q49/Q52/Q56 chưa đủ căn cứ cho assertive khác án, giữ binary uncertainty. Cả 7 excerpt span sets khác P1, không causal/F1 claim từ số selects hoặc việc không đọc thêm.

Bảy closing reasons nói thiếu excerpts dù prior decisions vẫn nằm ở card, Q38 select không bị mất trong reducer. Actual candidate_list instructions đang prefix full citation task trong phase chỉ offer conclude_search_query. Đề nghị sửa hẹp phase/summary và giải quyết bốn evidence gaps qua navigation/readiness hiện có; không thêm judge, không bắt mọi ca đọc thêm hoặc áp host semantic veto. Chưa triển khai hoặc chuẩn bị inference mới trong audit này. Full290/G4/G5/F1 vẫn held; hai subagent review độc lập, Codex 0 new calls/0 production edits.

## 25. P2 follow-up phase/context — triển khai 27/11/2026

Theo lệnh người dùng, đã sửa [nhiệm vụ phase và điều hướng nguyên văn](CM4_CITATION_PHASE_CONTEXT_20261127.md). Citation-v2 navigation/closure không nhận final judgment prompt; card giữ relation/reason/IDs từ accepted record, pending=null và unresolved riêng. Review/final vẫn dùng nguyên CITATION_V2, output5fields và reducer không đổi. V1/legacy projections giữ nguyên.

Existing read_case_passages thêm route paragraph_number/occurrence để mở literal candidate case[n] theo source hash, giữ focus route. Marker thiếu/trùng trả metadata, không host semantic verdict. query case-context thêm vùng gần anchor/support cùng block liền kề, không tự rebind target; continuation/requested-span/readiness vẫn dựa receipt. candidate case literal index là exposure mới dạng cấu trúc, không raw delivery hoặc chứng minh citation identity. Helper mới được code-bind, không sửa gold/historical outputs.

Namespace mới `cache/cm4-citation-p2-phase-context-20261127`, 7 cặp giữ full58closure/283outside và budget200; first preview1.140token/0providerrequests. Bốn namespace P0v2/P1/P2 cũ khớp hashes và không resume bằng code mới. [Report/checks](../../reviews/cm4_citation_p2_followup_20261127/REPORT.md), [AG run](../../reviews/cm4_citation_p2_followup_20261127/AG_RUN.md). Actual model/decoder follow-up, semantic/G4/F1/full290 vẫn pending; không suy causal từ hai thay đổi cùng lượt. Codex chỉ local/prepare, không inference/deploy/commit/push.

## 26. Hạ tầng P3 chuẩn bị song song — 27/11/2026

Người dùng giao chuẩn bị trong lúc chờ kết quả P2. [Package/plan P3 riêng](CM4_CITATION_P3_INFRASTRUCTURE_20261127.md) có manifest/cohort deterministic/exposure+duplicate checks, code/source snapshot và baseline import giữbytescũ, local lifecycle sealedadmission/noresend/accounting, evaluatoroffline fullquerydenominator. 31/31 localPASS, independenttesterchốt. Không sửa shared/native/P2; codebinding/planP2 giữ nguyên, không ghi ledger AG.

Draft-v2 `cache/cm4-citation-p3-infrastructure-draft-v2-20261127` đề xuất10queries/20plannedjobs/7708candidates/145solverfiles;0admissions/calls. ExcludehistoricalM0vàrecentP1/P2sourceexposure,khôngholdoutclaim. Baselinecurrentlegacycandidatechưaduyệt;copybaselineđầuđượcreusevào draftv2,khôngresnapshotâmthầmkhiP2treatmentđổi. Goldtrainanswerskhôngmởđểchọncohort.

[Report/validation](../../reviews/cm4_citation_p3_20261127/REPORT.md), [inspect/reuse](../../reviews/cm4_citation_p3_20261127/PREPARE.md). Đây làofflineinfrastructure, **chưa có realnative-v2adapter**; default runchặntrướcadmission. ChờP2đểchốtversionvànốiadapterrồiđồngýcohort/budget/baseline/configtrướcpreparefinal. Không P3inference/G5/F1/superiority/full290claim;actualrunphảitáchbaseline/citationvàtínhmọicost/partial/error.

## 27. P2 follow-up đã thực chạy — audit 27/11/2026

AG complete 22 requests/7 pairs, protocol/raw schema/parity/seals/105 events/27 source rows PASS; 65.846 input/2.091 output token, provider 247.425,654426 ms, không retry/error/unknown/reads. Endpoint chấp nhận schema exact-read nested anyOf ở 7 reviews nhưng model có 0 read outputs, chưa E2E read path. Semantic chưa đủ; prediction 020605 giữ nguyên, labels 1/4/2. Q52 other → unresolved không chứng minh binary/F1 improvement.

[Audit actual](../../reviews/cm4_citation_p2_followup_results_20261127/REPORT.md): cả 7 raw excerpt sets bằng P2 cũ, toàn payload khác index/targets/prompts/summary. Lỗi No excerpts đã hết, nhưng Q52 summary đổi thiếu identifiers thành mismatch và Q58 làm mờ uncertainty. Host partial/reducer đúng. Q39 nói candidate case chỉ 1–4, trái index 1–6 đã nhận; Q49 ghép Cote/reporter và dùng candidate case quotes C để bác candidate case; Q56 substantive/procedural negative chưa đủ proof. Các ca tranh luận giữ binary null, không host semantic veto.

Chốt observed protocol/endpoint compatibility, không chốt G4/summary fidelity/P3 paid run/full290. Hạ tầng P3 vẫn 20 planned jobs/0 admission, gates và adapter pending. Không thêm prompt/judge/tool mới trong audit, chưa patch hay inference plan mới. Codex 0 new calls/0 production edits, 4 historical namespaces giữ hashes; hai reviewers độc lập đã kiểm.

## 28. Bản thử cuối theo lệnh người dùng — 27/11/2026

[Last trial](CM4_CITATION_LAST_TRIAL_20261127.md) dùng native6pairs Q38/Q39/Q49/Q52/Q56/Q58, auto cấp source context trước quyết định và cả frozen final. Giữ anchor/support/hits gốc riêng, bổ sung literal gaps/hash/offsets và omissions; không host semantic verdict/rebind. Summary host phản chiếu accepted labels/pending/unresolved, originalmodelreason giữ riêng.

Fullnavigation+context vượtcap ở local preflight, nên bản chốt fixed supplied packet/nooptionalreads ở review; phases/final5fields/model/CITATIONV2 giữ, không thêmjudge. Đây là compound treatment, không causal evidence-only hoặc autonomousnavigation trial.97localchecksPASS,real-tokenizer24scriptedpayloads1105–6820/6finals/outputmẫu99. Tester hếtquota trướcfinalrun; Main sửa/chạy tests, independentfinalacceptance chưa có.

Namespace `cache/cm4-citation-last-auto-20261127`6pairs/0calls/first1134,budget60,full58closure vàoutscope52permits/284pairs;5historicalnamespacesbytesgiữ/P3snapshotvà20plannedjobs còn nguyên. [Report/checks](../../reviews/cm4_citation_last_20261127/REPORT.md), [AG run](../../reviews/cm4_citation_last_20261127/AG_RUN.md), [criteria evaluation](../../reviews/cm4_citation_last_20261127/evaluation_criteria.json) nằm ngoài modelpayload. Nếu source/facterrors còn lặp thì dừng vòngP2 này, không semanticrejudge/promptv3/judge/contextloop/P3/full290 auto. Codex chỉlocal/prepare, actualmodelchờAG.

## 29. Last trial thực chạy, stop rule xảy ra — 27/11/2026

AG18/18success/stop,49.170input/1.729output/provider170.734,693193ms;6candidatefinals/queryclosures,fullcasefalse. [Audit actual](../../reviews/cm4_citation_last_results_20261127/REPORT.md) kiểm87events/18rawschemas/63source rows/5historynamespaces,canonicalhostsummary6/6 đúng;0requestidentitycheck/positivefrozenfinal thực chạy. Predictiondiagnostic=[]/labels0–4–2 không officialaccuracy/F1.

Context đã nhận/chọn nhưng Q38 vẫn loại trừ Walker/candidate case thiếu căn cứ, Q49 còn ghép reporter/quotechain và bác nguồn trung gian. Vì vậy chốt **đóng vòng sửa P2 theo criteria đã khóa**, không prompt/judge/context iteration tiếp/semanticretry/autoP3/full290. Q39 count1–6 đã đúng, Q56 giữunresolved. Q52 không được coi candidate case-appeal fact là sai: sourceB mở đầu đúng vậy; same-order attribution/binary identity chưa adjudicate.

Main chỉ audit0newcalls/0productionedits; không independentagentreviewmới doquotacheckpointtrước. P3 vẫn20plannedjobs/noadmissions/executionreadyfalse,snapshotgiữnguyên. Codehost/evidence khôngdiscard, không sửahistoricalmodeldecisions hoặc thaylabels theo gold; phương án tiếp theo là quyết định thí nghiệm riêng.

## 30. Runtime P3 theo authorization mới — 27/11/2026

Theo lệnh “hoàn thành nốt P3/làm đi/tiếp tục”, nối adapter hai arm vào full native runtime trong snapshot độc lập. Đây là pilot chẩn đoán với giới hạn P2 đã biết; P2 vẫn `NOT_PASSED_CLOSED`, không thêm vòng sửa P2. [Runtime report](../../reviews/cm4_citation_p3_runtime_20261127/REPORT.md), [validation](../../reviews/cm4_citation_p3_runtime_20261127/preflight_validation.json), [AG workflow](../../reviews/cm4_citation_p3_runtime_20261127/AG_RUN.md).

49/49 local tests và20/20 first-payload native preflight PASS, input3.523–4.289/cap8.500,0provider. Giữ cohort/source/baseline Python bytes; pin thêm dependencies tại staging, import isolation/bytecode rejection, finite controller/embedding/rerank budgets, global conservative reservations và durable recovery/noresend. Host/evidence improvements giữ hashes. Offline evaluator giữ full denominator/unknown/partial; không semantic hoặc superiority claim từ local tests.

Namespace mới `cache/cm4-citation-p3-runtime-preflight-20261127`10proposedqueries/20preparedjobs/7708candidates,0admissions/executionreadyfalse. Config1controllerrequest/job chỉfit; count/cohort/baseline/budget/config confirmations vẫnpending. Code/local preparation đã hoàn tất; actual P3 cần người dùng/AG chốt config, prepare namespace mới rồi chạy/audit theo phân công. Không tự inference/deploy/full290. Reviewer độc lập kiểm43tests trước và tìm defects đã sửa; quota chặn final review, Main kiểm bản cuối49tests+20preflight.

## 31. Sửa budget enforcement theo review AG — 27/11/2026

AG tái hiện nativeworker vượt1requestcap thành3calls do customEngine.prepare không dùng Harness._turn. Rút lại kết luận trước về hard controller/global caps; 49tests/20firstpayloads không chứng minh run enforcement. Đã thêm guard tại durable request/action writes trong wrapper ngoài snapshot, reserve nextinput+fulloutputcap theo chargedusage, giữ action đã nhận nếu còncap, chặn priorunknown/actualoverage và khôngreset trênresume.

Sửa recover seal terminalpartial/budget/failure từ nativeinspect thayvìkẹtadmitted; chặn liveworker dù nativefinal đãghi. Partialpredictioninspect/run thống nhấtcanonicalreducer vàlegacyhostmatches. **57/57unit +12/12realnativeworker scriptedcontroller scenarios PASS**, networkbịcấm/0provider; reviewerđộclậpchốt. [Report](../../reviews/cm4_citation_p3_budgetfix_20261127/REPORT.md), [validation](../../reviews/cm4_citation_p3_budgetfix_20261127/validation.json), [AGworkflow](../../reviews/cm4_citation_p3_budgetfix_20261127/AG_RUN.md).

Fresh localv2namespace2jobs/065831/first4239,4289 giữ haiarm solvermaps nhưold20jobs,700historicalfileshashesgiữ. Bindingoldnamespacegiữlịchsử, khôngresume. Rerankpool50cases cóthể150–300leads trước dedup, mẫu409600token khôngbảođảm searchđầu; khôngtựnângcap. P3paid/full20jobs giữ; chỉđềxuất smoke1–2query sauauthorization/budgetriêng nếu cầnđườngprovider. P2NOT_PASSED_CLOSED, khôngrepairloop/đổimodel; chưaretrieval/semantic/F1/G5claim.

## 32. Actual provider smoke và hai runtimefix — 27/11/2026

Người dùng đã chấp nhận P2semanticrisk và yêu cầu lệnh. Đã thêmcitation-onlyroute,60testsPASS vàprepare065831/1arm/200controllercap. AG gửi13calls thật,71825input/2516output/provider275223.519111ms,13success/schema/stop/inputparity; actionsearch_needed thứ13 failtokenizervendorfilemissing trongfrozenroot. WindowsCP1252humanstdout làmUTF8hostparsefail nênouterunknown/cost0, dùproviderusageđủknown. KhôngtựđổiP2labels/claimF1.

Đã sửa snapshotbundle pin/copy6lockassets cùngconfig/Python vàohaiarmroots;Python145/150bytesgiữ. Child-Xutf8,binarylogs,strictASCIIfooterparser. **66unit +15native-scriptedactions PASS**,networkforbidden;13rawresponseschỉreplayTEMP→search_needed→complete_source_survey→realDualSearch+rankreservation quanhfakeRPC. Reviewerđộclậpchốt. Parent361files giữhash; khôi phụcchi phíriêngkhôngsửaunknownreceipt. [Report](../../reviews/cm4_citation_p3_live_failurefix_20261127/REPORT.md),[validation](../../reviews/cm4_citation_p3_live_failurefix_20261127/validation.json).

Freshready`cache/cm4-citation-p3-live-citation-065831-runtimefix-20261127`1citationjob/0newprovider,187controllerrequest/actioncòn lại, giữparent13+newupperboundrequest/tokentrongcapcũ. Haiphysicalattempts/cùnglogicalqueryarm,newrunrestartsurvey chứkhôngresumeoldactiveaction. [AG_RUN](../../reviews/cm4_citation_p3_live_failurefix_20261127/AG_RUN.md). AGthựchiệnprovider,Codex0newcalls/deploy;chưaactualembedding/rerankerGPU/quality/F1,G5chưađạt. Khôngsemanticrepair/judge/modelchange/capextension.

## 33. MAX_PATH sau retrieval thật — 28/11/2026

Checkpoint này đã được thực thi; kết quả cập nhật tại mục34 cuối file, không dùng lại lệnh run `cache/p3c3` đã terminal.

Runtimefix đã gọi55controller (52accepted/3malformedsemanticbatch,55schema/stop/parityPASS), survey closure scopepartial; embedding1request/97input vàQdrant/BM25retrieval thành công. Diagnostic260units ghi lỗi nhưng không hủy retrieval; rerankerreservation266units gây terminalFileNotFound trước admission/provider. Tổng2physicalattempts:68controller+1embedding,376.718input/13.809output,controller-provider+embedding-clientRPC1.971.926,445710ms;0actualreranker. Hai namespace giữ đúng361+425hashes, không resume/recover/resend.

Thêm guard classicWindowsUTF16 file/directory/component trước staging/adapter/worker/bootstrap/admission, giữ fullSHA/globalWindowssettings. **71unit +15scriptednativeactions PASS**, reviewer độc lập chốt; diagnostic216/rerankerreservation222units ghi thật trong productionlayout quanh RPCgiả,networkforbidden. Frozen solver/evidence/host/phases/model giữ nguyên. [Report](../../reviews/cm4_citation_p3_pathfix_20261128/REPORT.md), [validation](../../reviews/cm4_citation_p3_pathfix_20261128/validation.json).

Fresh`cache/p3c3`:1citation065831/currentbinding/executionready/0admissions/provider,longest214units. Còn132controller/15embedding/8reranker; actual+newbounds không vượt capgốc. Survey bắt đầu lại: exportedcheckpoint không import vì replayadapterhiệnhữu khóa021095/completeddualretrieval, không nhận survey-only065831. NếuAGchạy làattempt3/cùnglogicalquery-arm; cóthểbudgetpartial, khônghứa fullcomplete hoặcautoextend. [AG_RUN hiện hành](../../reviews/cm4_citation_p3_pathfix_20261128/AG_RUN.md). ActualGPUreranker/finalcitation/quality chưa kiểm; P2riskaccepted không gate lại, Codex0newcalls/deploy.

## 34. P3 actual đến candidate review, dừng output length — 28/11/2026

AG chạy cache/p3c3:68controller+1embedding+1rerankerGPU,64actions success,67schema/68parityPASS. Các lỗi tokenizer/encoding/MAX_PATH đã vượt trên nhánh quan sát;diagnostic208units/reservation214units ghi thật,rerankerL4 xử lý68pairs/24498input. Surveyfull21403bytes nhưng mớisearch1/29needs;5decisions(1citesB/2other/2unresolved),partialprediction004268;28needs/4candidates còn pending.

Request68candidate_review047054:6717input/1024output/finishlength/modal_incomplete_generation,raw/actionnull,khôngaction_started;terminalfailure/safe_to_resumefalse. Không tự retry/recover/resend hoặc tăng cap; rawincompletetextkhôngđượclưu nên chưa thể kết luận tại sao generation không complete. Tổng3attempts136controller/2embedding/1reranker,759277input/27355output/componentlatency3769881.443040ms;costbao gồm malformed/error. Snapshotmapsvàparent361+425hashesgiữ.

[Audit actual](../../reviews/cm4_citation_p3_actual_20261128/REPORT.md),[receipt audit](../../reviews/cm4_citation_p3_actual_20261128/audit.json),[nghiệmthuđộclập](../../reviews/cm4_citation_p3_actual_20261128/independent_review.md). Codebinding/refs/hash/offsetsPASSkhôngsemanticgold/F1;P2riskacceptedkhônggate lại. Codex0newprovider/productionedits/namespace. Đềxuất tiếp là diagnostic giữ rawtruncated nhưng cấmdispatch và isolatedprobeexactpayload, rồi xét continuationcheckpoint cóprovenance; adapterhiệnhữuchưaimport065831. Còn64controller/14embedding/7rerankertrongcapgốc, khôngrestartsurveytoàn bộngay.

## 35. Offline truncation và probe AG một lượt — 28/11/2026

Offline8transport/schema casesPASS với exact6717input/cap1024,khôngmodelgeneration/nativeEnginePASS;rawcũkhônglưu nênchưarootcause. Theo lệnhusergiaoAGchạythử,chuẩnbịcache/t68p1mộtnewrequestgiữliteralpayload/renderprompt/schema canonicalhash/modelpin;rawproviderenvelope+text lưu trướcBaserejectlength,khôngdispatch/survey/retrieval/prediction/gold.9fake-provider testsPASS61,974sđộclập,callIDdurable/samecallpoll/noretry/noresend/locks/rawIOcostsalvage/tamperđãkiểm. Ready0admissions/provider,cap1requesttrừ1trong64remaining;Codex0inference/productionedits,434oldrunhashesgiữ.

[Report](../../reviews/cm4_citation_t68_probe_20261128/REPORT.md),[AG_RUN hiện hành](../../reviews/cm4_citation_t68_probe_20261128/AG_RUN.md),[preflight](../../reviews/cm4_citation_t68_probe_20261128/preflight_inspect.json). SchemaRPCwirebyteordercũkhônglưu,khôngclaimexactdecoderreplay. AGchạy1call,báoraw/finish/usage,kểcảlength/unknown;khôngthêmrequest/tăngcap. Chưaprobeactual/fixproduction hoặcP3wholecasecomplete.

## 36. Probe actual không tái hiện length — 28/11/2026

AG hoàn tất cache/t68p1 mộtcall:6717input/230output/finishstop,rawtext556bytes/schema/sealsPASS/noactiondispatch. Khôngtáihiện1.024length;reason240charsđạtfieldmaxLength/kếtthúcgiữaref nhưngJSONđóngđủ. Khôngsuyra nguyênnhânlượt68 hoặc lỗiđãhết;schemaRPCwireordercũkhônglưu. Reviewerđộclậpbindings/raw/schema/cost/434historicalhashPASS. Cộngdồn137controller+2embedding+1reranker,765994input/27585output/componentlatency3806626.010490ms,còn63controller. Codex0providers/productionedits,khôngrerunt68p1/p3c3.

[Actualreport/audit](../../reviews/cm4_citation_t68_probe_actual_20261128/REPORT.md). Nhánhrawcapturelengthactualchưaxảyra,chỉfakecoverage;productionrawdiagnostic/continuationchưaimplement. P3wholecasepending/P2riskacceptedgiữ,khôngauto thêmprobe/tăngcap hoặcsemanticrepair.

## 37. Continuation và runtime raw diagnostic — 28/11/2026

Theo lệnh “làm đi”, đãtriểnkhai rawcapture ngoài frozensolver và fork knownlengthcheckpoint sangcache/c3c1;constructor thật/newconfig+atomicimportevents2..receipt68,khôngimportparentterminalstop/probeaction,giữreceiptcost/sourcehashoffsets. Engine.prepare duy nhất thêmopt-in authorizationguard(defaultNoneoldbehavior),childtreatmentchỉengine.pyinfrađổi,báođúngngoạilệnày;baseline145/treatment150giữsốfilesvàmọifilekhác. Nativeguardcombined131controller/15embed/8rank;incremental63/14/7,outerreservation84requests/19753932input/64512output trongcapgốc,costfloor/componentsdelta khôngđếmoldlần2.

83/83localtestsPASS;advancedreview17scoped+SQLitecrashprobe+freshrealconstructor/native loop/socketblockedfakeRPCRPC1/action1PASS→69/65,new6717in/30out/125ms/reopenkhôngcall/eventmới;full21403survey/5decisions/1query9candidates giữ. Actualnamespacec3c1ready/0newadmission/provider/cost/firstcandidate047054/input6717;361+425+434+17historicalhashesgiữ. Rawcapture beforeBasevalidation,lengthvẫnfailclosed;missing/unsealedmarkerfailclosed khôngauto-repairmọicrash.

[Plan/invariants](CM4_CITATION_CONTINUATION_20261128.md),[Report](../../reviews/cm4_citation_continuation_20261128/REPORT.md),[validation](../../reviews/cm4_citation_continuation_20261128/validation.json),[AG_RUN hiện hành](../../reviews/cm4_citation_continuation_20261128/AG_RUN.md). Codex0inference/deploy,AGchạy1joblimit1(tốiđa63newcontrollerrequests),khôngresumeparentterminal/khôngP2repair hoặcautoextendcap. Chưaactualchildgeneration/semantic/F1/wholecasecomplete.

## 38. Actual whitespace loop và compact JSON canary — 28/11/2026

AGcache/c3c1firstnewrequest69length1024/0newactions. Raw3022bytes:463charsJSONprefixthiếurootbrace+2559whitespace(1706LF/853space);khôngrepair/dispatch. Seed/checkpoint/deltaaccountinggiữ,fullsurvey5decisions/9candidateskhôngđổi,total138controller+2embedding+1reranker,772711in/28609out/componentlatency3895728.025530ms,còn62controller. [Actualaudit](../../reviews/cm4_citation_continuation_actual_20261128/REPORT.md).

Theo “tiếp tục”,appengineconfigxgrammar/disable_any_whitespaceTrue đãchuẩnbịtheoexactvLLM0.19.1primarycode;verifyeffectiveengineconfigvàresponsemetadata/sourcehash/xgrammarversion. Newonecallprobeexplicitpostdeploypin,exactfrozen6717input/cap1024/prompt/schema canonicalhash;rawbeforepolicycheck,noaction/noretry/noresend.14fake/ASTtests+9transportregressionPASS,Mainfocused2subsetPASS;advancedreviewerhếtquota nênkhôngindependentfinalreviewclaim. Khôngdeploy/provider hoặcpreparecache/cjson1 vìchưapinmớithật. [Compactreport](../../reviews/cm4_citation_compact_json_20261128/REPORT.md),[AG_RUN:deploy-hydrate-prepare-onecall](../../reviews/cm4_citation_compact_json_20261128/AG_RUN.md).

Histories361+425+434+17+449hashesgiữ. Canarydùng1trong62remaining(còn61saureservation),khôngđổicap/model/phases/P2,khônghứahếtmọitruncation/quality. CanaryPASSthìAGgửikếtquảtrướckhipreparepipelineforkmớivớipin/budgetđúng,khôngrun/recoverterminalc3c1/p3c3/probe.

## 39. Compact canary chưa vào model do deploy import mode — 28/11/2026

AGdeployv2 bằngfile-paththeoAG_RUNdoCodexđưa khiến module_nameappkhôngcótrongimagepackage-only,includefalse;startupcrash-looptrướcenter. cache/cjson1callfc-01M8H3KVPRSZEG12P8R2K9T0R9pending/no raw/result,usageunknown. ĐãđốichiếuSDK1.5.3/officialdocs/repomanual20Novvàtáitạolayoutactualapp.pyoffline;module-modeimportPASS/appbasenameFAIL. Chỉsửahướngdẫn `modal deploy -m pipeline_v2.deployments.modal_qwen36_27b.app`,giữappf75/oldprobec4ehashesđểkhôngvôhiệuoldplan.

[Recoveryreport](../../reviews/cm4_citation_compact_recovery_20261128/REPORT.md),[AG_RUN hiện hành](../../reviews/cm4_citation_compact_recovery_20261128/AG_RUN.md):AGđượcgiaohủyđúngcallcóimportfailureevidence→APIack→stopoldtask194/client→moduledeploy→hydratepin→freshcjson2onecall. Helperrecoveryghioutdirriêng/ackkhôngterminal/unknownkhông0;cancelCLIerrornonzerochặntiếp. Replacementrequireack+explicitAGclient-stopped+inventorypin,cap61→60slotskhôngreleasecjson1reservation. KhôngintroducefixedGPUdeadline,cancelnotbasedontime,GPUcapacitypendingvẫnchờsamecall.

2packaging+5recovery+14replacementfakecasesPASS,Mainfocused2subsetPASS;reviewerquotaexhaustedkhôngindependentfinalclaim. Codex0cancel/get/deploy/inference,chưarecoverydir/cjson2thật,cjson1unchangedduringwork. Actualcompactpolicy/modelgenerationchưatest,P3wholecasepending/P2riskacceptedgiữ.

## 40. Actualcompactcanary đạt và pipeline c3c2 đã chuẩn bị — 28/11/2026

AGcancelAPIackcjson1/clientstopped/moduledeployv3,cjson2actual6717in166out/stop/schema/effectivepolicyverified(xgrammarTrue0.1.33appf75)/compactraw0tailwhitespace/noaction. Oldcjson1costnull/terminalcancelunconfirmed/1reservationgiữ. Knownfloor139controller+2embed+1rank/779428in28775out +1controllerunknown,chargedslots140/còn60. [Actualaudit](../../reviews/cm4_citation_compact_actual_20261128/REPORT.md).

Chuẩnbịpipelineprofilec3c1length69+cjson2canary,specbindexactproviderpolicyvànewguard mỗiresponse/raw-beforevalidation;forkgiữreceipt68/69/267events/newruncreated/baseline/5decisions/full21403survey/1query9candidates,noimportprobeaction. Freshcache/c3c2ready/0newadmission/provider/cost,B047054/first6717;nativecombined129ctrl/15embed/8rank,incremental60/14/7,globalnew81req19728432input61440output,gồmknownfloor+unknown6717/1024reserve trongcapgốc. Childfrozendiffonlydeploymentapp.pyso c3c1,engine/phases/model/evidencegiữ.89unitPASSMain17,491s +realconstructor/loopfakeRPC1/reopenPASS→70/65. Reviewerquotaexhausted,khôngindependentfinalclaim.

[Pipeline report](../../reviews/cm4_citation_compact_pipeline_20261128/REPORT.md),[validation](../../reviews/cm4_citation_compact_pipeline_20261128/validation.json),[AG_RUN hiện hành](../../reviews/cm4_citation_compact_pipeline_20261128/AG_RUN.md):khôngdeploy/probe/oldterminalrun,AGchạy1jobmax60newcontrollerrequests. Codex0remote;chưaactualchildgeneration/P3wholecase/semantic/F1. MộtactualcanaryPASSkhôngđảmbảomọifutureoutput;P2riskacceptedgiữ,khôngautotăngcap/retry/fork.

## 41. Actual pipeline compact đạt runtime, toàn ca partial vì hết controller — 28/11/2026

AG đã chạy c3c2 đúng một job: **60/60 controller mới success/stop/schema/compact-policy PASS**, output 30–216/cap1024, 0 length/retry/unknown mới; 3 embedding/M3+Qdrant và 3 rerank L4 thật thành công. 60 action gồm 26 conclude_candidate, 25 open_candidate_passages, 3 conclude_search_query, 3 search_corpus, 3 show_context_page. Audit local kiểm 244 raw seals/text hashes, request payload/manifest/schema, refs/hash/byte offsets của 31 quyết định, exact imported prefix events 2–267; tổng 508 events, không pending/inflight. Namespace lịch sử giữ nguyên hash; kiểm read-only độc lập khớp state/accounting. Codex 0 provider/deploy/production edits.

Terminal **partial/budget/controller_request_cap**, error null, native_final true, safe_to_resume false, whole_case_complete false. Survey full 21.403 bytes nội dung giữ; 4 query/39 cặp/37 candidates. 31 decisions gồm 1 cites_B/4 cites_other/26 unresolved; prediction kế thừa 004268.txt vẫn pending_selection. Còn **25 approved needs chưa search và 8 cặp chưa kết luận**. Ba query có closure partially_resolved, một chưa closure; cả bốn chưa resolved. Reasons là lời model, không xác nhận semantic/gold, không biến unresolved thành different_decision. P2 reasoning risk đã accepted giữ, không mở vòng sửa model.

Fresh delta **313.219 input/5.345 output/3.430.399,187343 ms**; khớp cumulative trừ inherited. Campaign known **1.092.647 input/34.120 output/7.351.790,802041 ms**, cộng usage cjson1 vẫn unknown riêng (reserve max6717/1024). **199 known controller + 1 unknown = 200/200 charged, còn 0**; embed 5/16, rank 4/8. Không cộng cumulative hai lần hoặc coi unknown bằng 0.

[Actual report](../../reviews/cm4_citation_compact_pipeline_actual_20261128/REPORT.md), [audit](../../reviews/cm4_citation_compact_pipeline_actual_20261128/audit.json), [remaining work](../../reviews/cm4_citation_compact_pipeline_actual_20261128/remaining_work.json). Chốt được runtime compact trên nhánh quan sát, checkpoint/provenance/accounting/budget enforcement; chưa đạt whole-case P3 hay quality/F1. AG_RUN c3c2 đã dùng xong; không run/recover hoặc tự mở namespace/budget mới. Bàn giao partial và inventory là điểm dừng hiện tại; lượt provider tiếp cần ngân sách mới được giao cụ thể.

## 42. Chuẩn bị chạy nốt một án theo grant bổ sung — 28/11/2026

User giao “làm đi/tiếp tục” sau đề xuất continuation một án và chốt budget mới. [Kế hoạch](CM4_CITATION_SINGLE_CASE_COMPLETION_20261128.md) ghi authorization, đoactual60controller/3search và dự phòng1200controller/32embed/32rank. Grant bổ sung tách oldcampaign200charged (199known+1unknown), khôngresetusage hoặc cộngunusedhelperallowance lầnhai.

CLI prepare-budget-continuation mới chỉ exactc3c2budgetterminal, nhập507prefix với actionresult507; lastreceipt success nên không bypass lỗi. Identical solver/baseline snapshots/evidence/host/phases/model/prompt, giữ31decisions/full21403survey/4query39pairs/129requests124actions. Freshcache/c3full đãprepare/ready/0admission/provider/cost/first2254tokens; nativecombined1329controller36embed36rank. 97P3testsPASS; subagentshếtquota, Main hoàn thiện/kiểm, khôngclaimindependentfinalreview. Codex0providers/deploy/cancel.

[Report](../../reviews/cm4_citation_completion_20261128/REPORT.md), [validation](../../reviews/cm4_citation_completion_20261128/validation.json), [AG_RUN hiện hành](../../reviews/cm4_citation_completion_20261128/AG_RUN.md). AG chạy1job, khôngpreparelại/canary/oldrun/fork/retry/capextension; terminalquiescent mớiofflineevalgold/funnel/full-denominatorP/R/F1/campaigncost, không đưa gold vàoruntime. Mộtánabsolute chưaG5/multiquery/superiority; model cóthểpartial/unresolved, khôngépcomplete/P2semanticrepair.
