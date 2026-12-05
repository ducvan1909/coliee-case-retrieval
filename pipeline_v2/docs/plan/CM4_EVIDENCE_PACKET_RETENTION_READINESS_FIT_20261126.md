# CM4: giữ evidence, kiểm điều kiện khóa và fit packet cuối

Ngày: 26/11/2026. Trạng thái: **đã triển khai, 82/82 local PASS; đã đo token/host, chưa inference/deploy hoặc semantic/F1**.

## Nghiệm thu local — 26/11/2026

Đã triển khai ba phần trong kế hoạch. **82/82 local PASS**, native replay/resume/unknown-no-resend và exact pinned-token fit đã kiểm; source binding cuối ổn định. [Report](../../reviews/cm4_evidence_packet_20261126/REPORT.md), [validation](../../reviews/cm4_evidence_packet_20261126/validation.json), [benchmark](../../reviews/cm4_evidence_packet_20261126/benchmark_summary.json).

Giữ refs 8/role–16 unique–8 scopes, display interval dedup giữ lineage, receipt-based readiness, ref-only frozen spec và durable return-to-draft nếu unfit; không thêm lượt model bắt buộc. Cùng raw evidence tăng33–44 input tokens trên benchmark. Gate host/token đạt trên samples; first-pass early p95 fail và confirmation40 samples đều giữ trong report. Không inference/deploy, không semantic/F1 claim. Không triển khai lại parser/prefix/cửa sổ đọc. Code binding đổi: prepare namespace mới trước run model tiếp; không resume namespace lịch sử đã seal.

## 1. Phạm vi được giao

Chỉ triển khai ba phần người dùng chọn:

1. Giữ evidence đã chọn theo ba vai trò query case context, candidate case identity, candidate case rule; không phụ thuộc ba `support_refs` gần nhất.
2. Kiểm việc nhận evidence, phần đọc còn thiếu và mức sẵn sàng trước khi khóa packet; xử lý cả bác vì thiếu evidence và bác có chứng cứ khác quyết định.
3. Khử trùng và fit bằng request thực tế; tránh tăng text, metadata, số lần tokenize, copy state hoặc quét lịch sử không cần thiết.

Không thay retrieval/reranker, shortlist/top-k, model, output cap, ngân sách input đã cấu hình, survey query case hoặc cách tổng hợp final. Không triển khai lại cách tìm identity theo cấu trúc đoạn, thay prefix 900 byte, thay cửa sổ attribution ±1.200 byte hay sửa parser quotation trong công việc này. Những điểm đó là vấn đề riêng; ba phần này không tự bảo đảm tìm được attribution đúng.

Không thêm verifier/model riêng hoặc lượt xác nhận bắt buộc cho mọi candidate case. Lượt identity cuối tiếp tục chỉ có `conclude_candidate`. Không tự chạy inference/deploy Modal. Nếu thực hiện sau này: Codex triển khai và kiểm local; AG/người dùng chạy provider theo phân công hiện hành.

## 2. Căn cứ trong checkout hiện tại

| Điểm hiện hành | Vị trí | Hệ quả cần sửa trong phạm vi này |
|---|---|---|
| Khi rời vùng bổ sung về passage, chỉ giữ ba supporting refs cuối | `passage_review.py::execute`, nhánh `continue_raw_evidence` | Evidence model muốn dùng có thể không còn được mang theo |
| Packet chỉ lấy `state.current_records` của lượt xin khóa | `passage_review.py::execute`, nhánh `request_identity_check` | Ref đã nhận từ trước nhưng không còn current không được chọn trực tiếp |
| Phân vai trò bằng vùng byte, không phải kiểm đầy đủ ngữ nghĩa | `passage_review.py::_identity_role_refs` | Có ba danh sách ref không chứng minh lời dẫn/citation đã đủ |
| Có thể `not_select` trước identity packet | `passage_review.py::compile_view/execute` | Cần phân biệt bác do thiếu evidence với bác dựa trên chứng cứ khác quyết định |
| Tiền kiểm packet đếm bản canonical `_identity_view` | `passage_review.py::execute` | Chưa dùng cùng representation với request đã project/compact/freeze |
| Review thử các byte limit 5000/3000/1800/900/450/180 | `engine.py::prepare` | Tránh dựng lại phần bất biến và đếm lặp cùng packet; frozen packet không đổi theo byte limit |
| `_pack_payload()` và `InputPolicy.prepare()` là hai bước riêng | `engine.py`, `prompt_profiles.py` | Fit cuối phải tính instructions/header/chat template thực tế, không chỉ wire body |
| `StateView` deepcopy từng collection getter | `runtime_snapshot.py::StateView` | Không gọi `state.catalog` hoặc `state.current_records` bên trong loop ref |
| Đã có `CompileFrame`, memo và receipt-based delivered coverage | `payload_planning.py`, `runtime_snapshot.py`, `passage_review.py::delivered` | Tái dùng, không dựng hệ cache/lịch sử thứ hai |

Các mốc vị trí được xác minh khi viết kế hoạch; dùng tên hàm khi triển khai vì số dòng có thể đổi. Đọc lại diff của các file đang dirty trước khi sửa, giữ thay đổi của công việc khác.

## 3. Invariants bắt buộc

1. Source bytes, source SHA-256, UTF-8 offsets `[start,end)`, text hash và provenance gốc không bị sửa. Không normalize CRLF/Unicode để gộp text.
2. Đã admission hoặc host đã mở file không có nghĩa model đã nhận. Coverage chỉ tăng từ receipt xác nhận nhận phản hồi theo contract hiện hành; request pending/unknown không thỏa nghĩa vụ đọc.
3. Evidence được chọn không bị bỏ âm thầm để fit. Muốn bỏ/thay phải có action model được chấp nhận và có thể truy vết.
4. Vai trò là mục đích sử dụng evidence, không phải host chứng nhận speaker hay citation identity. Model vẫn quyết định quan hệ query case → candidate case.
5. Bản nháp không chứa raw text, bản sao payload, schema hoặc toàn lịch sử đọc. Không đưa toàn bộ evidence đã giữ vào mọi lượt đọc.
6. Không gộp hai nguồn khác nhau vì text giống nhau; không đổi provenance gốc khi tạo view khử trùng.
7. Chỉ request thực tế fit mới được admission. Không dùng ước lượng byte/token hoặc fit của payload khác làm bằng chứng.
8. Chuyển candidate/query không chuyển evidence sang cặp khác. Final một lần/cặp và union model-select giữ nguyên.
9. `prepare(admit=False)` không ghi ledger, thay selection, tăng delivery hoặc khóa packet. Cache là disposable; resume không cần cache.

## 4. Trạng thái evidence nhỏ, ràng buộc theo cặp

### 4.1. Encoding đề xuất

Đặt nhánh versioned trong `passage_session`, được lưu/khôi phục cùng vị trí của đúng query–candidate:

```text
review_evidence = {
  version,
  binding: {query_id, need_id, query_case_id, query_source_hash,
            candidate_id, candidate_source_hash},
  revision,
  roles: {a_context_refs: [...], b_identity_refs: [...], b_rule_refs: [...]},
  read_requests: [{request_key, case_id, source_hash, requested_span, role,
                  status, resolution_reason}],
  model_readiness: {status, missing_reason}
}
```

- `roles` chỉ chứa canonical refs đã được model chọn. Ref có thể thuộc nhiều vai trò đúng bên; chỉ lưu nội dung một lần trong source catalog hiện có.
- `read_requests` chỉ ghi nghĩa vụ đọc còn hoạt động/phần giải quyết cần cho packet, không append mọi lần đọc suốt run. Có trạng thái `pending`, `received`, `released`.
- Không lưu lại danh sách mọi delivered spans vào context. Lấy coverage từ runtime index hiện hành, tính gaps cho phạm vi nhỏ đang xét.
- `model_readiness` là đánh giá model, không dùng làm gold hoặc semantic certification. Revision đổi refs/nghĩa vụ phải xóa readiness cũ.
- Dữ liệu cũ đã final không migrate và không reopen. Namespace mới dùng policy version mới; không resume namespace lịch sử đã seal dưới code binding mới.

### 4.2. Giới hạn tích lũy

Defaults khởi đầu để kiểm local: tối đa **8 refs/vai trò, 16 unique refs/cặp, 8 read requests đang hoạt động/cặp**. Đây là giới hạn kỹ thuật đề xuất, chưa phải ngưỡng tối ưu chất lượng. Đưa vào policy/config binding và freeze trước benchmark; không tăng để làm fixture quá lớn tự PASS.

- Ref trùng trong một role chuẩn hóa theo stable order; vượt cap thì action không đổi state, báo gọn phần cần bỏ/thay. Không dùng LRU để loại evidence đã chọn.
- Một ref ở hai role không tính hai unique refs. Không tính body size bằng số role occurrences.
- Khi kết thúc cặp, bỏ working draft và dữ liệu đọc tạm không còn cần; final giữ refs/packet binding và lý do trong ledger. Không nhân đôi draft trong cả session và saved positions khi đang active.
- Caps ngăn metadata tăng vô hạn, không thay token fit. Một ref dài vẫn có thể làm packet unfit.

<a id="43-chọnthaybỏ-mà-không-buộc-thêm-lượt-mỗi-b"></a>

### 4.3. Chọn/thay/bỏ mà không buộc thêm lượt mỗi candidate case

Mở rộng schema các action đọc/chuyển vùng hiện có bằng trường tùy chọn `retain_evidence` để model chọn refs ở payload đang nhận trước khi chuyển vùng. Reuse cùng validator và cập nhật atomic: pin thất bại thì không được thực hiện nửa action hoặc mất vị trí cũ.

`retain_evidence` là snapshot ba role arrays, có giới hạn ở mục 4.2; bỏ ref khỏi snapshot là bỏ chọn, không xóa raw catalog. Nguồn chọn chỉ gồm current received refs và refs đã nằm trong draft của cặp; không expose enum toàn catalog/historical run. Bỏ trường này giữ nguyên draft.

`request_identity_check` tiếp tục nhận ba nhóm refs hiện có như snapshot chọn cuối, cộng model readiness/missing reason có giới hạn. Có thể khóa trực tiếp từ current evidence nếu đã đủ, không bắt pin trước. Không thêm action pin riêng bắt buộc; chưa đưa nội dung schema mới sang các action survey/retrieval.

Refs được giữ phải tra được qua catalog canonical và receipt, không bắt luôn nằm trong current payload của mọi lượt. Validate lại binding khi reopen candidate case. Không sửa nguyên tắc `conclude_candidate` chỉ dùng refs được thấy trong packet cuối.

## 5. Khử trùng: lưu selection tách khỏi cách hiển thị

### 5.1. Hai lớp danh tính

- **Selection/provenance:** canonical original refs cùng role memberships, giữ nguyên hash/offset/provenance của từng ref.
- **Display view:** các khoảng raw bytes duy nhất sẽ hiện một lần trong payload; có bảng lineage host-side nối view về original refs và role coverage.

Một display ref có thể nằm trong nhiều role arrays; không lặp lại raw text để phục vụ từng role. Bảng lineage chi tiết ở manifest/host; model chỉ nhận các refs đã chiếu, vai trò và thông tin gọn cần đọc hiểu. Không đưa cả bảng original→display đầy đủ vào prompt.

### 5.2. Thuật toán tất định

1. Resolve tối đa 16 unique selected refs một lần; bind `catalog/current_records` một lần mỗi operation hoặc dùng internal read view có ownership đúng. Không deepcopy toàn catalog cho từng ref.
2. Verify từng original record theo contract hiện có; nhóm bằng `(case_id, source_hash)`.
3. Sort intervals theo byte offsets. Với overlap, lấy union; containment chỉ hiển thị outer bytes một lần. Chỉ nối intervals tiếp giáp nếu không có gap và lineage vẫn truy vết được; không thêm bytes ngoài coverage đã nhận.
4. Không nối qua gap chưa đọc, dù gap chỉ một byte. Không khử trùng text giống nhau ở offsets khác, giữa query case / candidate case hoặc hai case khác.
5. Tạo deterministic display record/view từ đúng raw interval; text hash mới theo interval hiển thị. Original refs/hash/offset/provenance giữ nguyên; view giữ lineage tới originals cùng structural components nếu originals có.
6. Chuyển role membership sang display refs bằng mapping. Cùng một display ref có thể là candidate case identity và candidate case rule; điều này không tự chứng minh nó đủ cho cả hai.

Độ phức tạp theo số refs của cặp: `O(P log P)` cho interval sort, không theo toàn catalog hoặc độ dài ledger. Source bytes dùng lại trong `CompileFrame`; vẫn kiểm source freshness trước admission theo contract hiện tại.

### 5.3. Derived ref và delivery

Display ref mới do union không được giả là original ref đã từng nhận. Host chỉ chứng minh bytes của view được bao phủ bởi originals đã nhận; model nhận display ref mới qua request packet thực tế. Chỉ sau receipt của request đó mới coi display ref là delivered và chấp nhận conclusion dùng nó.

Frozen spec lưu selected refs, binding và display intervals/lineage đủ để dựng lại tất định; không lưu raw rows trong `cm_context` mỗi lần. Manifest/admission vẫn lưu excerpts đầy đủ như cơ chế audit hiện hành. Nếu cần rehydrate derived view khi resume, dựng lại từ spec + raw + original catalog, verify fingerprint; không sửa catalog cũ để ép ref khớp.

## 6. Kiểm trước khi khóa

### 6.1. Ba điều kiện khác nhau

| Điều kiện | Ai kiểm | Đạt nghĩa là gì |
|---|---|---|
| Nguồn/ref hợp lệ và đã nhận | Host | Đúng cặp/hash/offset/provenance, receipt xác nhận; không phải semantic proof |
| Nghĩa vụ đọc được xử lý | Host dựa trạng thái và coverage | Không còn bytes chưa nhận của phạm vi đang được giữ làm yêu cầu đọc |
| Có đủ ngữ cảnh để quyết định | Model | Model cho rằng đủ hoặc nêu rõ phần nguồn thiếu; không phải ground truth |

Một hit chưa đọc ở vùng khác không tự chặn cặp mãi mãi. Chỉ block bởi read request đang hoạt động gắn với evidence được chọn hoặc yêu cầu model đã đặt. Không bắt đọc hết mọi hit/cả bản án. `read_requested` phải dùng logical requested span đã hiện trong handle, không nhầm với chunk hiện được cấp sau fit.

### 6.2. Receipt, continuation và nguồn thiếu

- Khi chấp nhận action yêu cầu đọc, ghi logical scope vào nhánh nhỏ ở mục 4. Chunk tiếp theo chỉ là phần của scope; gaps lấy từ delivered coverage receipt-based.
- Scope chỉ chuyển `received` khi toàn phần được yêu cầu được nhận. Offer/admission/pending provider không tự giải quyết scope.
- Muốn bỏ scope vì đổi evidence hoặc nguồn không giải quyết được, model phải release rõ với reason có giới hạn. Release được audit; không được đổi thành host xác nhận nguồn không tồn tại hoặc coverage đầy đủ.
- Không dùng `source_missing` như lối tắt để đánh dấu unread bytes thành đã đọc. Phân biệt `unread_requested_bytes` với `missing_fact_after_read`.
- Đã nhận nhưng không còn current: rehydrate từ selected refs, không bắt gọi provider chỉ để nhớ lại cùng bytes.

### 6.3. State machine và xử lý fail

```text
draft -> request_identity_check
      -> validate refs + read gaps + model readiness
      -> assemble/dedup exact proposed packet
      -> final request projection + exact fit
      -> frozen (chỉ khi tất cả host checks PASS)
      -> conclude_candidate -> final
```

- Nếu thiếu bytes: giữ draft, feedback gọn gồm role/request key/gap và đường continue/revisit hiện có. Không tự finalize.
- Nếu model chưa sẵn sàng: giữ draft; cho đọc tiếp hoặc rời candidate case pending.
- Nếu nguồn thiếu một fact sau đọc: được chuẩn bị packet với `missing_reason`; không bắt đầy đủ tên/ngày/reporter. Final model có thể trả insufficient evidence.
- Nếu over budget: giữ nguyên selection và draft; không commit frozen hoặc conclusion. Cho bỏ/thay selected refs có chủ đích rồi thử lại.
- Nếu nguồn drift/ref sai cặp: dùng lỗi source/binding hiện hành, không đổi thành not_select.
- Không tồn tại trạng thái frozen nhưng không có đường tạo request fit. Fit preflight dùng prospective context sau transition, feedback/schema/profile đúng lượt cuối. Admission kiểm lại exact binding; nếu projection đổi và unfit, chỉ chuyển lại draft bằng transition durable có reason trước admission, không gửi request quá cap hoặc âm thầm sửa frozen evidence.
- `prepare(admit=False)` chỉ trả proposal/failure; mọi transition durable đi qua action/host event theo engine contract, không mutate state trong fit helper.

### 6.4. Not_select trước packet

Trong review mode có identity check, direct not_select phải nêu loại lý do rõ:

- `different_decision`: model có evidence query case và candidate case identity hiện hành, refs đã nhận, giải thích chi tiết khác quyết định; cho bác sớm. Nếu còn yêu cầu đọc active liên quan, phải giải quyết/release rõ; không bỏ qua bằng nhãn này.
- `insufficient_identity`: không cho dùng làm lối tắt bỏ qua requested unread scope. Đọc/resolve requests trước; sau đó được nêu phần thiếu và kết luận theo packet hoặc nhánh direct có cùng readiness checks.

Host kiểm schema/ref/coverage, không kiểm bằng regex rằng khác thẩm phán hoặc khác ngày là chắc chắn khác án. Giữ mapping identity final hiện có. Thêm fields chỉ trong nhánh review liên quan; không đổi contract evaluator thành gold nhãn mới.

## 7. Fit bằng đúng request và không phình prompt

### 7.1. Một đường projection chung

Tách/reuse một helper thuần ở engine cho review packet, dùng cho cả preflight freeze và admission:

```text
canonical display rows + roles + feedback + tools
  -> model_view.project(payload, schema) với cùng alias table
  -> InputPolicy.prepare(...) nếu profile đang bật
  -> transport.freeze_request(...) theo profile thực tế
  -> rendered payload, schema, aliases, dispatch, prompt spec,
     exact input tokens, payload/schema/instructions fingerprints
```

Không project/compact hai lần hoặc dùng alias table khác giữa payload và schema. Đếm instructions/header/chat template bằng tokenizer binding thực tế. Schema phải bind và khớp request thực gửi; không giả định schema ngoài prompt được tính token theo một công thức riêng. Nếu schema cũng nằm trong available-tools body, tính nó như phần body thực tế.

Nếu không có `InputPolicy`, dùng exact counter/transport rendering tương ứng profile legacy, không lấy `len(text)` hay tokenizer khác thay thế. Chỉ bảo đảm production fit khi pinned counter/assets thực tế có sẵn; test counter giả chỉ kiểm thuật toán/wiring.

Kiểm đồng thời:

- `exact_input_tokens <= configured max_payload_tokens`.
- `exact_input_tokens + configured max_output_tokens <= effective model context cap` khi transport cung cấp cap/binding. Không tăng cap để che overflow; không âm thầm truncate input/output.
- Equality của payload/schema/profile/instructions/counter fingerprints giữa preflight được reuse và admission.

### 7.2. Thứ tự fit

**Lượt đọc thông thường:** chỉ hiển thị vùng đang đọc, phần comparison tối thiểu cần thiết và summary nhỏ của selected refs. Không rehydrate toàn draft vào mọi lượt. Summary gồm role, display/pin handle và offsets khi cần; không nhét raw text, lý do dài hay toàn lịch sử vào summary/schema enums.

**Lượt packet cuối:** chỉ materialize selected evidence đã khử trùng. Không đưa mọi retrieval hit, candidate cards, survey history, search scores hay selected refs của candidate case khác vào packet. Nhãn vai trò và thiếu evidence cần thiết vẫn giữ.

Nếu quá cap:

1. Khử trùng interval/text display theo mục 5 và bỏ dữ liệu phụ không thuộc contract lượt cuối.
2. Không tự bỏ selected evidence, rút câu citation hoặc cắt interval đã chọn để đạt cap.
3. Trả `packet_unfit`, exact input count/cap và summary kích thước theo role. Cho model thay bằng ref ngắn hơn đã nhận hoặc bỏ ref có chủ đích; không tạo vòng host retry vô hạn.
4. Nếu chưa thể chọn packet fit, giữ pending/unfit với reason, không đổi thành khác án. Tôn trọng stop/budget policy hiện có.

Schema/tool descriptions của trường retain/readiness cũng nằm trong ngân sách. Không in toàn 16 refs vào nhiều enum lặp không cần thiết: reuse bounded handles/role menus, một projection chung; số refs nhỏ không thay được exact fit.

## 8. Tránh chậm host

### 8.1. Reuse theo operation

- Dùng `CompileFrame` hiện tại để đọc source một lần/case trong compile, verify từng record một lần theo complete provenance key; giữ fresh-source check ở biên admission.
- Lấy catalog/current records/delivered index một lần qua internal view đúng ownership. Không public getter deepcopy trong loop, không `.events()`/full replay để tính gaps của từng pin.
- Assemble display plan một lần theo `(pair binding, draft revision, selected refs + provenance, requested scopes)` trong operation. Khi thử các read byte limits, dùng lại phần bất biến.
- Frozen packet không phụ thuộc `byte_limit`: chỉ projection/count một lần, không lặp sáu lần cùng `_identity_view` khi unfit.
- Lượt đọc vẫn có thể thử tối đa sáu byte limits hiện hành nếu cần; không nhân thêm tổ hợp role subsets, không brute-force subset refs, không binary search số byte nếu chưa chứng minh tính đơn điệu của full prompt.

### 8.2. Cache exact fit có đầy đủ dependency

Ưu tiên cache operation-scoped trong memo hiện có; không thêm cache toàn run chưa có eviction/invalidation. Key phải bao gồm pair/source/provenance, selected refs/display plan, draft/readiness revision, prospective mode/context variant, schema/tools, feedback/repair/progress warning, survey metadata thật sự còn trong payload, policy/profile/instructions/tokenizer/template bindings, budget/context/output cap và projection version.

Không hash/copy toàn ledger hoặc toàn state để tạo key. Reuse exact serialized bytes/schema/spec nếu cùng key; biến thể changed phải count mới. Cache unfit cũng theo exact key, không để một unfit cũ chặn packet nhỏ hơn. Đổi source/epoch/repair/profile/budget phải miss.

Không bỏ kiểm frozen request của transport lúc send nếu đó là integrity guard hiện hành. Đếm riêng lần verify đó; không tuyên bố toàn run chỉ tokenize một lần vì compile cache hit.

### 8.3. State và log

- Trace chỉ thêm counters/delta: selected unique refs, unique raw bytes, overlap bytes removed, active gaps, fit attempts/cache hits, exact input tokens, retained metadata bytes và timings. Không serialize full packet text vào thêm một trace file mỗi lượt.
- Admission/manifest hiện có vẫn là nguồn audit đầy đủ. Link bằng request/action/query/packet fingerprints và seq; không dựng hệ lưu raw mới.
- Giữ semantics receipt/unknown-no-resend, checkpoint và progress guard đã tối ưu. Bench riêng source verification, không che chi phí bằng cách bỏ integrity check.

## 9. File và phân công triển khai sau khi bắt đầu code

| File/scope | Công việc dự kiến |
|---|---|
| `context_manager_v2/passage_review.py` | Draft refs theo role, bounded retain schema, read obligations/readiness, resolve historical selected refs, freeze/direct-negative validation |
| `context_manager_v2/engine.py` | Shared exact projection/fit helper, reuse fitted result ở admission, unfit transition, tránh loop frozen packet |
| `context_manager_v2/payload_planning.py` | Memo keys/build-once cho packet trong compile frame; không tạo full-history cache |
| `context_manager_v2/model_view.py` | Chỉ nếu cần để display roles/aliases/lineage và bounded summary cùng raw text khử trùng; không làm parser cấu trúc mới |
| `context_manager_v2/prompt_profiles.py` và registry liên quan | Chỉ wording/fields đọc, retain, readiness và projection chung cần thiết; giữ profile/version binding đúng |
| `context_manager_v2/runtime_snapshot.py` | Chỉ nếu cần typed default/version compatibility; ưu tiên reuse durable context/index hiện có, không rewrite runtime |
| Tests CM4 + `cm4_review_replay/tests/test_review_replay.py` | Regression, crash/resume, exact fit và adapter flow |
| `reviews/cm4_evidence_packet_20261126/` mới | Protocol, baseline, logs, metrics và acceptance; không sửa diagnostic package đã seal |

Theo `AGENTS.md`, khi triển khai đáng kể: Main đọc code/artifacts và chốt contract; implementer sở hữu production files; tester_advanced read-only thiết kế/chạy kiểm độc lập cho state/fit/resume, chỉ sở hữu test/report files được giao. Tester phải kiểm code cuối. Không hai agent sửa cùng file; tối đa hai subagents. Đây là phân công cho bước triển khai sau, không phải đã giao code trong lần viết kế hoạch này.

## 10. Thứ tự thực hiện và đầu ra

### P0 — Chụp baseline và khóa contract

- Đọc lại dirty diff, handoff và tests hiện tại. Khóa baseline code fingerprint, source hashes, prompt/counter/profile/budget bindings.
- Chọn state đầu/giữa/cuối run để benchmark; nguồn từ diagnostic 26/11 và fixture thật, chỉ đọc artifact lịch sử. Ghi scope và ngưỡng mục 12 trước khi chạy bản sửa.
- Chốt tên fields/schema/version/caps ở mục 4 và explicit negative reason, không đổi mặc định model/top-k.
- Đầu ra: protocol/baseline fixtures và kết quả tests liên quan trước sửa; không provider calls.

### P1 — Selection refs và khử trùng

- Implement bounded draft/retain/reopen/drop/replace, pair binding và interval display plan cùng lineage.
- Test role overlap, refs đã nhận nhưng không current, nhiều extras hơn ba refs, chuyển candidate case rồi quay lại.
- Đầu ra: draft nhỏ/resume được; raw text hiển thị một lần cho cùng source interval; không nới freeze gate trước khi P2/P3 sẵn sàng.

### P2 — Readiness và kết luận thiếu evidence

- Implement receipt-based requested-scope gaps, model readiness invalidation, release audit và early-negative contract.
- Chứng minh admission-only/unknown không giải quyết nghĩa vụ; source missing không giả thành coverage.
- Đầu ra: giữ pending/read-more khi cần, có đường thoát hợp lệ khi nguồn thiếu; không thêm lượt model bắt buộc cho ca đủ evidence.

### P3 — Exact fit và admission reuse

- Dùng một đường projection/freeze cho prospective final và actual admission; memo trong operation; frozen unfit không loop sáu lần.
- Packet unfit không mutate selection/final; feedback fit nhỏ cũng phải được kiểm input cap.
- Đầu ra: không admitted overflow, no silent truncation, complete cache invalidation; pure prepare và crash/resume parity.

### P4 — Nghiệm thu code cuối

- Tester chạy unit/integration theo mục 11 và benchmark mục 12 trên bản cuối; Main kiểm diff và source/protocol invariants.
- Nếu không đạt overhead/cap, sửa trong scope hoặc báo blocker với evidence; không đổi ngưỡng sau khi xem kết quả.
- Báo local correctness/performance và giới hạn tách biệt với model semantic/F1. Chỉ chuẩn bị namespace/lệnh AG sau khi có yêu cầu chạy tiếp; không chạy provider trong công việc local này.

## 11. Ma trận kiểm thử bắt buộc

| Nhóm | Tình huống và kỳ vọng |
|---|---|
| Retain | Đọc query case context → candidate case attribution → identity → passage; selected citation refs không mất khi extras >3 |
| Bounded state | Duplicate refs/multiple roles không tăng unique count; vượt cap giữ nguyên draft và báo replace/drop |
| Binding | Sai query/need/candidate case/hash, stale handles, refs chưa nhận hoặc refs candidate case khác bị từ chối |
| Selection | Current refs + pinned historical refs dùng được; unselected toàn history không vào enum/payload |
| Interval dedup | Overlap, containment, tiếp giáp, một-byte gap, CRLF, UTF-8 nhiều byte; raw union đúng và không thêm bytes |
| Provenance | Same text khác nguồn/offset không gộp; overlay khác provenance giữ lineage; tamper component/ref/hash bị phát hiện |
| Receipt | Admission chưa receipt, pending/unknown, response lỗi theo delivery contract: không tự thỏa read obligation |
| Continuation | Đọc 1/3 requested scope vẫn block freeze; nhận đủ thì mở gate; scope khác ngoài packet không block toàn candidate case |
| Readiness | Đổi selection/request xóa readiness cũ; release phải explicit; source thiếu không thành different_decision |
| Direct negative | Có refs khác quyết định được bác sớm; thiếu identity nhưng còn unread scope phải đọc/resolve trước |
| Exact budget | Token cap −1/đúng cap/+1; instructions/profile/repair/schema/aliases dài; input+output context boundary |
| Compact | Raw canonical nhìn lớn nhưng wire fit vẫn được dùng; wire body fit nhưng rendered prompt overflow bị chặn trước freeze/admit |
| Fit failure | Không dropped pin/citation, không final select/not_select, không admission; feedback nhỏ vẫn fit và có đường sửa |
| Pure prepare | Gọi `prepare(admit=False)` nhiều lần không đổi ledger/draft/delivery; kết quả deterministic khi binding không đổi |
| Cache | Cùng exact candidate count một lần/operation; từng dependency đổi tạo miss; unfit cache không chặn revised draft |
| Frozen | Không rebuild/count sáu bản giống nhau; schema cuối chỉ conclude; refs final nằm trong display role đúng và đã nhận |
| Crash/resume | Restart sau retain, đọc một phần, release, fit fail, freeze, admission chưa response, response trước execute, final; state/counters không nhân đôi |
| Runtime | Không catalog deepcopy trong loop, không full-ledger read trên steady-state; giữ progress guard/unknown-no-resend |
| Integration | Native replay adapter qua nhiều permits; final union select, query-specific conclusions, pending/partial và no-resend giữ đúng |

Fixtures nguồn thật tối thiểu: Q22→032817 để giữ query case context và candidate case [35]–[36]; Q49→087624 để giữ nhiều đoạn quote chain; Q47→018712 để kiểm giữ/refit một identity excerpt đọc bổ sung. Q47 không bắt code mới tự tìm Reed: dùng excerpt thật đã xác minh, delivery chỉ đánh dấu sau scripted receipt mới. Supplement offline lịch sử không được ghi thành model đã thấy trong run cũ.

Các nhãn semantic còn tranh luận giữ nguyên unresolved; tests kiểm evidence/delivery/fit, không ép select từ gold cấp án. Có fixture bổ sung metadata dài, nhiều overlap và minimal packet vốn đã đủ để kiểm không tăng request bắt buộc.

Lệnh regression dự kiến, chỉ chạy sau triển khai và điều chỉnh danh sách theo module test thực tế:

```powershell
.\.venv\Scripts\python.exe -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_passage_review pipeline_v2.experiments.context_manager_v2.tests.test_payload_planning pipeline_v2.experiments.cm4_review_replay.tests.test_review_replay
```

Thêm module tests cho draft/readiness/fit nếu tách file; chỉ mở rộng suite runtime/model-view/prompt-profile/progress-guard khi các module đó thực sự bị ảnh hưởng.

## 12. Đo và gate chống phình/chậm

### 12.1. Cách đo có thể so sánh

- Cùng máy, tokenizer/assets/profile, source, state đầu/giữa/cuối và policy caps. Baseline cũ và bản mới chạy read-only hoặc namespace scripted mới; không mutate DB/freeze lịch sử.
- Mỗi nhóm warm-up 2 lần rồi ít nhất 10 lần đo; report median/p95, cold-start/resume riêng. Dùng harness benchmark chuyên dụng ngoài production path, không cộng nested timings hai lần.
- Tách ca minimal đã đủ evidence, ca overlap nhiều, ca >3 extras và ca required evidence thật sự vượt cap. So latency cùng nội dung khi có thể; không gọi tăng token cần thiết là regression hoặc tăng tốc bằng cách bỏ evidence.
- Token đo exact local không sinh text; semantic improvement phải có model run khác do AG/người dùng, chưa nằm trong nghiệm thu này.

### 12.2. Metrics

`prepare_ms`, draft validation/resolve/dedup/project/tokenize/serialize/verify timings; source opens, collection copies, history reads, projection/exact-count calls và cache hits; draft context bytes; selected original refs/unique display bytes/overlap removed; metadata tokens và full rendered input tokens; requested unread bytes; fit failures và retry attempts.

Lưu actual costs mọi attempt, kể cả unfit/rejection/retry. Scripted requests không được báo như provider usage; local work ghi provider calls = 0, không suy ra tiết kiệm inference chưa đo.

### 12.3. Gate nghiệm thu đề xuất, freeze tại P0

1. **Không overflow:** 0 admission quá input/context cap; không silent raw truncation, không selected-ref eviction.
2. **Khử trùng đúng:** trong final display mỗi `(case,hash,byte)` đã chọn xuất hiện đúng một lần; raw coverage bằng union selected intervals, gap không được lấp. Mọi original provenance truy ngược được.
3. **State bị chặn:** không vượt caps mục 4.2; draft không raw text/full payload/history. Ledger dài thêm với cùng active draft không làm draft hoặc summary tăng.
4. **Không phình read payload:** không tự chèn mọi retained raw evidence vào lượt đọc. Với cùng source window/evidence và profile, phần tăng metadata mới tối đa **128 exact input tokens/lượt** trên fixtures chuẩn; đo bằng chênh actual rendered input, không bằng ước lượng JSON. Vượt phải thu gọn schema/summary trước nghiệm thu, không bỏ thông tin bắt buộc.
5. **Không tăng lượt bắt buộc:** fixture đã đủ evidence chốt theo số model actions hiện hành, không thêm verifier/confirm round. Optional retain gắn action đọc; không thêm paid request host-only.
6. **Không nhân tokenize:** exact fit cùng key build/count một lần/operation; frozen packet không thử sáu byte limits. Transport send-time integrity verification được đo riêng và vẫn giữ.
7. **Host overhead có giới hạn:** trên fixture cùng evidence, median và p95 `prepare_ms` không tăng quá `max(10% baseline tương ứng, 5 ms)`. Ca mới giữ evidence trước đây bị mất đo riêng cost/unique byte, không so bằng cách buộc baseline cung cấp ít hơn rồi hứa nhanh hơn. Threshold là gate kỹ thuật đề xuất, không kết quả đã đạt.
8. **Không tăng theo history:** cùng active draft và sources, mở rộng catalog/history trong stress fixture không làm số full-history reads hoặc collection getter copies tăng theo số pins/history; steady-state 0 full replay bổ sung do tính năng mới.
9. **Resume/integrity:** scripted continuous và crash/resume cho cùng accepted action sequence khớp selection/draft/gaps/final/usage accounting; unknown không resend.

Nếu exact tokenizer/assets thiếu, chỉ báo wiring PASS và blocker cho gate token/performance; không dùng fake count để khẳng định production không overflow. Nếu các gate không đạt, giữ kế hoạch/chưa release hoặc báo rõ blocker; không viện dẫn protocol PASS thành semantic/F1 PASS.

## 13. Đầu ra bàn giao và giới hạn còn lại

Khi triển khai xong phải có diff đúng scope, tests/logs trên code binding cuối, protocol/metrics trước–sau, bảng encoding mới/fields giữ nguyên, fixtures hashes và lệnh prepare/run dành AG nếu được yêu cầu. Cập nhật trạng thái kế hoạch, PROGRESS/handoff bằng kết quả thực; không ghi PASS khi chưa chạy.

Ba phần này bảo vệ evidence đã chọn và input thực gửi. Chúng không tự tìm đúng citation, không sửa prefix/headnote, không chứng minh query case → candidate case và không chứng minh chất lượng COLIEE. Model có thể vẫn chọn sai khi packet đủ; đó là giới hạn cần báo tách biệt.
