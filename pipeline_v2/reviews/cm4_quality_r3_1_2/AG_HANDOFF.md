# R3.1.2 · CLI offline cho AG

Chạy từ root checkout nhánh `codex/retrieval-quality`. R3.1.1 BOM đã push riêng tại `fdf67e3f9bd9656709624e1a48bc9ee2cc1a7584`. Dùng interpreter venv của repo; không kích hoạt script đo thật/campaign.

```powershell
$python = "<repo-venv>/Scripts/python.exe"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r31_observation --help
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r31_observation inspect --manifest "<inspection-manifest.json>" --output "<new-diagnostic-directory>"
```

Tất cả đường trong dấu `<...>` là placeholder. Output phải mới, không nằm trong source hoặc bao chứa source. Tool chỉ đọc input và ghi output mới. Không trỏ vào DB/measurement đang chạy. Codex chỉ kiểm CLI bằng fixture/mock, chưa kiểm capture B2 thật.

## Thu thập input

1. Giữ manifest R31 nguyên bản; inventory/hash toàn source của R31, winner/result lock/alias/receipt theo contract R31 vẫn là bắt buộc. Không bỏ biến thể PROPOSITION khỏi bundle kiểm integrity dù chỉ xuất observation BASELINE/CONTEXT.
2. Tạo outer source riêng chứa bản sao read-only của toàn bộ R31 source và manifest R31 bên ngoài thư mục con đó. `source_root` trong manifest R31 phải nằm trong outer source; tham chiếu chỉ tới file được inventory. Outer inspection manifest đặt ngoài outer source. Không chỉnh nguồn đã seal để thêm capture.
3. Từ producer capture nguyên bản, xuất packet theo từng run × query case × search query × need × variant. Thu raw UTF8 query case/candidate case; full DualSearch preparation; branch plan/observations/request IDs/action IDs nguyên thứ tự; decision/source-bound-v5/action; original ordered history prefix; M3 reference index cùng source hash. Không tự chế các trường bị thiếu từ document text/hit_ref/rank. Không dùng bundle làm bằng chứng độc lập cho producer mà nó không lưu.
4. Gắn session_id/query_action_id/history_prefix_sha256. Giữ prefix nguyên bytes và capture binding; accepted source decision phải có action khởi tạo và action_result success khớp trong prefix. Hiện chỉ hỗ trợ đường decision đơn đã có validator. Group/frozen-replay/policy hoặc kiểu open_ref chưa có validator giữ thiếu, không chuyển nhãn thành READY.
5. M3 index `cm4-r312-m3-v1` là export có nguồn từ metadata đúng snapshot: map case ID → source_hash, danh sách hit_spans hoặc lookup passages/handles → span. CLI kiểm binding và dạng một selector/một phần tử được hỗ trợ; đây không phải giấy phép open_source hoặc đầy đủ current navigation state.
6. Tính SHA256 raw bytes cho mọi file outer source, không chuẩn hóa line endings/BOM/nội dung. Manifest ngoài source dùng `cm4-r312-v1`, `files` mapping relative POSIX path → SHA256, `shortlist_manifest` relative path, `captures` array scope/variant/packet. Không dùng gold/verdict/annotation để chọn hay điền capture. Session optional chỉ là filtered lineage export để kiểm scope; không phải state runtime được tạo mới.

Schema: [INSPECT](INSPECT.schema.json), [CAPTURE](CAPTURE.schema.json). JSON Schema mô tả cấu trúc; CLI mới kiểm quan hệ chéo hash/span/order/receipt/alias/prefix. Runtime decision/prepared/observation payload được giữ nguyên, không bị rút thành JSONSchema giả đầy đủ. Fixture và test tại `pipeline_v2/experiments/cm4_r31_observation/tests/` là dữ liệu synthetic, không phải capture lịch sử.

## Đọc kết quả

- Exit0: `CAPTURED_INPUTS_REPLAYED`, chỉ nghĩa replay thành công capture theo contract hỗ trợ. `OBSERVATIONS.json` chứa output finish gắn scope/variant; không commit nó vào ledger thật.
- Exit3: `INCOMPLETE`; xem `MISSING.csv` theo ref và lớp thiếu. BASELINE thiếu thì không dựng CONTEXT của scope đó. Partial output chỉ chứa variants có đủ producer.
- Exit2: `INVALID` trên stdout; nguồn/digest/binding/order/scope/lineage mâu thuẫn hoặc schema lỗi. Không dùng output cũ từ lần chạy trước.
- `SUMMARY.json` gắn raw manifest digest/inventory binding; `LAYER_MATRIX.json` giữ riêng lớp embedding cap, quyền đọc, fitted bytes, Review receipt, pre-Review state, passage_session. `permission_grants=[]`, `review_ready=false`, `reuse_verdict=false` luôn giữ.

Hai variants dùng cùng retrieval action/query, branch inputs, source, passage map/order và history/session prefix; CONTEXT được khác chuỗi query gửi reranker theo B2. Không reuse verdict, receipt hoặc bytes Review cũ sau phân kỳ. Alias chỉ dùng khi R31 kiểm đủ source receipt/signature/lineage; không ghép document trùng text với ref khác nhau.

## Điểm dừng

Đọc [producer audit](PRODUCER_AUDIT.md) và [đề xuất state chung](COMMON_INITIAL_STATE.md). Công cụ không nối Engine/DualSearch runtime, không cấp quyền đọc, tạo passage_session, admission, receipt hoặc chạy tokenizer/provider. Observation đúng chưa chứng minh mô hình thấy cùng bytes sau fit hoặc state Review cùng nhau. Thiếu producer thì giữ UNKNOWN ở lớp tương ứng. R3.2/Q3 integration, capture thực tế/campaign/pins và inference không được cấp quyền trong bàn giao này.

## Rehearsal synthetic có thể chạy lại

```powershell
& $python -X utf8 -B -m pipeline_v2.reviews.cm4_quality_r3_1_2.rehearsal
```

Lệnh này chỉ tạo fixture trong temporary directory, chạy inspect subprocess và ba ca guard. Không chọn query case thật, không mở DB hoặc provider. Helper dùng fixture từ tests; không dùng nó như exporter producer thật. Source decision cần source_ref/paragraph_handle/a_refs nguyên gốc; session.query_action_id phải đúng scope.search_query_id. Sau kiểm, rehearsal chỉ bỏ trailing whitespace với AST không đổi, ghi trong VALIDATION; source module đã freeze không thay đổi.
