# P1 evidence ablation — triển khai và preflight local, 26/11/2026

Đã triển khai [P1](../../docs/plan/CM4_CITATION_P1_EVIDENCE_20261126.md) trong package mới `pipeline_v2/experiments/cm4_citation_p1/`, chuẩn bị đủ **37 packet mới**, chưa gửi model. **Không sửa runtime native, prompt v2, contract năm fields hoặc các cải tiến evidence/host hiện hành.** Native 290 pairs vẫn chưa chạy. [Lệnh AG](AG_RUN.md).

## Thay đổi evidence

Giữ nguyên original excerpts, refs, role membership và thứ tự của từng packet P0 v2. Mỗi A/B role span được mở thêm ±1.200 byte, union theo nguồn và trừ byte đã có. Chia ở biên role để không đưa một vùng không liên quan vào identity role; cùng một vùng mới chỉ xuất hiện một lần dù có nhiều role.

Một lượt quét **original A** tìm literal `at para. N`/`at paragraph N` và các dạng single-number hỗ trợ, mở cửa sổ quanh các marker B tương ứng. Không lấy bare `[78]` của A làm pointer, không quét tiếp pointer trong context mới. Marker B nằm trong quotation vẫn là vùng được mở, chưa phải proof B là nguồn A dẫn; pointer context chỉ nhận content role. Các dạng range/list chưa hỗ trợ được ghi vào unfulfilled thay vì chọn ngầm số đầu. Cap 20 pointer và 20 occurrence mỗi pointer được khóa trong policy.

Không mở riêng header A, không suy nguồn của supra hoặc phục hồi tên án bị che, không hứa cửa sổ là toàn paragraph/quotation. Original B opening được giữ. Các phần mới có source hash/UTF-8 byte offsets/ref lineage/request purpose trong `evidence.json`; đây là **planned offline delivery**, không giả received/exposure/assessment lịch sử.

## Kết quả preflight trên toàn cohort thật

[Validation](preflight_validation.json), [từng ca](case_preflight.json), [raw source previews và provenance](source_previews.json), [hash namespace lịch sử](historical_namespace_hashes.json), [script prepare/kiểm](prepare_final.py).

| Phép kiểm | Kết quả |
|---|---|
| Cohort | 37 cases, không pending case giả hoặc loại ca khó |
| Evidence mới | 222 excerpt rows, 10 literal pointers |
| Chưa đáp ứng | Q39_008851: A nêu para.7, nguồn B không có marker [7] |
| Exact rendered input | 3.342–6.680 token, tổng 179.480 |
| So với P0 v2 | +85.123 input token; không gọi là tiết kiệm |
| Output mẫu theo schema | 111 samples, toàn bộ allowed refs + reason 240 ký tự: 178–371 token |
| Caps giữ nguyên | 8.500 input / 1.024 output; 0 context_unfit |
| Pin và provenance | 781 reference files, 24 raw source files |
| Model requests | 0 admission, 0 result, 0 provider calls |

Namespace cuối: `cache/cm4-citation-p1-context-20261126`. Tất cả 37 packet giữ literal instructions/cap giống P0 v2, và full payload ngoài evidence/roles/ref enums giữ nguyên. Schema **structure** giống, nhưng enum/maxItems theo refs mới nên schema hash đổi. Không sửa conditional minItems để trộn protocol treatment vào evidence ablation.

Không cấp old model reasons/labels, annotations hoặc gold vào model payload. Comparator P0 v2 đã complete được kiểm seals/model/token/raw output; tổng 111 calls cũ (252.583 input/20.989 output) vẫn là chi phí lịch sử, không gửi lại. Chỉ 37 new initial calls dự kiến cho P1.

## Kiểm local và resume

Xem [local validation](local_validation.json), [test log](local_tests.log), [review độc lập](independent_review.json). Các test dùng synthetic format fixtures cho thuật toán và original frozen/source packets cho integration; không dùng đoạn án tự bịa làm semantic control.

Bản chốt **29/29 local tests PASS**: 5 evidence-format/coverage, 9 P1 integration/state và 15 regression P0. Code binding giữ nguyên trong lượt kiểm cuối; reviewer độc lập không còn confirmed blocker trong phạm vi host/protocol. Chưa có actual-model P1 result.

Kiểm union/subtract không đếm lặp, UTF-8, role boundaries, quoted marker, own-A heading, one-pass pointer, ranges/missing; giữ nguyên old packet/non-evidence fields. Kiểm fresh namespace, model/method pin, comparator complete, source/reference/request/evidence tamper, binding drift, admission thiếu result, success/unknown/invalid không resend, revalidation giữa hai calls và context_unfit chặn toàn cohort. Test default transport dùng adapter thật với SDK stub, không network.

Loader kiểm sources/reference/payload/schema/spec/evidence hashes trước admission; binding drift bị bác trước lock. Giữ cùng call khi Modal pending (`wait_seconds=None`); mọi status có raw reply/receipt/usage được giữ. Sample output fit không chứng minh remote decoder hoặc model semantic đã đạt.

Guard bổ sung buộc comparator có cùng literal instructions, canonical payload/schema và exact frozen renderer/header/tokenizer trước expansion. Một lượt kiểm trước guard bị loại do binding thay đổi trong lúc chạy; một fixture unfit ban đầu mock cả token count comparator nên bị guard chặn đúng. Log cả hai được giữ (`local_tests_before_final_guard.log`, `local_tests_mock_guard_conflict.log`); fixture đã chỉ mock packet mới, không sửa production để vượt test.

## Giới hạn và điều kiện chạy tiếp

P1 là phép thử evidence offline, **không kiểm native model tự chọn/đọc nguồn** hoặc các phase end-to-end. Current native code binding và namespace native preflight vẫn khớp. Supplemental packet không tạo source hypothesis bound, readiness hoặc canonical edge.

Schema vẫn cho `identity_refs=[]`; native không nhận cites_B/cites_other khi thiếu B evidence. Summary P1 báo `missing_native_required_B_refs` riêng và `native_bound_scope_readiness=not_assessed`; rỗng danh sách thiếu refs cũng không có nghĩa native-compatible đầy đủ. Không nới validator hoặc tự điền refs.

Năm Q58 vẫn là negative controls; 32 ca khác chưa binary adjudicate. Theo dõi strong links nhưng không giả positive gold. AG cần đánh giá factual/attribution bằng refs đã nhận; nếu thêm context mà vẫn lấy B→C làm A→B hoặc bịa reporter, ghi thất bại suy luận. Không suy cải thiện từ ít cites_B hơn, không tự thêm prompt v3/judge/đổi model/mở native. Chưa có kết quả model P1, semantic acceptance hay COLIEE F1 mới; chưa deploy/commit/push.
