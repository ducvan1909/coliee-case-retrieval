# Pipeline V2 / CM4 — tài liệu tổng hợp để review

**Snapshot: 25/11/2026, checkout `G:\Git\coliee-case-retrieval`.** Nền Git `main` tại `9f75d5a`; có nhiều thay đổi chưa commit, gồm runtime/survey/repair và metadata budget. Tài liệu mô tả implementation cùng artifact đang có, không phải cam kết mọi thiết kế đã được nghiệm thu chất lượng.

Đối tượng chính là **pipeline CM4 đang chạy** qua `pipeline_v2.experiments.context_manager_v2.live`, đồng thời giải thích nền dữ liệu/chỉ mục M0–M3 và vị trí M4–M7. Các README/kế hoạch cũ giữ lịch sử; một số còn ghi M4 chưa triển khai, output 512 hoặc tìm top3. Khi khác nhau, phân biệt thời điểm của tài liệu, code hiện tại và **plan/receipt của đúng run**.

Tài liệu này chỉ tổng hợp/review. Không sửa pipeline, không inference/deploy, không thay run đang pending, không đọc gold để điều chỉnh solver.

## Cách đọc

- **Đọc nhanh để hiểu toàn hệ thống:** mục 1–5, rồi 16–18.
- **Review cách model làm việc:** mục 6–12; xem ví dụ thật ở mục 15.
- **Review kỹ thuật, vận hành và bằng chứng:** mục 13–14 và phụ lục A–C.
- Trong tài liệu, **đã triển khai**, **PASS kiểm local**, **đã quan sát ở live** và **đúng ngữ nghĩa/gold** là bốn mức bằng chứng riêng.

| Mục | Nội dung |
| --- | --- |
| [1–2](#1-pipeline-đang-giải-bài-toán-gì) | Bài toán, từ điển và sơ đồ toàn pipeline |
| [3–4](#3-m0m7-là-gì-cm4-nằm-ở-đâu) | M0–M7 và ba thành phần model |
| [5](#5-cấu-hình-active-và-những-giá-trị-dễ-đọc-nhầm) | Cấu hình thực sự có hiệu lực |
| [6–8](#6-một-lượt-controller-thực-sự-diễn-ra-thế-nào) | Một lượt controller, context và survey query case |
| [9–12](#9-chốt-survey-permits-và-revisions) | Permit, retrieval, rerank, đọc candidate case, định danh và kết quả cuối |
| [13–14](#13-ledger-runtime-repair-và-dừngkhôi-phục) | Ledger/khôi phục/STOP, cách đo hiệu năng và chất lượng |
| [15–18](#15-đi-theo-một-ví-dụ-thật-021095txt) | Ví dụ thật, phần tốt/yếu, câu hỏi review và cách đọc artifact |
| [Phụ lục](#phụ-lục-a--bản-đồ-code) | Bản đồ code, hồ sơ bằng chứng và lệnh đọc/kiểm local |

## 1. Pipeline đang giải bài toán gì?

Đầu vào là một án **query case**. Trong query case có các quy tắc, lập luận, quotation hoặc viện dẫn mà có thể lấy từ những án khác. Hệ thống tìm trong corpus các án **candidate case** có khả năng là nguồn query case viện dẫn hoặc dựa vào, rồi kiểm bằng nguyên văn trước khi chọn.

Đầu ra cần là **danh sách case IDs** của các candidate case được chọn, kèm hồ sơ nguồn/bằng chứng có thể kiểm lại. Số candidate case biến thiên theo án, không mặc định lấy top5/top10. Một candidate case được nhắc nhiều lần vẫn chỉ xuất hiện một lần trong prediction cuối.

Ba câu hỏi khác nhau phải được giữ riêng:

1. **query case đang cần nguồn cho ý nào?** Đây là việc của survey.
2. **Corpus có những candidate case nào có khả năng chứa nguồn đó?** Đây là retrieval/rerank.
3. **candidate case này có đúng là decision query case viện dẫn/dựa vào không?** Đây là đọc bằng chứng và định danh.

Hai án có cùng chủ đề, giống câu chữ hoặc cùng trích một án C chưa đủ để kết luận query case dựa vào candidate case. Tìm được case ID trong kết quả search cũng chưa phải đã đọc hoặc đã chọn case đó.

### 1.1. Từ điển ngắn để đọc phần chi tiết

| Từ dùng trong code | Hiểu đơn giản |
| --- | --- |
| query case | Án đang cần tìm các nguồn mà nó viện dẫn/dựa vào |
| candidate case | Một án có khả năng là nguồn, còn phải kiểm tra |
| Survey | Đọc query case để xác định chỗ nào cần đi tìm nguồn |
| Source need | Một nhu cầu nguồn cho một ý cụ thể của query case |
| Proposition | Phần nguyên văn thể hiện ý pháp lý cần tìm nguồn, phải chú ý điều kiện/ngoại lệ |
| Support | Đoạn bổ sung giúp hiểu người nói, citation hoặc thành viên cùng nguồn |
| Permit | Quyền tìm kiếm đã khóa vào đúng need/query text và revision |
| Closure | Bản chụp các nhu cầu/queries và phạm vi khi model chốt survey |
| Retrieval | Lấy những án/passages có khả năng liên quan từ chỉ mục |
| Rerank | Chấm lại passages của pool đã lấy, giữ shortlist nhỏ hơn |
| Identity | Kiểm candidate case có đúng decision query case đang nhắc tới không |
| Context/payload | Gói thông tin model nhìn thấy trong một lượt; không phải toàn bộ lịch sử ở host |
| Ref | Mã trỏ tới đoạn/đối tượng đã được host cấp; không phải nội dung chứng cứ tự thân |
| Admission / receipt | Ghi nhận chuẩn bị gửi request / ghi nhận kết quả thực sự nhận được |
| Ledger | Nhật ký sự kiện để dựng lại và kiểm run |
| Prediction | Danh sách case IDs cuối cùng được xuất theo policy |

## 2. Sơ đồ tổng quát

Pipeline có một phần chuẩn bị corpus dùng lại và một phần chạy cho từng query.

```mermaid
flowchart TD
    RAW[Án gốc UTF-8] --> SOURCE[M0-M1: khóa nguồn, cấu trúc, hash và offsets]
    SOURCE --> PASS[M2: navigation, parent và passages]
    PASS --> INDEX[M3: BM25, vectors và Qdrant]
    A[Query case] --> SURVEY[CM4: đọc query case và lập nhu cầu nguồn]
    SURVEY --> CLOSE[Chốt survey và khóa permits]
    CLOSE --> LOOKUP{Citation chính xác đủ điều kiện?}
    LOOKUP -->|Có| EXACT[Host kiểm match và ghi chọn theo policy]
    LOOKUP -->|Không| SEARCH[Hybrid search trên corpus]
    INDEX --> SEARCH
    SEARCH --> RERANK[Rerank passages và tạo shortlist candidate case]
    RERANK --> READ[Model đọc nguyên văn query case / candidate case]
    READ --> IDENT[Kiểm định danh khi muốn chọn candidate case]
    IDENT --> QUERYEND[Chốt từng candidate case và từng lượt tìm]
    QUERYEND -->|Còn permit| CLOSE
    QUERYEND -->|Đủ điều kiện hoàn tất| FINAL[Final selector: prediction và scope]
    EXACT --> QUERYEND
```

Sơ đồ vẽ nhánh active source-bound của CM4. Nó không có nghĩa mọi query đi qua tất cả các ô: có thể không có needs, không có hits, model để candidate case pending, có blocker, hoặc host dừng vì lỗi/STOP.

Mỗi request/action/receipt và phần nguồn được đưa cho model đều có dấu vết trong ledger/manifest. Đây là tầng nằm xuyên suốt sơ đồ, không phải một bước chỉ chạy cuối.

## 3. M0–M7 là gì, CM4 nằm ở đâu?

| Thành phần | Làm việc gì | Đầu ra quan trọng | Giới hạn khi review |
| --- | --- | --- | --- |
| **M0** | Kiểm kê và khóa corpus, cohort/exposure/profile | Inventory, candidate manifest, cohort và seals | Không phải parsing hay solver; thông tin gold/cohort dành preparation/evaluator |
| **M1** | Giữ nguyên nguồn và nhận diện cấu trúc quan sát được | Paragraph/heading/unnumbered units, offsets, hash, uncertainty | Marker/quote heuristic không chứng minh speaker hay quan hệ pháp lý |
| **M2** | Tạo navigation và passages theo tokenizer | Parent/child/context refs, passages có provenance | Passage vừa token cap chưa chắc chứa trọn một ý pháp lý |
| **M3** | Xây chỉ mục và cung cấp công cụ search/read | BM25 case/passages, dense vectors, hybrid hits | Search score là tín hiệu tìm kiếm, không phải kết luận query case → candidate case |
| **M4** | Hạ tầng chạy agent: tools, schema, budget, ledger, nguồn và assessment | Request/action/receipt/state có thể kiểm lại | Harness đúng protocol không chứng minh model nhận định đúng |
| **M5** | Một nhánh baseline theo lịch tìm/đọc cố định | Baseline/evidence theo lịch đã định | Không phải bước bắt buộc chạy trước mỗi CM4 query |
| **M6** | Nhánh agent điều phối thích ứng, dùng nền M3/M4 | Dynamic tools/context, evidence, selection | Cần so cùng phạm vi/budget/selector để so với baseline |
| **CM4** | Luồng context-manager hiện đang phát triển trên nền harness/adaptive | Survey source-bound, query review, rerank, identity, incremental runtime | Là implementation thử nghiệm trong `context_manager_v2`, không phải tên khác của toàn M4 |
| **M7** | Đánh giá hệ thống đã freeze theo protocol | Precision/recall/F1, funnel và chi phí | Một live pilot hoặc test PASS chưa phải nghiệm thu M7 |

M5 và M6/CM4 là các cách điều phối trên cùng nền dữ liệu/công cụ. Không đọc bảng này như dây chuyền “M5 xong mới gọi M6” trong một run.

### 3.1. Nguồn và cấu trúc M0–M1

Corpus train đã khóa có **7.708 file án**. M1 giữ raw bytes, tạo định danh vùng văn bản và mapping UTF-8. Khoảng `[a,b)` nghĩa là lấy từ byte a tới trước byte b; không phải vị trí ký tự Unicode hoặc token.

Marker `[số]` đầu dòng có unit riêng theo quy tắc parser, trừ trường hợp citation được nhận diện bằng reporter evidence. Số đoạn không tự chứng minh ownership, không dùng để kết luận người nói, và không bảo đảm là cùng hierarchy pháp lý. Internal handle và số đoạn in trong án có thể khác nhau.

Nhãn `quoted/current_case/unknown`, cues và metadata là quan sát hỗ trợ đọc. `unknown` không bị xóa khỏi corpus. Nguồn tiếng Pháp và placeholders như `<FRAGMENT_SUPPRESSED>` được giữ; không tự khôi phục tên bị che hoặc diễn giải lại nguyên văn.

### 3.2. Parent, passage và cửa sổ đọc là ba thứ khác nhau

| Đơn vị | Dùng ở đâu | Kích thước/chính sách |
| --- | --- | --- |
| Parent | Đơn vị nguồn/navigation làm nền cho passage | Có thể dài hoặc ngắn; có nguồn và hàng xóm theo thứ tự file |
| Passage/child | Đơn vị index/embedding của corpus candidate case | Profile M2 target mềm320, overlap mong muốn128, tối đa448 full-input embedding tokens |
| Source read window query case | Văn bản query case cấp trong một request survey | Nhánh active thường yêu cầu tối đa1.024 **byte**, có logical scope và continuation |
| Payload controller | Toàn bộ input model thấy trong một lượt | Nguyên văn + trạng thái + công cụ + instructions; cap8.500 **controller tokens** |

Không dùng 448 tokens của embedding để suy ra cửa sổ A1.024 byte hay context controller8.500 token. Chúng dùng tokenizer/vai trò khác nhau.

M2 giữ parent nếu nó vừa cap, chỉ tách parent quá dài, không ép gộp các parent ngắn. Target320/overlap128 là tham số, không phải mọi passage đều đúng kích thước đó. Mỗi substring raw được tokenize lại; không lấy decode token IDs làm nguồn mới. Corpus artifact có **382.343 parents / 415.693 passages**. Hợp passage phủ domain parent, nhưng heading/whitespace riêng không được embedding thành documents độc lập.

Mở một child có mapping trở về parent và previous/next theo thứ tự nguồn. Công cụ có thể đề xuất cả parent/context lớn; tầng giao payload vẫn phải fit ngân sách và ghi đúng phần thực sự model nhận.

### 3.3. Chỉ mục và embedding corpus M3

Chỉ mục dùng hai dạng lexical: **BM25 cấp án** và **BM25 cấp passage**, cùng dense vectors cấp passage. Analyzer giữ Unicode, digits, accents/negation; profile không dùng danh sách stopwords. Cấu hình BM25 `k1=1.5`, `b=0.75`.

Embedding model là `Qwen/Qwen3-Embedding-4B`, vector2560 chiều, normalization L2. Corpus document template là exact `{body}`, không thêm query instruction vào documents. Query dùng instruction đã khóa; cap448 tính cả instruction/template/special token cần thiết, nên 448 không phải toàn bộ chỗ dành cho quote query case.

Vectors được dựng trước, cache local và upsert Qdrant. Trong một query thông thường, hệ thống chỉ embedding query mới; không embedding lại415.693 passages. Cache thiếu/hỏng hoặc fingerprint sai không được coi như cache hợp lệ rồi âm thầm re-embed. Ingestion/restore là thao tác riêng, không phải bước mặc định mỗi lần chạy CM4.

Các counts trên có artifact/receipt nghiệm thu trước đây và bundle còn trong checkout; tài liệu này không chạy lại ingestion hoặc quét verify toàn Qdrant.

## 4. Ai làm gì: host, controller, embedding và reranker?

**Host** là Python chạy ở máy local. Nó đọc/lấy nguồn, dựng packet, chọn công cụ hợp lệ, kiểm budget/schema/provenance, thực thi action và lưu trạng thái. **Controller** là model quyết định hành động tiếp theo dựa trên packet đó.

| Thành phần | Đầu vào | Đầu ra | Có tự quyết định ngữ nghĩa query case → candidate case không? |
| --- | --- | --- | --- |
| Host Python | State, nguồn, config và action model | Packet/action execution, receipts, state, guards | Thường kiểm protocol/nguồn; có ngoại lệ exact citation policy ở mục10 |
| Controller `Qwen/Qwen3.6-27B-FP8` | Instructions + current payload; schema dùng cho structured decoding | Một action JSON: đọc, đánh giá, search, chốt… | Có, trong đường review model |
| Embedding `Qwen3-Embedding-4B` | Query text được render | Vector để dense search | Không; nó tìm độ liên quan |
| Reranker `Qwen3-Reranker-0.6B` | Query và candidate passage texts | Relevance scores để sắp passage | Không chứng minh candidate case đúng identity hoặc query case dựa vào candidate case |
| Final selector | Accepted assessments/selection state đã kiểm | Unique case IDs theo policy | Tổng hợp quyết định; không tự là một lượt model riêng mặc định |

Controller và reranker không phải cùng model/cùng dịch vụ. Một lượt controller chỉ đọc query case có thể không gọi embedding/reranker; một `search_corpus` có thể dùng cả embedding, local retrieval và reranker trước khi model thấy kết quả.

Local Python giữ index BM25 và giao tiếp Qdrant local. Các model workers chạy Modal theo cấu hình deployment; hardware/worker availability là điều kiện ngoài host. Không suy thời gian GPU thực từ toàn bộ thời gian host đang chờ.

Controller worker hiện cấu hình L40S, tối đa1 container, tối thiểu0, idle scaledown60 giây; vLLM giới hạn1 sequence, temperature0, structured decoding và `enable_thinking=False`. Đây là cấu hình source deployment, không xác minh container nào đang có GPU tại thời điểm đọc. Tắt explicit thinking-format không có nghĩa model không suy luận; `reason` trong JSON cũng không phải toàn bộ suy nghĩ nội bộ.

Khi retrieval/embedding/reranker kéo dài, controller có thể idle đủ lâu để worker scale down; lần gọi tiếp có thể chịu cold start hoặc đợi cấp GPU. Đây là cơ chế vận hành cần đo, không được quy mọi độ trễ cho host compile hoặc số input tokens.

## 5. Cấu hình active và những giá trị dễ đọc nhầm

Bảng mô tả profile pilot `cm4-survey-budget-final-20261125` và code tương ứng của nhánh source-bound; không phải mọi entrypoint trong repo đều có các mặc định này.

| Tham số | Giá trị đang dùng/quan sát | Ý nghĩa |
| --- | --- | --- |
| Query pilot | `021095.txt` | Một query discovery, không phải full benchmark |
| Survey first | `true` | Survey trước retrieval; cần closure để cấp permits |
| Survey completion policy | `model_controlled_v1` | Model được chốt khi thấy đủ, có thể đọc hết; không bắt buộc chốt sớm |
| Catalog / instructions | `compact_catalog_v1` / `phase_instructions_v1` | Giảm mô tả lặp và dùng hướng dẫn theo pha |
| Input / output controller | 8.500 / 1.024 token | Per request; không phải trần token toàn run |
| Worker model context | 12.288 token | Giới hạn deployment, khác cap input do host áp |
| Batch source assessments | Tối đa3 independent items | Một response vẫn là một action batch |
| Byte budget / leaf | 1.024 byte | Giới hạn cửa sổ query case yêu cầu, có thể là partial paragraph |
| Search case limit | 50 | CM4 live override active; không phải `search_limit=3` còn trong settings gốc |
| Candidate navigation | `manual` | Auto paging riêng là opt-in, không mặc định của pilot |
| Max turns | `null` | Không đặt một số turn nhỏ để tự dừng pilot |
| Loop guard | `warn` | Warnings không thay hard schema/provenance/repair guards |
| Cumulative budgets | Rất rộng, nhiều trường đặt `2**60` | Profile thăm dò gần uncapped, không phải chi phí vô hạn hoặc được bỏ accounting |
| Transport wait | `wait_seconds=None` trong CM4 live | Không có fixed host deadline cho cùng call đang đợi |

`--survey-first` mặc định **false**. `full_coverage` là survey completion policy mặc định, nhưng việc chặn search để survey hết query case gắn với nhánh survey-first. Model-controlled là opt-in. Catalog/instructions mặc định `full`; bounded survey projection/fitter chỉ bật khi **model-controlled + compact catalog**. Các profile compact/phase/controlled experimental yêu cầu survey-first + reranker. Không được gọi một feature opt-in là default toàn pipeline.

`uncapped_probe/settings.json` còn ghi output512 và search3; `live.py` tạo effective plan với output1.024/search50 cho profile active. Khi review run, dùng `plan.json` và frozen request, không suy từ một file settings riêng lẻ.

**Drift tại thời điểm viết:** pilot đóng băng transport pin cũ; checkout hiện tại có `MODAL_FUNCTION_ID=fu-sCh7xIUzGXV26SRHi0gRBi` trong `agent_harness/modal_qwen.py`, khác binding của pilot. Chỉ file transport này lệch trong phép đối chiếu code-binding với plan tại snapshot. Tài liệu không xác minh deployment mới bằng remote API, không đổi/revert pin và không tuyên bố412 tests trước đây xác minh deployment/pin mới. Không sửa plan cũ để vượt kiểm binding; chuẩn bị namespace mới khi cần chạy code mới.

## 6. Một lượt controller thực sự diễn ra thế nào?

```mermaid
sequenceDiagram
    participant H as Host
    participant L as Ledger
    participant M as Controller Modal
    H->>H: Đồng bộ runtime, chọn vùng nguồn, dựng catalog
    H->>H: Render instructions + payload và đếm token
    H->>L: Ghi admission và manifest trước khi gửi
    H->>M: Prompt + schema + output cap
    M-->>H: Reply/action và usage
    H->>L: Ghi receipt, raw reply, validation, usage
    H->>H: Kiểm action và provenance
    H->>H: Thực thi tool hoặc cập nhật decision
    H->>L: Ghi action result, cập nhật projection sau commit
```

Một “turn” thường là một request controller. Một turn không nhất thiết tương ứng một search: có thể chỉ đánh giá span, mở vùng, đổi trang hoặc sửa JSON bị reject. Một batch assessment tối đa3 items vẫn chỉ là một request/action.

Host dựng catalog/schema **cho đúng trạng thái và evidence của lượt đó**, không cấp toàn bộ mọi công cụ của repo ở mọi request. Model chọn action từ tập được offer. Host kiểm lại action bằng schema/fingerprint và nguồn của chính lượt đã admitted, không dùng schema của lượt khác để hợp thức hóa.

Transport ghép current instructions và current payload vào **một user message** rồi render bằng chat template, không gửi toàn bộ hội thoại cũ làm memory. Worker này không tách instructions thành system-role message. Host có thể giữ rất nhiều lịch sử nhưng model chỉ biết phần được render vào request hiện tại. “Model từng nhìn thấy ở turn trước” không bảo đảm model còn thấy nó ở turn này.

Prompt token count được tính trên **instructions + JSON payload đã render bằng chat template**. Tool descriptions/parameter descriptors nằm trong `available_tools` nên chiếm input. Response JSON Schema được truyền riêng cho structured decoder; không cộng nguyên schema JSON một lần nữa vào input count nếu nó không có trong prompt text. Schema vẫn được freeze/hash/verify cùng request.

`prepare(admit=False)` chỉ là preview, chưa được tính là model đã nhận nguồn. Admission ghi trước send để chống gửi trùng khi gián đoạn. Có receipt model nhận/phản hồi mới làm cơ sở delivery; một assessment accepted mới làm phần query case được screened. Không đánh đồng ba mốc này.

## 7. Trong context có những gì?

| Phần | Ví dụ | Để làm gì |
| --- | --- | --- |
| Instructions | Cách phân biệt query case / candidate case, nguồn/citation, pha survey/identity, recovery | Ràng buộc nhiệm vụ và cách dùng công cụ |
| Raw excerpts | Case ID, ref, `[start,end)`, nguyên văn và structural observations | Evidence model thực sự được đọc |
| State hiện tại | Survey/retrieval phase, active need/candidate case, progression/coverage | Cho biết đang xử lý việc nào |
| Tool catalog | Action, mô tả, args, lựa chọn/ref hợp lệ | Cho model biết bước nào có thể làm |
| Feedback | Kết quả action trước, lỗi/repair/blocker | Cho phép tiếp tục hoặc sửa có kiểm soát |
| Browser/cards | Map query case, nhu cầu nguồn, candidate leads | Điều hướng; preview/card không thay raw evidence |
| Response schema | Action/args branches hợp lệ | Parameter riêng của decoder và host validator |

Host còn giữ dữ liệu canonical đầy đủ: source hashes, refs, offsets, decisions, lineage, closures, consumed members, receipt và guard bindings. Model view bỏ hoặc alias nhiều trường kỹ thuật. Ref ngắn model thấy được khôi phục về canonical refs khi dispatch; không tạo đoạn nguồn mới từ ref alias.

### 7.1. Projection giảm metadata đã triển khai

Trong model-controlled + compact:

- Settled intervals được hợp nhất/clip về vùng query case đang đọc và support windows, kèm summary toàn cục. Canonical host giữ danh sách đầy đủ để chống quote/decision trùng.
- Need cards có preview96 ký tự, truncation flag, trạng thái, member count/consumed; chi tiết mở theo yêu cầu.
- Group members phân trang5; vẫn có read refs tới nguyên văn và pinned root để group qua trang.
- Context request gửi phần liên quan hiện tại; bỏ binding nội bộ và menu `next_options` lặp catalog.
- Các enum tool trùng nhau được đặt trong lookup table chung; decoder/host vẫn kiểm đúng enum gốc và eligibility.
- Detail view hết hiệu lực sau accepted non-detail action kế tiếp, không tích lũy mãi trong input.

Đây là giảm phần phải gửi lại, không phải xóa lịch sử. Preview ngắn hơn cũng có đánh đổi: có thể cần thêm action mở chi tiết. Token giảm ở một packet chưa chứng minh tổng request/latency giảm hoặc chất lượng không kém đi.

<a id="72-fit-đọc-a-đang-làm-gì-và-còn-hạn-chế-gì"></a>

### 7.2. Fit đọc query case đang làm gì và còn hạn chế gì?

Host thử requested source với projection compact, đếm đúng prompt frozen. Nếu chưa vừa, fitter mới thử các prefix theo câu/clause cú pháp; không tiếp tục chia đôi đến một codepoint chỉ để tiêu hết headroom. Phần cuối thực sự ngắn của logical scope vẫn được phép ngắn. Không có vùng phù hợp thì typed unfit trước admission.

Nhưng requested window1.024 byte ban đầu **vẫn có thể kết thúc giữa từ/câu**. Full requested window là candidate đầu tiên khi đủ dài; fitter không tự hiểu một legal proposition hoàn chỉnh. Live [95] đã bộc lộ điều này. Đây là giới hạn còn tồn tại, không phải đã được giải quyết chỉ vì không còn packet1byte do budget.

<a id="8-survey-a-model-đọc-và-lưu-quyết-định-thế-nào"></a>

## 8. Survey query case: model đọc và lưu quyết định thế nào?

### 8.1. Ba loại quyết định chính

| Quyết định | Nghĩa đúng | Không được suy ra |
| --- | --- | --- |
| `search_needed` | Span này là một nhu cầu nguồn được model chấp nhận, có proposition cụ thể | candidate case đã được tìm thấy hoặc đúng identity |
| `no_search_needed` | Phần được chọn đã xét và không cần tạo nhu cầu tìm nguồn theo phán đoán model | Tất cả paragraph chưa đọc cũng không cần nguồn |
| `need_more_context` | Chưa đủ evidence để chốt, cần đọc thêm | Tự động coi phần đó đã xét xong hoặc một nhãn âm |

Hai quyết định kết thúc phải chọn một literal source ref hoặc quote theo contract. Host resolve về nguyên văn/offset thật. Quote sai/không duy nhất không trở thành nguồn hợp lệ chỉ vì gần giống. Supports có role `attribution/citation` bổ sung ngữ cảnh; nhận support hoặc preview không tự settle văn bản đó.

Ví dụ cần tìm là một nguyên tắc query case viện dẫn từ một authority. Câu “đơn này được nộp ngày…” thường là background. Nhưng một list câu hỏi có thể là **legal test**, dù hình thức trông giống câu hỏi facts; model phải đọc câu dẫn và phạm vi quotation mới phân biệt được.

### 8.2. Từ raw tới source gate

Host chia visible source thành các refs có thể chọn: đoạn/câu/list/citation cues và một số remaining-visible refs. Model trả ref/quote cùng decision, attribution, reason và context flags. Host kiểm ref có được offer, quote khớp, span/source đúng, không đánh lại phần đã xử lý trái contract. Kết quả canonical vào `source_gate`.

Một source need có thể mang proposition và supports. Frozen search text dùng **proposition + typed citation/group-member additions** theo contract active; không dùng reason do model viết thay nguyên văn query. `attribution` là nhận định model, không được host provenance validator chứng nhận là đúng người nói.

`remaining_visible` chỉ trỏ các khoảng còn lại của paragraph đang thấy; nó có thể là nhiều khoảng. Trong batch hiện tại, dùng nó cùng positive ref chồng lấn sẽ bị reject toàn batch. Nó chưa có nghĩa “phần bù sau khi trừ các positive items khác trong chính batch này”. Đây là nguồn của6 malformed turns trong pilot survey.

### 8.3. Tự chuyển vùng và xin thêm context

Khi bước tiếp theo chỉ là đi tới vùng query case còn việc xác định được, host cấp thẳng vùng đó. Không cần tốn thêm một lượt model chỉ để bấm “next”. Logical paragraph scope được giữ riêng với offered packet window.

`need_more_context` tạo request bền trong state. Host chọn vùng trước/sau để đáp ứng; chưa nhận receipt không đánh dấu fulfilled/delivered, chưa có decision accepted không đánh dấu assessed. Request lặp trên cùng evidence bị guard; evidence/target thực sự mới vẫn được phép.

Unresolved context placeholder có thể được thay bằng các accepted primary decisions phủ đủ vùng với đúng lineage/ref/revision/request generation. Không lấy skip, support hay delivery để tự giải quyết semantic need. Điều này xử lý stale parent treo sau khi các child đã được đánh giá, không tự đoán model đã hiểu pháp lý.

### 8.4. Browser và quyền model

| Tool | Model dùng để làm gì |
| --- | --- |
| `assess_source_need` / `assess_source_needs` | Đánh giá một hoặc tối đa3 independent spans |
| `read_survey_region` | Mở interval nguyên văn được offer, kể cả continuation/read refs |
| `show_survey_page` | Xem trang map/hidden/needs khác |
| `show_source_need_details` | Mở proposition/revision/support/member page của need |
| `skip_source_region` | Chủ động bỏ qua interval, ghi lý do; không tính assessed |
| `skip_before_survey_region` | Bỏ qua phần trước một vùng được chọn theo contract |
| `reopen_source_region` | Mở lại vùng ẩn/đã xử lý; đọc lại không tự revise decision |
| `select_source_group_root` | Ghim một approved unconsumed need khi đi qua trang khác |
| `group_source_needs` | Xác nhận các needs thuộc cùng source decision theo evidence |
| `revise_source_need` | Sửa/rút approval theo contract; consumed need tạo revision/fork và giữ lịch sử |
| `choose_source_span` / `read_source_context` | Chọn canonical suggestion hoặc đọc context cho draft cần phục hồi |
| `defer_source_need` / `defer_approved_source_need` / `resume_approved_source_need` | Tạm hoãn hoặc tiếp tục theo eligibility; chưa xong không thành completed |
| `complete_source_survey` | Model chốt pha survey với lý do |
| `resume_source_survey` | Mở lại survey tại safe boundary để thêm/sửa nhu cầu |

Tool chỉ xuất hiện khi eligibility/state cho phép. Ví dụ root hiện tại không được offer để pin lại no-op; grouped/consumed/revised refs không tự được dùng như root active. Một trang browser trống không tự là hoàn tất survey.

Model-controlled được chốt dù còn unread/unresolved/skipped query case; output phải giữ partial scope trung thực. Nếu nó muốn đọc100% query case, host vẫn phải hỗ trợ. `full_coverage` là chính sách khác, không nên mô tả model-controlled như bắt buộc đọc hết hoặc bắt buộc chốt sớm.

### 8.5. Grouping: tiết kiệm search nhưng không được gộp sai nguồn

Host có helper grouping exact citation theo policy và model có tool group. Group giữ member provenance, text và revision; một root không xóa các member decisions. Cùng citation/surface wording không tự chứng minh hai quotation blocks dùng cùng legal scope; grouping cơ học đúng contract vẫn cần kiểm semantic.

Pilot vừa rồi không có action model `group_source_needs`; chỉ có một grouping tự động ở Cote. Số58 permit không nên được diễn giải thành58 distinct authorities. Ngược lại, không tự gộp mọi nhắc lại cùng từ khóa: phải kiểm chúng có chỉ cùng decision và phạm vi evidence hay không.

## 9. Chốt survey, permits và revisions

Sơ đồ trạng thái đơn giản cho nhánh controlled; không vẽ hết các nhánh lỗi/STOP và các mode legacy:

```mermaid
stateDiagram-v2
    [*] --> Survey
    Survey --> Retrieval: complete_source_survey + seal closure
    Retrieval --> CandidateList: search permit + shortlist
    CandidateList --> CandidateReview: open_candidate_passages
    CandidateReview --> CandidateList: return hoặc final not_select
    CandidateReview --> IdentityCheck: request_identity_check
    IdentityCheck --> CandidateList: conclude_candidate
    CandidateList --> Retrieval: conclude_search_query
    Retrieval --> Survey: resume_source_survey tại safe boundary
    Retrieval --> Final: finish khi policy cho phép
    Final --> [*]
```

`complete_source_survey` không chỉ đổi tên phase. Host normalize nguồn, kiểm raw/hash/offsets/supports, chạy grouping/embedding-fit policy, refresh revisions rồi freeze một **closure**.

Closure chứa bản quyết định/member/query text và hash, coverage lúc chốt, survey revision và embedding-profile/tokenizer binding. Retrieval chỉ dùng approved unconsumed permits của closure phù hợp. Model không tự sửa query bằng reason/issue mới sau khi permit đã khóa.

Nếu approved group quá lớn cho rendered embedding cap, host partition theo members và kiểm lại. Nó không tự truncate một proposition để biến nó thành query vừa cap. Nếu một proposition riêng vẫn không fit, need giữ unresolved theo policy. Như vậy embedding-fit PASS chỉ chứng minh giới hạn token, không chứng minh proposition có đủ điều kiện pháp lý.

Một query đã dùng member thì member được ghi **consumed** với snapshot. Nếu sau đó cần sửa, resume survey tạo revision/fork phù hợp; query cũ không bị ghi đè. Ví dụ group X+Y đã search, revise Y không cho phép âm thầm thay X/Y trong query lịch sử hoặc tìm lại X miễn phí như query mới.

Đóng survey có thể có0 permits và vẫn không có nghĩa query case chắc chắn không viện dẫn án nào; nếu đọc chưa đủ thì scope phải partial. Quay lại đọc raw không tự sửa hoặc tái chạy một consumed need.

## 10. Retrieval và rerank — cần đọc đúng nhánh active

### 10.1. Model chọn permit, host tạo query

Tên public tool vẫn là `search_cases_by_issue`, nhưng ở nhánh source-bound hiện tại model chỉ chọn `source_need_ref` hợp lệ. Host lấy frozen query text tương ứng và dịch thành action nội bộ `search_corpus`. Model không tự viết một issue mới rồi gửi thẳng vào corpus ở bước này.

**Dù lớp tên `DualSearch`, profile hiện tại chỉ chạy một branch `source`.** Nhánh legacy non-source-bound mới chạy issue + verbatim. Kế hoạch dual-query trước đây và tên module không phải bằng chứng current run có hai queries.

### 10.2. Ngoại lệ: host exact citation fast path

Khi survey-first bật CitationLookup, host thử exact citation trước hybrid. Điều kiện hẹp gồm:

- Có đúng một typed citation support theo policy; canonical bytes/hash được kiểm, không có conflicting citation trong anchor.
- Citation khớp duy nhất với **self-citation** của candidate case trong structured opening/header, gồm Citation/Date/Docket theo quy tắc parser.
- candidate case không phải query case; nguồn thuộc corpus đã khóa; một số model-confirmed groups không dùng fast path.

Nếu đạt, host ghi `selection_origin=host_exact_citation`, tự resolve query và ghi select; không cần embedding/rerank/candidate-review model cho query đó. Final host matches được verify trước khi union vào prediction.

Đây là ngoại lệ rõ ràng với câu “model quyết định mọi identity”. Nó là policy dựa trên provenance/structured identity, không phải model suy semantic bridge. **Không suy chỉ vì capability có trong code mà pilot đã dùng nó.** Corpus bị che tên/header không đủ có thể không có fast-path match nào; khi không đạt thì đi nhánh thường.

### 10.3. Hybrid: ba kênh tìm kiếm làm việc song song về ý nghĩa

| Kênh | So query với gì? | Vai trò |
| --- | --- | --- |
| Case BM25 | Text cấp toàn án | Bắt tên/citation/thuật ngữ phân bố trong án |
| Passage BM25 | Từng passage | Bắt cụm từ đặc trưng ở vùng ngắn |
| Dense passage | Vector query với vectors corpus | Bắt tương đồng biểu đạt/ngữ nghĩa |

Cả ba dùng cùng locked source query ở active profile. query case bị loại khỏi candidates. Mỗi kênh đóng góp tối đa100 best-case leads theo policy; dense exact scan có cap tối đa4.096 passage hits rồi collapse về best hit/case. Đây là exact scoring trong phạm vi truy vấn có cap, không là cam kết thấy mọi passage/case có liên quan.

Host gộp rank ở **cấp án** bằng Reciprocal Rank Fusion:

`score(candidate case) = Σ_channel 1 / (60 + rank_channel(candidate case))`

Một candidate case có nhiều passage trong một kênh không được cộng vô hạn thành nhiều phiếu case. Kênh không có candidate case đóng góp0. Active case pool tối đa50 candidate case. Không cộng raw BM25 score trực tiếp với cosine score vì hai thang khác nhau.

Code còn có RRF giữa query branches ở `DualSearch`. Với **một source branch**, tầng này không tạo ra lợi ích hai-query; nó giữ thứ tự case ranking đã có.

### 10.4. Từ pool án tới passage shortlist

Host lấy passage leads có source/open-ref/span từ các channels của case pool. Dedupe cùng `(case, source hash, span)`. Nếu một case không có passage lead, có fallback case-local BM25 tối đa2 hits. Hệ thống không chấm tất cả passages của mọi case trong corpus bằng reranker.

Reranker nhận query nguyên văn đã khóa và từng candidate passage. Model `Qwen/Qwen3-Reranker-0.6B` chạy L4, internal batch8, pair context limit8.192 tokens; quá cap bị reject thay vì silent truncate. Kết quả được sắp theo score rồi các tie-breakers đã định.

**Giữ top10 passages trên toàn pool**, không phải top10 cases. Nếu một candidate case chiếm3 passages thì ba chỗ trong top10 có thể thuộc cùng candidate case. Sau grouping, distinct candidate case model được review có thể ít hơn10. Vì vậy có hai cửa giảm recall riêng: pool50 cases và retained10 passages.

Reranker request có hash của exact query/documents/settings và journal admission/submission/result. Kết quả usable được reuse theo binding; admitted-without-result không tự gọi lại miễn phí. Reranker score chỉ xếp ưu tiên evidence, không biến thành nhãn select.

### 10.5. Cards model thấy khác ranking nội bộ

Trong current passage review, candidate IDs được sort **theo case ID** để render, tối đa5 cards/trang. Rerank score không được đưa vào model view. Vì vậy “candidate case đứng đầu trang model” không nhất thiết là candidate case có rerank score cao nhất.

Model có thể mở candidate case trên trang đầu ngay, không bắt buộc survey hết cards trước khi đọc. Trước khi chốt **lượt tìm**, nó phải được giao đủ mọi trang shortlist cards. Đây là điều kiện khác với “phải đọc raw và kết luận hết mọi candidate case”.

<a id="11-đọc-b-và-kiểm-identity"></a>

## 11. Đọc candidate case và kiểm identity

### 11.1. Mở ứng viên là đọc evidence, chưa phải chọn

`open_candidate_passages` chỉ nhận candidate-ref được offer trên trang. Host dựng packet có query case anchor/supports và nguyên văn candidate case từ retained passages được nhóm theo source order; vùng quanh passage thường mở rộng±180 byte, merge các vùng chồng nhau. Opening/identity context khoảng900 byte và literal self-identity clues có thể được kèm.

Nếu không vừa payload thì có continuation theo vùng/candidate đó; không tự coi phần chưa giao là model đã đọc. Model chọn đọc sâu tới đâu, không cần đọc toàn candidate case hay mọi passage để chọn nếu evidence đã đủ.

Trong survey-first hiện tại, candidate case đã có final conclusion trong lượt tìm bị loại khỏi open choices và host cũng chặn mở lại. Một generic tool description cũ còn nói completed candidates có thể revisited; khi review phải dùng eligibility/host guard thật của nhánh active.

<a id="112-những-công-cụ-b-thường-dùng"></a>

### 11.2. Những công cụ candidate case thường dùng

| Tool | Tác dụng | Điều dễ hiểu nhầm |
| --- | --- | --- |
| `open_candidate_passages` | Mở raw candidate case từ card được offer | Không tự tìm toàn corpus lại |
| `continue_raw_evidence` | Đọc tiếp region đang bị chia/cursor còn dở | Không phải kết luận candidate case |
| `read_candidate_identity` | Đọc opening/preamble có clues tự định danh của candidate case | Header literal không tự chứng minh candidate case đúng là source query case cần |
| `read_passage_attribution` | Đọc context quanh passage candidate case, khoảng±1.200 byte theo target | Host không tự phán speaker/quotation scope; có reread khi context cũ vắng current packet |
| `read_query_citation_context` | Đọc query case quanh anchor, khoảng±1.200 byte | Không tự sửa frozen search query/consumed decision |
| `read_case_passages(focus)` | Case-local BM25 trong candidate case đang mở, focus ít nhất2 từ, limit3 | Không global retrieval/embedding mới |
| `revisit_case_passage` | Chủ động đọc lại hit candidate case đã nhận | Không được tính là new coverage |
| `return_to_candidates` | Rời candidate case, giữ cursor/pending rồi xem candidate case khác | Pending không trở thành final not_select |
| `request_identity_check` | Freeze packet cho câu hỏi định danh cuối | Chưa commit select ngay ở lượt request |
| `conclude_candidate` | Ghi final decision của query–candidate case hiện tại | Conclusion khóa một lần cho cặp query–candidate |

Không có bước bắt buộc model gọi `assess_passages` từng passage trong active passage-review; nhánh cũ đó bị từ chối. Đừng dùng flow M6 cũ “xem hết trang → set priorities → assess từng passage” để giải thích pilot current.

### 11.3. Tại sao phải kiểm identity riêng?

Một passage trong candidate case có thể đang trích C. Nếu query case cũng trích C, wording giữa query case và candidate case sẽ giống nhau nhưng chưa chứng minh query case dùng candidate case. Tương tự, tên/citation thấy trong body candidate case có thể là candidate case đang nhắc tới, không phải tên của candidate case.

Model cần phân biệt ba vai trò evidence:

1. **query case authority:** query case đang nói đến authority/decision nào?
2. **candidate case self-identity:** Evidence nào nói candidate case chính là decision đó?
3. **candidate case rule:** candidate case có nguyên tắc/quotation/lập luận phù hợp ở đúng vai trò không?

Host kiểm các refs là current/received, đúng source/hash/text và vai trò query case / candidate case. Các giới hạn đó không thay cho phán đoán cùng decision, attribution hoặc legal reliance của model.

### 11.4. Lượt identity cuối hoạt động ra sao?

Khi identity-enabled, candidate view thường chỉ cho kết luận trực tiếp **not_select**. Nếu muốn select, model gọi `request_identity_check` bằng refs của ba vai trò. Host freeze packet và lượt tiếp chỉ mở action kết luận identity.

| Nhãn identity model trả | Mapping active |
| --- | --- |
| `same_decision` | `select`, kèm `confirmed_identity` |
| `different_decision` | `not_select`, lý do different decision |
| `insufficient_evidence` | `not_select`, lý do insufficient identity |

Model giải thích bridge từ query case authority tới candidate case self-identity, dùng evidence đã chọn. Sau final conclusion host tự quay lại candidate cards trong survey-first. Một candidate case có thể có conclusion trong query1 và được xét độc lập ở query2; đây không phải một nhãn bất biến toàn corpus.

Current Engine bật `model_attribution/model_support`; shared aggregate không áp lại regex witnessed-identity như một cổng bắt buộc trong đường model này. Vì vậy không nên mô tả host có rule cứng bảo đảm mọi select model là đúng identity. Exact citation fast path ở mục10 là đường riêng.

## 12. Selection và hoàn tất query/run

<a id="121-kết-thúc-một-query-tìm-nguồn-khác-với-kết-thúc-a"></a>

### 12.1. Kết thúc một query tìm nguồn khác với kết thúc query case

Model dùng `conclude_search_query` khi đã thấy đủ shortlist cards. Nó được giữ candidate case chưa đọc/chưa kết luận là pending; query có thể **partially_resolved**. Không bắt buộc đọc hết mọi candidate case mới được đi tiếp, nhưng không được biến các candidate case pending thành negatives đã xác minh.

Sau conclusion host quay về hàng chờ query case/permit và xử lý nhu cầu tiếp theo. Khi không còn approved unconsumed needs, không có active query chưa concluded và đã có survey closure, host mới cho phép `finish_case_review(complete_policy)` theo current policy.

Điều kiện kết thúc là policy trạng thái; một query partial vẫn phải mang thiếu sót vào báo cáo. “Đã gọi finish” không tự biến toàn bộ coverage/evidence thành full.

### 12.2. Selector làm gì?

Selector dùng accepted active assessments/selection state để lấy unique candidate case đủ điều kiện. Nó không lấy top rerank làm prediction và không mặc định gọi thêm một selector LLM. Host exact citation selections được verify và union theo đường riêng.

Số candidate case được chọn là biến thiên, có thể0. Khi có0 phải phân biệt **đã hoàn tất và prediction=[]** với **chưa có quyết định cuối nên prediction=null**.

| Trạng thái | Cách hiểu |
| --- | --- |
| Retrieval hit | Có lead trong pool, chưa có đánh giá |
| Pending candidate | Chưa final; card có thể ghi default `decision=not_select` nhưng status vẫn pending |
| Final `not_select` | Model đã kết luận trong query–candidate case đó; lý do có thể different decision hoặc insufficient identity |
| Accepted `select` | Có positive decision qua contract, chưa tự chứng minh gold đúng |
| `partially_resolved` query | Đã chốt lượt tìm nhưng còn evidence/candidates chưa giải quyết |
| `prediction=null` | Không có validated final prediction để chấm như một lời đáp hoàn tất |
| `prediction=[]` | Có final prediction rỗng theo policy, không đồng nghĩa null |
| `partial_supported_cases` | Diagnostic các candidate case đã có support khi dừng; không tự là final prediction |

STOP/error trước validated final thường giữ prediction null và báo partial diagnostics. Một số terminal/partial paths có selector hợp lệ giữ validated selection với partial status. Phải đọc `stop_reason`, `review_status`, `selection_status`, scope và prediction cùng nhau, không gom mọi run chưa full vào một nhãn.

Fallback baseline trong thiết kế M5/M6 cũ không có nghĩa active CM4 luôn trả một topK dự phòng khi lỗi. Đường thực thi thực tế và selector hợp lệ của run quyết định; thiếu final không được giấu bằng cách chỉ báo union candidates/selects tạm.

## 13. Ledger, runtime, repair và dừng/khôi phục

### 13.1. Trạng thái nào là nguồn sự thật?

`session/events.sqlite3` là ledger append-only. Manifest ghi packet/source/schema/aliases/binding của request. Context/state hiện hành được dựng từ event history, không lấy một bản cache model note làm nguồn sự thật.

| Event | Ý nghĩa |
| --- | --- |
| `run_created` | Khóa identity/config của run |
| `request_admitted` | Đã dành ngân sách/ghi packet, chưa chứng minh model đã nhận |
| `request_result` | Reply/receipt, trạng thái, raw JSON, usage và received-response flag |
| `action_started` | Host bắt đầu action đã được chấp nhận |
| `action_result` | Kết quả action, context/state và assessments mới |

SQLite writer lock tránh nhiều writer; commit bền xảy ra trước cập nhật projection RAM. Nếu apply projection lỗi sau commit, runtime bị invalidate và có thể rebuild. Public state/context views được tách rời để caller không vô tình sửa cached state.

### 13.2. RuntimeSnapshot cải thiện việc gì?

Trước đây compile có thể đọc/giải mã/quét nhiều lần toàn bộ ledger ngày càng dài. Runtime hiện tại full replay khi khởi động hoặc cần rebuild, sau đó đọc **suffix events mới** và cập nhật indexes cho requests/receipts/source/query/repair/navigation. Compile frame dùng lại phần projection/source verification phù hợp dependency trong một operation.

Nó tiết kiệm việc của host. Nó không tự giảm số lần model được gọi, không thêm semantic memory vào model và không cho phép bỏ fresh source/hash checks. Fingerprint/cache key phải bao gồm đủ context/span/policy/tokenizer/source dependencies; preview không publish state thử fit.

### 13.3. Được đọc, được xét và được chọn là các mốc khác nhau

```text
source tool đã mở
  → có trong packet preview
  → request admitted
  → có receipt received_response: delivered/exposed
  → model decision được host accept: assessed/screened query case
  → source permit được search
  → candidate case được mở và đánh giá
  → candidate case được select
  → selector tạo validated prediction
```

Một bước trước không tự chứng minh bước sau. Read lại cùng bytes không tăng new coverage; hai windows chồng nhau phải lấy union, không cộng độ dài thô. Skipped/unread/support text không tự thành assessed. Model labels vẫn là labels model, không phải human gold.

### 13.4. Repair không phải retry miễn phí

- Sai schema/ref/batch có receipt và usage. `cm4-repair-v2` cho correction có phạm vi theo tool/error/actual evidence/invalid input; đổi reason hoặc ref alias không reset guard.
- Cùng batch lỗi lặp có thể chuyển fallback đánh giá đơn; lỗi không có fallback lặp đi tới terminal rejection. LoopGuard warn không mở lại hard repair guard vô hạn.
- Nếu provider kết thúc vì `length`, không parse/execute JSON bị cắt. Telemetry rõ của batch có thể cho policy giảm maximum3→2→1 và tạo request recovery mới có accounting.
- Repair kiểm được protocol, không bảo đảm model giữ ý nghĩa quyết định. Live [99] là ví dụ model sửa batch overlap rồi đổi facts thành search_needed.

Quote recoverable/safe formatting differences có route chọn canonical suggestions theo policy; không fuzzy autoaccept để đổi nguồn, phủ định, tên hoặc ý pháp lý.

### 13.5. STOP và call pending

Host kiểm STOP trước admission, sau admission/trước send, và sau reply/trước action. Nếu call đã gửi, STOP không tự cancel call đó; transport tiếp tục chờ receipt rồi host ngừng ở boundary. Một reply đã nhận nhưng action chưa executed phải được báo đúng, không coi như đã tiến triển semantic.

CM4 live dùng `wait_seconds=None`, poll **cùng Modal call** thay vì hết một fixed host deadline rồi gửi lại. Tuy nhiên worker deployment vẫn có startup timeout900s/execution timeout120s, các RPC có poll intervals, và shared transport entrypoints khác có default wait riêng. Không nói mọi timeout đã bị xóa.

**Poll cùng call trong một process không phải automatic recovery sau khi process bị tắt.** Vòng run có thể tiếp tục durable pending action chưa thực thi theo contract. Với persisted in-flight/active-action không rõ receipt, Engine recovery ghi interrupted/unknown rồi dừng, không tự reattach/resend provider call. Call ID/transport state chưa được persist ở mọi boundary nên không hứa resume sẽ tự tìm lại GPU job.

Khi binding/root/settings/source thay đổi, không ép resume namespace cũ hoặc sửa fingerprint trong plan. Giữ run cũ để audit và prepare mới. Không xóa ledger/receipts nhằm “reset budget”.

## 14. Đo hiệu năng và chất lượng đúng tầng

### 14.1. Chi phí thời gian

| Khoản | Bao gồm | Không được nhầm với |
| --- | --- | --- |
| Local compile | Đồng bộ state, lấy source, projection, schema/catalog, tokenizer/fit, manifest/admission | Toàn thời gian model suy luận |
| Controller transport wait | Truyền nhận, queue/schedule/cold start/polling và thời gian xử lý từ phía worker | Chỉ GPU compute |
| Provider-reported latency | Worker/provider báo thời gian xử lý theo receipt | Toàn wall-clock của run |
| Retrieval/tool elapsed | Embedding RPC, BM25/dense, rerank, đọc nguồn, lưu journal | Số controller turns |
| Wall-clock | Mọi stage từ đầu tới cuối theo boundary đã nói rõ | Tổng đơn giản các counters có thể chồng scope |

Trong pilot lỗi trước đó, wait controller khoảng3.440s còn compile khoảng82s; đó là bằng chứng bottleneck controller ở **run ấy**. Trong survey mới,142 calls dùng khoảng3.900s transport và4.019s từ admission đầu tới closure. Phân tích tiếp cần giảm các lượt đọc/đánh giá vụn và input lặp, đồng thời giữ đúng legal context.

Ít token một packet chưa chắc latency nhỏ hơn: output length, GPU queue, cold start, cache/prefix và số lượt cũng ảnh hưởng. Dừng sớm ở82% không được so như tiết kiệm hơn run hoàn tất100% mà không nói khác workload.

### 14.2. Token/request accounting

Theo dõi riêng controller, embedding và reranker; tính cả malformed/recovery/retry/unknown. Source-byte coverage là chỉ số khác token input. Input còn chứa instructions/metadata/catalog, không chỉ nguyên văn.

`admitted_*` là budget đã dành trước send. `reported_*` là số từ receipts biết được. `charged_input_tokens` dùng max(admitted,reported), còn output không biết có thể charge full cap để quản lý ngân sách bảo thủ. Đây là **host accounting**, không tự là invoice provider.

Một pending admission chưa có result vẫn chiếm requests/admitted input; `unknown_receipts=0` không chứng minh mọi admission đã xong, vì pending chưa được ghi thành explicit unknown receipt. Ví dụ snapshot T276 pending có276 admissions nhưng275 receipts.

### 14.3. Chất lượng phải đo bằng funnel

```text
Nguồn query case thật sự cần tìm
  → survey có giữ đúng need/đủ proposition không?
  → hybrid pool có đúng candidate case không?
  → passages được rerank/retain có giữ candidate case không?
  → model có nhận cards và mở đúng candidate case không?
  → có đủ query case authority/candidate case self-identity/candidate case rule không?
  → identity/conclusion có chọn đúng không?
  → final selector có xuất đúng prediction không?
```

Mỗi mũi tên có thể làm mất kết quả. Không dùng retrieval recall để kết luận selection tốt, hoặc dùng schema/ref/hash PASS để kết luận identity đúng. Gold ngoài pool vẫn là false negative ở đánh giá end-to-end; query lỗi không tự biến mất khỏi denominator.

Evaluator hiện có nhánh **freeze** trước khi đọc evaluator gold, kiểm terminal run/admissions và hash artifacts, rồi score funnel/final theo dữ liệu đã freeze. Không freeze run còn in-flight như thể hoàn tất. Labels identity của model không biến thành gold. Precision/recall/F1 phải kèm prediction availability, completeness, split/cohort và chi phí thực tế.

M7/holdout là protocol riêng; không tự lặp chỉnh model trên holdout hoặc suy kết quả một discovery query ra toàn COLIEE. Tài liệu này không chấm gold mới.

## 15. Đi theo một ví dụ thật: 021095.txt

Nguồn raw48.635 byte; paragraph domain của survey48.346 byte. Hash `a2d761afdaad90294cd8cc595dee8c3d2229902c8b0b0570beea04b6be2da3bf`. Các ví dụ sau lấy từ nguyên văn thật và action/closure đã lưu, không phải đoạn án tự nghĩ.

### 15.1. Kết quả vận hành survey

Survey T01–T142 kết thúc bằng `complete_source_survey`, closure seq557. Có136 success +6 malformed,135 accepted batch assessments +1 closure. State có58 approved,1 grouped,142 screened,1 superseded. Assessed/exposed48.346/48.346 byte; skipped/unassessed0. Model không gọi semantic grouping tool; grouping quan sát là host exact-citation path.

Controller survey dùng794.926 input/27.818 output token; input/request min2.917, median5.450, max7.451. Chưa chạm cap8.500. Thời gian từ admission đầu tới closure khoảng67 phút. Đó là chi phí survey, không phải chi phí hoàn tất query case với58 search needs.

### 15.2. Một gói nguồn đúng cần giữ gì?

Ở [73], Cote đưa ra ba câu hỏi: thông tin đã có trước cross-examination chưa; có relevant không; có gây serious prejudice không. Một gói tốt có thể giữ đầy đủ test và citation để tìm đúng source, không nhất thiết ba query riêng.

Run thực tế giữ phần dẫn + câu hỏi1 trong root `[35751,36035)`, thêm câu justice và citation `124 F.T.R. 251`; T096 lại gán câu hỏi2/3 `[36035,36292)` thành facts/no_search. “Đã xét hết bytes” vẫn đúng về state, nhưng nội dung legal test trong query thiếu.

Ở [75], Eli Lilly cũng chỉ giữ criterion a interests of justice trong `[37044,37126)`, còn b assist the Court và c serious prejudice `[37126,37285)` bị T101 loại. Citation/source vẫn có thể tìm được, nên chưa suy ra case-level gold miss; đây là lỗi giữ đơn vị suy luận.

### 15.3. Query gãy do cửa sổ đọc + model chấp nhận

T125 cấp window `[43949,44973)`. Model chọn query `[44650,44973)` kết thúc “could have be” ở [95]. T126 phần tiếp `[44973,45046)` bắt đầu “en made available…” lại bị gọi là facts. Host không embedding-truncate đoạn này; model chọn đúng ref fragment đã được offer. Nội dung Hargrave đầy đủ còn ở query [21], nên lỗi cục bộ không chứng minh source mất hoàn toàn.

### 15.4. Sửa batch nhưng thay đổi ngữ nghĩa

T130/T132/T134 ở [99], model chọn nguồn Lemieux và no-search phần facts, nhưng remaining-visible chồng positive nên batch bị reject. Sau repair, T135–T137 lần lượt approve ba câu application, trong đó có `[45890,45949)` “This issue is determinative of the appeal before me.” Query này không có legal proposition/citation mà reason phê duyệt mô tả.

Điều cần giữ là quyết định đúng khi sửa giao thức, không phải chỉ làm JSON pass. Host không nên tự phán facts hay tự chấp nhận batch lỗi; API/recovery/context cần giúp model thể hiện ý định rõ và không đổi nhầm.

### 15.5. Vai trò context và contract còn cần review

Các lượt tiếp T096/T101/T126 chủ yếu chỉ hiện residual text, thiếu lead-in authority/test vừa đọc. Browser needs vẫn ở offset0, không phải mặc định các needs gần vùng hiện tại. Đây là cơ chế quan sát được có thể góp phần làm model hiểu sai, chưa có controlled counterfactual chứng minh nhân quả.

Có15 approved actions dùng `signal_ref` nhưng canonical `signal=null`. Chỉ1/8 citation cues được yêu cầu thực sự vắng frozen query: T023 chọn cue `315 N.R. 175` cho `[7829,7999)` nhưng query riêng đó không giữ citation. Các cue khác phần lớn đã nằm trong primary/supports. Không chuyển mọi signal thành citation tự động; cần làm rõ round-trip contract.

Audit độc lập có toàn bộ refs/bytes/turns/reasons/query text. Nó chưa đánh giá semantic các candidate case được select trong retrieval, chưa tính gold precision/recall/F1. Chi tiết ở hồ sơ semantic audit trong phụ lục B.

## 16. Phần đã được và phần còn yếu

| Tầng | Đã có bằng chứng | Chưa được kết luận/điểm yếu |
| --- | --- | --- |
| Nguồn/M1–M2 | Corpus/token/provenance/mapping có artifacts, validator/audit lịch sử | Speaker/quotation/semantic boundaries không được bảo đảm chỉ từ parser |
| Index/M3 | Full ingestion/cache/Qdrant và BM25/hybrid có receipts kiểm kỹ thuật | Chưa tự chứng minh nguồn query case đúng hoặc final F1 tốt |
| Runtime/ledger | Incremental state, exact binding, preview/admission, recovery guards có regressions | Một phần pending provider state vẫn RAM; restart không tự reattach mọi call |
| Metadata/input | Compact projection, enum reuse, detail pages đã triển khai; live survey không context_unfit | Input vẫn lặp và context có thể mất lead-in; noninferiority chưa được chứng minh |
| Survey | Pilot đọc hết domain, giữ nhiều cụm authority quan trọng, nền/thủ tục phần lớn loại hợp lý | Cote/Eli Lilly thiếu criteria; facts thành needs; attribution sai; fragmentation và repair drift |
| Retrieval/rerank | Code và live journals có search/embedding/rerank theo profile | Top10 passages có thể thu hẹp distinct candidate case; need yếu kéo retrieval yếu; chưa có audit gold mới |
| Candidate/identity | Separate evidence roles, final identity turn, provenance gates | Model semantic identity cần đối chiếu nguồn/gold; chưa review3 selected cases của snapshot retrieval |
| Selection/evaluation | Selector/freeze/funnel contracts có code/tests | Incomplete run/partial selects chưa phải validated final prediction hoặc M7 |

**412/412 tests** của checkpoint metadata budget là320 CM4 +92 shared/evaluator trên binding đã lưu trong report. Đó là engineering evidence của bản khi kiểm, không phải412 câu hỏi pháp lý đúng, không phải current transport deployment đã xác minh và không chứng minh quality không giảm.

Ưu tiên sửa tiếp từ survey evidence: giữ active legal context ngắn khi chuyển residual; giữ đầy đủ proposition/test/conditions trong một need; tránh boundary cắt từ; làm rõ remainder/repair semantics; làm rõ signal/support contract. Đây là **đề xuất**, chưa được coi là đã triển khai chỉ vì được nêu trong tài liệu tổng hợp.

Không tự tăng controller model, chunk/reranker, output cap hoặc đổi policy grouping để che lỗi. Cần so những thay đổi này trên source thật và cùng packet/action conditions khi có thể; sau local gate mới xét live evidence.

## 17. Câu hỏi để review từng tầng

| Tầng cần review | Câu hỏi cụ thể | Evidence nên mở |
| --- | --- | --- |
| Source | Hash có đúng raw file? `[a,b)` là byte hay char? Marker bị nuốt không? | M0/M1 manifests, source parser, raw bytes |
| Passage | Child có map về đúng parent/neighbors? Cap gồm template/special tokens chưa? | M2 manifests, tokenizer lock, raw/token audit |
| Survey context | Model thấy câu dẫn/authority và điều kiện ở turn đó không? | Admission payload + manifest excerpts, không chỉ text toàn án |
| Survey decision | Reason có mô tả đúng selected span? Các phần khác của test nằm ở đâu? | Raw reply, canonical gate và closure query/support |
| Batch/repair | Có overlap? Sau correction model có đổi semantic decision không? | Failed raw reply + repair receipt + accepted next action |
| Closure | Query text/hash đúng member revisions và embedding binding? | Closure/permit snapshots, consumed/fork history |
| Retrieval | Source need đúng chưa? candidate case mất ở case pool hay passage shortlist? | Capture/embedding/reranker journals, evaluator funnel |
| Candidate | Card đã giao chưa? Raw candidate case đã nhận chưa? candidate case có đang trích C không? | Card page receipts + current query case / candidate case excerpts |
| Identity | Có query case authority/candidate case self-identity/candidate case rule bridge, có counterevidence không? | Identity packet và final conclusion |
| Selection | Pending default bị đếm nhầm thành negative? Select tạm có bị gọi final không? | Query candidate status, state final/partial diagnostics |
| Cost | Có tính failed/retry/unknown? Thời gian chờ do GPU hay host compile? | Receipt usage + timing scopes + admission/result counts |
| Recovery | Cùng call đang chờ hay call mới? Binding thay đổi chưa? | Submission/result receipt, code/profile/source hashes |

Cách review thực dụng: chọn một nhu cầu nguồn, đi ngược từ frozen query về decision/raw source; rồi đi xuôi từ search pool tới candidate case/identity/final. Sau đó mới tổng hợp số lượng. Đừng bắt đầu bằng tổng token hoặc số select rồi suy các bước giữa đã đúng.

## 18. Đọc artifact theo thứ tự nào?

| Artifact | Nên đọc để trả lời câu gì? |
| --- | --- |
| `plan.json` | Code/root/settings/options/model/tool/tokenizer binding nào đã được freeze? |
| `preview.json` | Packet đầu dự kiến trông thế nào, token count bao nhiêu? Đây chưa phải admission |
| `session/events.sqlite3` | Request nào admitted, reply/action nào thực sự có, state tiến triển thế nào? |
| `session/manifests/<request_id>.json` | Đúng nguồn/schema/canonical dispatch/aliases/frozen spec của lượt đó là gì? |
| Admission `payload` | Model thật sự thấy những gì, không thấy những gì? |
| Request result/raw reply | Model chọn gì, usage và malformed/length/error ra sao? |
| Action result/`cm_context` | Host thực thi và commit gì, khác với ý định chưa accepted của model không? |
| `embedding_events.sqlite3` và retrieval captures | Có bao nhiêu query embedding, pool/cost/binding và failed/unknown attempts? |
| Reranker journal/artifacts | Exact docs/query nào được chấm/giữ; có pending/reuse không? |
| `trace.jsonl` | Stage timings/heartbeat/STOP boundary, không thay ledger decision |
| `result.json` khi có | Final/partial/prediction/usage theo terminal state; file vắng không tự là failed selection |
| Review reports | Nhận định audit có refs/offsets để kiểm lại; không là gold mặc định |

Khi process còn sống, đọc SQLite URI `mode=ro` và consistent snapshot. Không dùng writer hoặc sửa DB để lấy báo cáo. `events` lưu `seq` trong cột riêng, JSON ở cột **`record`**; không có cột `body` như một số cách đoán schema.

Snapshot survey đã audit tới seq1090:276 admissions/275 results, survey closure seq557; pending T276 thuộc retrieval. Đây là mốc quan sát, không phải lời khẳng định call còn pending ở mọi thời điểm sau ngày viết. Không có `result.json` tại mốc đó. Hãy kiểm artifact mới nếu cần tình trạng hiện tại.

## Phụ lục A — Bản đồ code

Paths dưới đây tính từ root `G:\Git\coliee-case-retrieval`; các line anchors là snapshot khi viết, có thể dịch khi sửa code.

| Cần hiểu | Code nên đọc trước |
| --- | --- |
| Inventory/cohort/seal | [pipeline_v2/m0.py:133](G:/Git/coliee-case-retrieval/pipeline_v2/m0.py:133), `configs/m0.json` |
| Raw structure/UTF-8/markers | [pipeline_v2/source/core.py:20](G:/Git/coliee-case-retrieval/pipeline_v2/source/core.py:20), `:93`, `:260`; `configs/m1.json` |
| Passage split/mapping | [pipeline_v2/passages/core.py:8](G:/Git/coliee-case-retrieval/pipeline_v2/passages/core.py:8), `:77`; `configs/m2_passages.json` |
| Corpus embedding/index | `pipeline_v2/full_corpus/`, `configs/m3_full.json`, `sparse_bm25/index.py` |
| Hybrid channels/RRF | [pipeline_v2/full_search/hybrid.py:25](G:/Git/coliee-case-retrieval/pipeline_v2/full_search/hybrid.py:25), `:65`; [pipeline_v2/m6_hybrid.py:118](G:/Git/coliee-case-retrieval/pipeline_v2/m6_hybrid.py:118) |
| Tools nguồn/case-local read | [pipeline_v2/full_search/source_tools.py:103](G:/Git/coliee-case-retrieval/pipeline_v2/full_search/source_tools.py:103), `:433` |
| Entry point/effective options | [pipeline_v2/experiments/context_manager_v2/live.py:164](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/live.py:164), `:436`, `:521` |
| Outer loop/STOP | [context_manager_v2/live.py:286](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/live.py:286) |
| Engine compile/reply/execute | [context_manager_v2/engine.py:2770](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/engine.py:2770), `:2995`, `:3233` |
| Source decisions/query | [context_manager_v2/source_gate.py:50](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/source_gate.py:50), `:74`, `:155`, `:179`, `:430` |
| Survey closure/consume/browser | [context_manager_v2/survey_policy.py:193](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/survey_policy.py:193), `:222`, `:237`, `:294`, `:331` |
| Model view/ref alias | [context_manager_v2/model_view.py:118](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/model_view.py:118), `:161`, `:218` |
| Instructions/frozen renderer | [context_manager_v2/prompt_profiles.py:115](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/prompt_profiles.py:115), `:165`, `:196` |
| Bounded metadata/fit candidates | [context_manager_v2/survey_budget.py](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/survey_budget.py), `catalog_descriptor.py` |
| One-source/legacy dual search | [context_manager_v2/dual_search.py:51](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/dual_search.py:51), `:70`, `:96`, `:124` |
| Exact host citation match | [context_manager_v2/citation_lookup.py:91](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/citation_lookup.py:91), `:140`; `engine.py:250`, `:698` |
| Candidate cards/identity | [context_manager_v2/passage_review.py:309](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/passage_review.py:309), `:327`, `:452`, `:683`, `:730` |
| Query lifecycle | [context_manager_v2/query_review.py:106](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/query_review.py:106); `passage_review.py:790` |
| Incremental ledger projection | [context_manager_v2/runtime_snapshot.py:140](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/runtime_snapshot.py:140), `:198`, `:249`; `payload_planning.py` |
| Repair scopes | [context_manager_v2/tool_repair.py:114](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/tool_repair.py:114) |
| Shared ledger/accounting | [pipeline_v2/agent_harness/ledger.py:102](G:/Git/coliee-case-retrieval/pipeline_v2/agent_harness/ledger.py:102), `:194`, `:264`, `:335` |
| Controller render/send/wait | [pipeline_v2/agent_harness/modal_qwen.py:157](G:/Git/coliee-case-retrieval/pipeline_v2/agent_harness/modal_qwen.py:157), `:282`, `:309` |
| Final selector | [pipeline_v2/agent_harness/selection.py:78](G:/Git/coliee-case-retrieval/pipeline_v2/agent_harness/selection.py:78), `:90` |
| Freeze/funnel/score | [pipeline_v2/experiments/uncapped_probe/evaluator.py:60](G:/Git/coliee-case-retrieval/pipeline_v2/experiments/uncapped_probe/evaluator.py:60), `:164` |

`context_manager_v2/...` trong các dòng rút gọn là `pipeline_v2/experiments/context_manager_v2/...`, không phải thư mục cấp root. Đây là bản đồ đọc code, không yêu cầu reviewer đọc tất cả helper cùng lúc.

## Phụ lục B — Hồ sơ bằng chứng và snapshot

| Hồ sơ | Chứng minh/giải thích điều gì? | Không chứng minh |
| --- | --- | --- |
| [pipeline_v2/reviews/cm4_survey_semantic_20261125/REPORT.md](G:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_survey_semantic_20261125/REPORT.md) | Human audit59 positive/142 negative rows, raw actions và58 sealed queries; Cote/Eli/Hargrave/facts/repair/signal findings | Selected candidate case đúng gold hoặc toàn pipeline đạt F1 |
| Cùng thư mục: `summary.json`, `decisions.json`, `audit_survey.py` | Snapshot seq/turn/counts/source/query hashes và lệnh tái hiện audit read-only | Counterfactual model quality hoặc live rerun |
| [pipeline_v2/reviews/cm4_survey_budget_20261125/REPORT.md](G:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_survey_budget_20261125/REPORT.md) | Projection/fitter/descriptor implementation,412 local tests, seed-context packet measurement, preflight | Semantic noninferiority, current transport deployment pin |
| Cùng thư mục: `validation_final.json`, `prefix_measurements.json`, `preflight_final.json` | Exact binding/commands/counts của checkpoint khi kiểm | Plan/run hiện tại luôn cùng binding sau local edits |
| [pipeline_v2/reviews/cm4_host_stall_fixes_20261124/REPORT.md](G:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_host_stall_fixes_20261124/REPORT.md) | H1–H5 lineage/repair/attribution-read/quote/pin fixes | Mọi semantic citation được giải quyết |
| [pipeline_v2/reviews/cm4_context_request_20261124/REPORT.md](G:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_context_request_20261124/REPORT.md) | Lỗi lặp54byte và first-class context request/logical scope | Model luôn biết khi nào đủ context |
| [pipeline_v2/reviews/cm4_survey_read_fit_20261124/REPORT.md](G:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_survey_read_fit_20261124/REPORT.md) | Lỗi packet raw rỗng, exact rendered fitting | Mọi window đều là legal unit hoàn chỉnh |
| [pipeline_v2/reviews/cm4_incremental_runtime_20261124/REPORT.md](G:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_incremental_runtime_20261124/REPORT.md) | Suffix runtime/common-frame/input profile tests và local measurements | Speedup end-to-end hiện tại |
| [pipeline_v2/docs/M1_REVISION2_TEST_REPORT.md](G:/Git/coliee-case-retrieval/pipeline_v2/docs/M1_REVISION2_TEST_REPORT.md), `M2_PASSAGES.md` | Source/token/mapping engineering acceptance lịch sử | Ownership/legal-source accuracy toàn corpus |
| [pipeline_v2/docs/M3_FULL.md](G:/Git/coliee-case-retrieval/pipeline_v2/docs/M3_FULL.md), `M3_HYBRID.md`, `M3_SPARSE.md` | Full corpus/index/retrieval technical receipts | Final COLIEE quality |

Các hồ sơ là lịch sử có binding riêng. Không ghi đè run/sealed reports để chúng khớp code mới. Bản guide này tổng hợp chúng và ghi rõ chỗ chưa được kiểm, không thay thế receipt gốc.

## Phụ lục C — Lệnh kiểm local và vận hành

Các lệnh dưới đây chạy từ root repo bằng `.venv/Scripts/python.exe`. Chúng chỉ là hướng dẫn, không được tự hiểu là đã được thực thi lúc đọc tài liệu.

**Đọc help và snapshot/audit đã có, không inference:**

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m pipeline_v2.experiments.context_manager_v2.live --help
Get-Content pipeline_v2/reviews/cm4_survey_semantic_20261125/summary.json
```

`audit_survey.py` chỉ đọc source/SQLite nhưng ghi lại file summary/decisions trong review folder của nó. Muốn giữ nguyên snapshot audit đã bàn giao, đọc JSON có sẵn hoặc copy script sang output namespace mới trước khi tái hiện; không ghi đè một report đã được dùng làm bằng chứng lịch sử.

**Kiểm local không gọi model providers, có thể tạo artifacts tạm:**

```powershell
.venv/Scripts/python.exe -m unittest discover `
  -s pipeline_v2/experiments/context_manager_v2/tests -p 'test_*.py'
```

Bộ test kiểm protocol/state/fixtures và một số original-source/tokenizer cases; PASS không phải semantic/gold evaluation. Lệnh full suite ở đây cần dependencies và assets local phù hợp. Không cài/chỉnh dependency tự động để đổi kết quả test mà không báo.

**Prepare mới là local preflight, run có thể gọi provider:**

```powershell
$reviewRun = "cache/cm4-review-$(Get-Date -Format 'yyyyMMdd-HHmmss')"

# Local: đọc source/index/tokenizer, tạo plan/preview, chưa inference.
.venv/Scripts/python.exe -m pipeline_v2.experiments.context_manager_v2.live prepare `
  --run-dir $reviewRun `
  --reranker-function-id '<ID deployment reranker đã được xác minh>' `
  --survey-first `
  --catalog-profile compact_catalog_v1 `
  --instruction-profile phase_instructions_v1 `
  --survey-completion-policy model_controlled_v1 `
  --profile-timing

# AG/người dùng chỉ chạy sau khi prepare thành công và kiểm đúng binding.
# Lệnh này có thể gọi controller, embedding và reranker thật:
# .venv/Scripts/python.exe -m pipeline_v2.experiments.context_manager_v2.live run --run-dir $reviewRun
```

Không copy placeholder ID rồi mong đó là một lệnh live dùng ngay. Controller pin cũng phải khớp deployment đã xác minh; guide không tự xác minh/deploy worker. Không dùng namespace pilot cũ sau khi code binding đổi, không xóa STOP để né recovery, không resend admitted unknown.

Nếu muốn dừng một live run đã được giao, tạo `STOP` trong đúng run directory và đọc receipt/boundary sau đó; không suy process đã dừng chỉ vì file STOP tồn tại. Giữ toàn bộ chi phí và missing/unknown telemetry trong báo cáo cuối.
