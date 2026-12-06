# Prompt giao AG — đối chứng decision policy Qwen3.8

Bạn được giao chạy và đánh giá **gói source-need decision policy** của ngày06/12/2026. Đọc REPORT.md, READY.json, PLAN.json, COST_BUDGET.json và kế hoạch `pipeline_v2/docs/plan/CM4_SOURCE_NEED_DECISION_POLICY_20261206.md`. Chỉ dùng lệnh của gói đã được LOCAL_READY, không tự prepare/reseal để né mismatch.

## Phạm vi

- Giữ Qwen/Qwen3.8-27B-FP8 đúng model/revision/runtime/function pins. Không fallback3.6, không deploy hoặc chạy full-case.
- Đợt1 gồm12sourcepackets×2arms=24generation calls, tối đa1runtime inspection,0retry/embedding/reranker. Baseline và treatment cùng source/context/native assessment schema/selectors/caps; chỉ policy guidance khác.
- Không thực hiện retrieval trong query case, không thêm context_query/toolBM25/dense. Phần này làm sau đánh giá policy. Không chạy16follow-up calls, không tự tăng budget/1024outputcap; đợt2 chưa READY và cần kế hoạch riêng sau review.
- Không nhập checkpoint/survey của run retired/cancelled. Owneractive thì dừng, không tự clear/retire/resume task khác.

## Trước execute

Chạy dry-run local theo AG_RUN.md. Xác nhận READY và artifact pins, rendered prompts/token caps,24requests và modelQwen3.8. Lệnh thật phải đọc owner bằng lookup có sẵn, chặn trước tạo admission/calls nếu có global owner; không suy tasks0 là đủ quyền clear.

## Chạy và thu

Chạy đúng lệnh trong AG_RUN.md, lưu stdout/stderr đầy đủ. Reuse savedcall khi gián đoạn; admission thiếu callID là unknown, không resend. Giữ request/admission/submission/raw/receipt, native proposed/effective decision, flags explicit/fallback, context/state/events/hostvalidation. Invalid không tự retry; các cell độc lập được tiếp tục đúng finiteplan, phải giữ invalid trong denominator.

Áp dụng `pipeline_v2/docs/CM4_AG_MONITORING.md`: theo dõi toàn bộ logs CPU/coordinator/controller/helper/checkpoint/error/unknown và tiến triển, không chỉ dòngcuối. Phép đo này là24one-shot cells, không full-agentloop: không coi repetitions/overlapping source probes là infinite loop. Dừng ngay model/source/target mismatch hoặc nguy cơ duplicatecall. Nếu cần cancel chỉ đúng savedcall thuộc gói; không hủy app/workload khác hoặc xóa state. Check childcalls đã submit; cancelCPU không bảo đảm GPUchild dừng. Không gọi model mới để đánh giá kết quả.

## Đánh giá sau khi thu xong

Chỉ sau generation mới mở reviewerlabels/rubric trong packets.json để chấm. Model requests tuyệt đối không nhận category/reference/expecteddecision/notes hoặc candidate gold IDs.

Với mỗi packet và arm, báo:

1. Model proposed action/decision, selectedsource span/refs, attribution, context_complete và sufficient_for_search (explicit hay fallback), missing_context/reason hoặc retrieval_query.
2. Native host accepted/rejected/coerced gì, vì sao; effective state là approved/screened/unresolved hay action khác. Chỉ chuẩn schema không chứng minh quyết định đúng.
3. Chấm `supported / contradicted / incomplete / unresolved` bằng nguyên văn query case và hash/offsets. Không ép mọi contextprobe thành need_more_context: C01–C04 cho phép scopedgroundedsearch nếu có căn cứ. Chấm logic lời giải thích nữa, không chỉ nhãn.
4. Với need_more_context: đã chỉ phần thiếu, ảnhhưởng tới proposition/source target và vùng cần đọc chưa? Có chỉ đòi phục hồi tên bịsuppress không? Đợt1 chưa đọc tiếp nên **resolution sau đọc là not_measured**, không tự tuyên bố đã giải quyết.
5. Với search_needed: scope/nội dung đủ rõ chưa, có giữ uncertainty và evidence không? Không thưởng cho mọi query chỉ vì đã chuyển sangsearch. Với no_search: không chấp nhận lý do chỉ vì tên bịche/citationđãhiện.
6. So baseline/treatment: tốt hơn/khôngđổi/kémhơn/chưađủbằngchứng. Bốn no-source controls phải kiểm false-search; các trường hợp uncertainty giữ nguyên, không chọn nhãn đẹp để tuyên bốPASS.

Packet refs do assistantreview, không phảigoldCOLIEE. C01/C02/C03 giao nhau/correlated; không báo12samplesđộc lập, không statisticalclaim. Không sửa packet/reference sau khi nhìn output. Nếu bất đồng rubric, ghi rõ source evidence và kết luận reviewer của bạn riêng, giữ dữ liệu gốc.

## Output trả Codex

- Lệnh/exitcode/full logs; READY/PLAN hashes; SDKworkspace/runtime/source/model pins; cap đúng24generation+1inspect, báo actualcallIDs riêng.
- Toàn bộ journal/report/native host evaluations/raw/receipts và bảng chấm12packet×2arms; báo dữ liệu còn thiếu/invalid/unknown rõ.
- Requests/tokens/providerlatency/startup/transportwait/hosttime/billedGPUmoneyunknown, gồm tất cảcelllỗi; không dùng walltime thay providergenerationtime.
- Tổng hợp suppress-onlyrefusal, citation-presentnosource, unnecessarycontext, false-searchcontrols, explicitsufficientfieldrate, hostcoercion và invalidrate. Contextresolution, retrievalrecall và COLIEEF1 ghi not_measured.
- Khuyến nghị giữ/sửa/dừng policy với evidence; không tự chạy rerun/đợt2/deploy hoặc đổi policy sau kết quả.
