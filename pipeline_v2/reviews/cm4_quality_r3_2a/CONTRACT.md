# Contract R3.2a

Ba schema JSON mô tả cấu trúc ở mức adapter/capture/state selector; validator Python kiểm quan hệ chéo, bytes, scope, thứ tự, result seals và lineage. Payload runtime gốc không được rút thành schema giả đầy đủ.

## Nguồn độc lập

Manifest R31 nguyên bản là một file ngoài cả hai root, được chỉ đích danh bằng path tuyệt đối và SHA256 raw bytes. `original_inventory.root` phải đúng source_root đã khóa trong manifest, files phải khớp nguyên mapping của nó; không sửa source_root hoặc ghi bản manifest khác để né guard. `capture_inventory` là root riêng không chồng lấn, chứa export và raw source. Adapter manifest đặt ngoài cả hai root. Inventory phải đầy đủ: kiểm tên file và link trước, không đọc bytes file ngoài danh sách, rồi mới hash từng file được phép; xác minh lại cuối lượt. Snapshot cần read-only, không có writer; không hứa chống kẻ tấn công rollback đồng thời cả filesystem và authority.

Các path trong inventory/captures/sources/evaluation/prefix là relative POSIX, không `..`, ADS hoặc link thoát root. Root phải tuyệt đối. Đối với dữ liệu artifact, chỉ các manifest được chỉ đích danh và file có trong inventory được đọc; Python source/protocol validators được nạp từ checkout đang kiểm. State selector là manifest ngoài nguồn do người vận hành chọn; không trỏ DB hoặc chạy exporter tự động. Không mở rộng root của R3.1.2 hoặc nới strict validator cũ.

## Capture packet

Scope4 nguyên gốc: run_id/query_case_id/search_query_id/need_id. `session_id` là nhãn provenance host do exporter giữ, không phải quyền hoặc receipt. `query_order` là thứ tự lịch sử, không tự suy từ thứ tự tên ID.

`baseline_observation` là nguyên observation đã lưu từ DualSearch.finish gốc, gồm full static scored_passages pool, hits/preview và original need. Không nhập gold, verdict hoặc Review state. `sources` map case ID → raw UTF8 file. Ghép từng passage theo full scope, hit_ref, case_id, source_hash, span_bytes, case_rank và document_index; không dùng text/score làm khóa. Hai passage cùng text vẫn giữ ID riêng.

Original branch records chỉ được kiểm và giữ nguyên: action_id phải khớp search query action và branch text, query SHA/anchor span/request ID phải đủ; không bịa raw branch hits, cm4-dual-prepared-v1 hoặc backend ID. Pool/case_union/case_rank được đối soát với R31 mapping; preview dựng đúng document[:320] ký tự và UTF8 byte span/hash.

Evaluation capture phải là B2 evaluation đã khóa độc lập trước khi dùng CLI. Kiểm SHA bytes gốc trước decode (một BOM được phép), full results binding/receipt seal và ordered baseline/context refs. Nếu manifest R31 gốc đã chỉ evaluation, bản capture phải giữ đúng raw SHA đã khóa trong inventory gốc. Nếu không có, raw SHA trong adapter manifest là authority của bản export độc lập do AG chịu trách nhiệm; seal kết quả không tự chứng minh nội dung được thu độc lập.

## Khác biệt được định nghĩa trước

Whitelist cố định duy nhất `/hits/*/score` và `/dual_retrieval/scored_passages/*/score`, chỉ numeric hữu hạn, không đổi field presence. Mọi diff đều xuất nguyên giá trị trước/sau ở RAW_DIFF. Không loại score tại origins. Không bỏ qua rank, refs, thứ tự pool/hits, mapping, metadata, preview hoặc need. Lệch ngoài whitelist chặn nhóm kể cả ngoài Top10; đây là gate bảo thủ, không tune sau khi xem dữ liệu.

Không diff: FIELD_EQUIVALENT (đẳng thức trường JSON, không phải raw-byte equality hoặc strict replay). Chỉ score đổi: SCORE_ONLY_DIFFERENCE, đồng thời consumer projection phải bằng nhau trong profile probe. Numeric score B2 mới được giữ trong output; không lấy score lịch sử thay vào để làm baseline trông giống.

Consumer probe dùng normalize_result, RunState.add_result, passage_review.compile_view, Engine._payload_base và _survey_preview trong memory host xác định. Profile identity/citation_v1, page5, bounded view2048byte, output-budget fixture512 chỉ để kiểm cơ học. Không đổi cap runtime. Đây không chứng minh payload thật sau fit/tokenizer/schema/visibility của profile vận hành, nên actual_consumer_bytes vẫn UNKNOWN.

## Outputs

SUMMARY.json: classification SYNTHESIZED_FROM_LOCKED_B2_POOL, scopes/observations/blocked_scopes, raw manifest hashes và ReviewREADY=false. OBSERVATIONS.json: scope4/variant, full synthesized observation và candidates đúng thứ tự policy; provenance chỉ ở host, không thêm nhãn tổng hợp vào input model. RAW_DIFF.json: raw baseline diff + whitelist + bounded consumer comparison. READINESS.json: trạng thái từng nhóm và lý do bị chặn; static origins khác session grants.

Nếu BASELINE lỗi, không xuất CONTEXT của nhóm đó. Nếu CONTEXT không khớp independent B2 refs, nhóm bị chặn; output không giả bộ đầy đủ. Lỗi global inventory/manifest/evaluation seal là INVALID, không tạo output mới. Source không sửa. Không reuse verdict/usage hoặc tạo Review receipt.

## State selector và readiness

State probe chỉ đọc JSONL prefix nguyên bytes thuộc capture inventory, bắt đầu run_created, seq tăng, identity khớp scope; latest cm_context có source_gate approved và successful original assessment action tương ứng. Prefix phải trước mọi search/Review, không in-flight/pending action/session hoặc conclusion hậu-Review. Nó không reset để biến 46 nhóm sau thành nhóm đầu. Raw/hash/span của evidence đã có và nguồn các hits phải đúng; BASELINE/CONTEXT cùng original need.

Replay prefix qua RunState, deepcopy toàn bộ state/context/events thành hai nhánh. Dùng Engine._transition_result để tiêu thụ đúng permit và lập results state từng nhánh; giữ Survey planning/closure/evidence/receipt Survey hợp lệ từ prefix chung. Sau đó passage_review.execute mới tạo session/evidence draft. Không copy quyền, session hoặc Review receipt từ nhánh BASELINE sau phân kỳ sang CONTEXT. Không reset catalog/delivered/conclusions hàng loạt. Prefix có lịch sử không hợp lệ bị từ chối, không sửa.

STATE_READINESS.json chỉ báo SIMULATED hoặc UNKNOWN với từng scope. Host probe dùng đường legacy visibility compatibility khi không có Review receipt; thiếu modern visibility receipt không được giả lập để qua guard. Validator thật được kiểm âm khi proof có mặt nhưng thiếu receipt. Do đó actual_read_permissions, modern_visibility_receipt, actual_post_fit_bytes vẫn UNKNOWN; permission_grants=[] và review_ready=false luôn giữ. Không phải campaign/continuation, state init vận hành hay quyền chạy pilot.
