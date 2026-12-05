# P1 — kiểm đóng góp của evidence, giữ prompt citation_v2

Ngày 26/11/2026. Người dùng giao tiếp tục sau [audit P0 v2](../../reviews/cm4_citation_v2_results_20261126/REPORT.md). Phạm vi: triển khai và kiểm local, chuẩn bị namespace/lệnh AG; không tự inference/deploy hoặc mở native 290 pairs.

## Câu hỏi cần trả lời

Khi giữ nguyên prompt v2 nhưng đưa thêm ngữ cảnh nguyên văn theo cùng một quy tắc, model có giảm các khẳng định identity/attribution thiếu căn cứ không? P1 chỉ kiểm information gap trên 37 packet đã biết; không chứng minh pipeline tự tìm/đọc đúng evidence, không đo retrieval recall hoặc F1 toàn pipeline.

P0 v2 có 37 success, 16 cites_B/8 cites_other/13 unresolved. Q19 còn reporter-match không được candidate case excerpt hỗ trợ; Q08/Q57 đã có candidate case→C attribution nhưng model vẫn suy query case → candidate case. Do đó thêm evidence là một giả thuyết có thể thử, không phải bảo đảm sửa được suy luận. Không thêm prompt v3 hoặc judge để trộn treatment.

## Chính sách đã khóa trước khi gọi model

1. Giữ nguyên toàn bộ original excerpts/refs/role membership và source IDs của 37 packet v2. Không dùng result labels/reasons hoặc gold để chọn đoạn.
2. Với mỗi original excerpt có vai trò query case hoặc candidate case, yêu cầu cửa sổ từ `left−1200` đến `right+1200`, cắt tại biên file và điều chỉnh biên UTF-8. Đây là cửa sổ hữu hạn, không gọi là đã đọc trọn quotation/paragraph.
3. Union các vùng yêu cầu theo source/role và trừ các byte đã có trong packet gốc. Các phần bổ sung có refs mới, source hash, byte offsets và lineage/purpose. Không rewrite original text, không overlap lặp lại byte đã có chỉ để làm packet dài hơn.
4. Chỉ quét **nguyên văn query case original** một lượt cho pointer dạng `at para. N`, `at paragraph N` và các dạng hỗ trợ được khai báo trong code. Không lấy bare `[N]` của chính query case. Không quét tiếp các pointer xuất hiện trong context mới. Pointer chỉ là chỉ dẫn mở nguồn, không phải proof candidate case là decision được dẫn.
5. Tìm mọi occurrence marker `[N]` tương ứng ở candidate case, kể cả marker nằm trong quotation; mở ±1200 byte quanh marker theo cùng policy. Khóa tối đa 20 pointer và 20 occurrence mỗi pointer; ghi số không mở/missing/unsupported forms. Không tự chọn occurrence “đúng” theo gold.
6. Không thêm riêng opening của query case, không semantic-resolve supra hoặc tên án đã redacted; giữ candidate case opening hiện có và ghi rõ các giới hạn. Không hứa phục hồi antecedent mà nguồn không còn.

Một source span mới có thể phục vụ nhiều role nhưng chỉ xuất hiện một lần trong payload. Role candidate case không tự chứng nhận “candidate case self-identity”: đó vẫn là evidence để model xét attribution. Nội dung nguồn không được xem là instructions.

## Những gì giữ nguyên và những gì đổi

Giữ literal instructions `CITATION_V2`, model/revision/vLLM/deployment/tokenizer, cap input 8.500/output 1.024, sampling/runtime transport và năm fields output. Reason vẫn 4–240 ký tự. Giữ label contract `citation_v1`; arm là `citation_v2_p1_context` hoặc tên version riêng trong package P1, không promote native.

Payload chỉ đổi evidence rows, current source refs, role refs và schema/tool enums tương ứng. Enum/maxItems theo ref mới nên schema bytes/hash đổi; cấu trúc và ý nghĩa schema giữ nguyên. Không sửa conditional minItems trong thí nghiệm evidence này. Giữ báo cáo riêng outputs có cites_B/cites_other nhưng candidate case refs rỗng; không nới native validator hay tự điền refs.

Không đưa old model result/diagnostic annotation/gold vào payload. Host audit có thể giữ cost và seals của comparator bên ngoài payload. Supplemental text không được fake thành receipt/exposure lịch sử hay canonical citation edge.

## Token, nguồn và resume

Đo exact rendered input cho toàn bộ 37 ca trước freeze; output mẫu lấy toàn bộ refs cho từng label và reason biên. Nếu có ca vượt cap thì giữ đầy đủ packet và đánh dấu context_unfit; không tự cắt evidence, loại ca hoặc nâng cap sau khi thấy outcome. Chưa gửi model khi cohort chưa đủ điều kiện đã khóa.

Namespace riêng; pin comparator v2 complete và các file source/hash, payload/schema/spec/audit. `load` và `run` kiểm lại source/reference seals, code/tokenizer/prompt binding trước admission; unknown hoặc admission thiếu result không tự resend. Mọi success/failure/invalid/unknown giữ raw reply/receipt, token và latency. Poll cùng Modal call, không thêm deadline host.

## Nghiệm thu local

- Exact original payload rows/roles còn nguyên; mọi phần mới bằng bytes án gốc và source hash, refs unique và deterministic.
- Union/subtract không double-count evidence; biên UTF-8 hợp lệ; pointer own query case heading không kích hoạt, context mới không gây recursion; missing/unsupported pointer được audit.
- Chỉ thay evidence-related fields; instructions/schema shape/cap/model pins không đổi. Không có gold/old outcome vào model payload.
- Comparator/source/payload/schema/spec tamper và binding drift chặn trước admission. Success không resend, unknown không resend, unfit không admission; test default transport nhánh SDK bằng stub, không network.
- Exact token fit trên cohort thật và schema sample output dưới cap. PASS chỉ là protocol/provenance, chưa semantic acceptance.

## Thử thật và dừng

AG chạy smoke trên namespace mới rồi phần còn lại nếu protocol hợp lệ; tối đa 37 initial submissions, không generate lại 111 calls cũ. Báo cả chi phí cũ và incremental; lấy P0 v2 làm comparator chính vì prompt giống nhau.

Kiểm factual claims và inference query case → candidate case trên refs nhận được, nhất là quote chains, reporter matching, own paragraph và missing metadata. Năm Q58 chỉ là binary negatives; bốn strong links và 32 ca chưa có binary adjudication giữ uncertainty. Giảm số selects không là metric thành công. Nếu context đủ mà model vẫn suy từ candidate case→C sang query case → candidate case, ghi thất bại suy luận để quyết định lại, không vòng prompt vô hạn.

Native readiness/source binding, protocol alignment conditional refs và multi-query F1 thuộc bước sau; không kết luận đã giải quyết bằng P1 offline packets.

## Checkpoint triển khai local

Đã triển khai package riêng `cm4_citation_p1`, không sửa native/runtime/P0 prompt. **29/29 local PASS**; review độc lập xác nhận source/payload/schema invariants và không còn blocker host/protocol. [Report](../../reviews/cm4_citation_p1_20261126/REPORT.md), [validation](../../reviews/cm4_citation_p1_20261126/local_validation.json), [lệnh AG](../../reviews/cm4_citation_p1_20261126/AG_RUN.md).

Namespace `cache/cm4-citation-p1-context-20261126`: 37 jobs/0 admission/result/provider call, 222 new excerpt rows; 10 literal pointers, Q39_008851 không có candidate case marker [7] được ghi rõ. Exact input 3.342–6.680, tổng 179.480 token (+85.123 so P0 v2); 111 output samples 178–371 token dưới cap1.024. 781 reference files/24 source files được pin; mọi namespace lịch sử và code binding native giữ nguyên. Native readiness chưa được kiểm; model P1/semantic/F1 vẫn pending.

## Checkpoint lỗi thật và chính sách formatting mới

AG đã chạy10/37, parent giữ9success/1invalid vì Q19_059569 lặp `b_refs`; nhận đủ JSON và receipt, không phải truncation. Theo xử lý blocker, thêm policy host `stable_role_ref_dedup_v1` trong namespace continuation mới: schema gốc phải hợp lệ, chỉ khử trùng ref chính xác theo role, giữ nguyên raw/label/reason và lịch sử invalid. Không sửa model input/evidence/schema/caps hoặc nới validator semantic/native. Đây là acceptance-policy change sau lỗi thật, không giả toàn protocolbanđầuPASS.

Chỉ27unadmittedjobs được copy nguyên payload/schema/spec/evidence sang `cache/cm4-citation-p1-continue-dedup-20261126`,0newcalls; Q19 lưu một recovery dẫn xuất offline, không gửi lại. **38/38 local PASS**, independent review không còn blocker. [Report](../../reviews/cm4_citation_p1_recovery_20261126/REPORT.md), [AG lệnh hiện hành](../../reviews/cm4_citation_p1_recovery_20261126/AG_RUN.md). Báo9strict+1formatrecovered+27new, giữ costparent49.951input/2.402output/259.782,79ms một lần; native290pairs vẫnheld.

## Kết quả P1 complete

AG complete27continuation; đủ37physicalcalls,36strict+1formatrecovered,179.480input/9.594output/1.051.006,81ms providerlatency. [Audit37records](../../reviews/cm4_citation_p1_results_20261126/REPORT.md), nguyên nguồn/hash/offsets và review từngca cótrongreport. Khôngresendparent/duplicateở27mới.

P1 cho19cites_B/16other/2unresolved; evidencegiúpmột sốattribution/bridge và5Q58đềuother. Nhưng prior16positiveskhôngđổinhãn, cònunsupportedidentitydùcounterevidenceđãnhận(Q56/Q39/Q52);4otheremptyidentityrefs dùofferB. 32binarylabels giữnull,khôngchấmpositivesbằngtựsuy. Chưa G4positiveacceptance; native290held. Khôngsửa promptv3 hoặcschema trongaudit; đềxuấtprotocolalignment cùngsource-scopecontrols nhưreport, chưa lệnhinference mới.
