# CM4 citation_v1 — triển khai local, 26/11/2026

Đã triển khai phần runtime và chuẩn bị thử nghiệm theo [kế hoạch](../../docs/plan/CM4_CITATION_RECONSTRUCTION_TASK1_20261126.md). **145/145 kiểm tra local đạt**; chưa gọi model thật, chưa deploy, chưa kết luận semantic hoặc F1 tốt hơn. [Validation](validation.json), [lệnh AG](AG_RUN.md).

## Thay đổi thực chất

- Giữ survey → retrieval → đọc/review B → final hiện có. Không thêm judge hoặc một lượt gọi model bắt buộc mới. Retrieval vẫn tìm rộng; similarity/score không quyết định prediction.
- Trước final dương, action `request_identity_check` hiện có nhận thêm `target_status=bound|unbound`. Host đóng `source_hypothesis` từ query ID, hash A và các span A model chọn. `bound` xác nhận phạm vi một nguồn được A nhắm tới; không đòi có tên án, docket hay reporter.
- Final có đúng năm fields: `citation_relation`, `a_refs`, `identity_refs`, `b_refs`, `reason` (4–240 ký tự). Ba nhãn là `cites_B / cites_other / unresolved`; bỏ output `identity_relation`, `bridge`, `decision`, `disposition` khỏi final profile mới. `b_refs=[]` hợp lệ; không đòi chứng minh entailment như Task 2.
- Dùng `citation_edges` làm kết quả chính. Prediction là hợp unique B có cạnh `cites_B`, không qua `_case_assessment`, selector `supported`, hoặc host citation auto-select. `candidate_conclusions` giữ phép chiếu tương thích để quản lý công việc, không làm nguồn chọn thứ hai.
- Negative chỉ thuộc nguồn A đang xét. Negative ở target khác không xóa cạnh dương của B. `unresolved` vẫn được đếm riêng sau final; chưa mở B vẫn pending. Kết thúc có unresolved không bị báo complete đầy đủ.
- Giữ direct negative trong lượt review hiện có: cùng contract gọn, kiểm readiness/received refs; `cites_other` khẳng định target đã rõ, `unresolved` giữ target unbound. Positive tiếp tục dùng bước khóa packet sẵn có.
- Bổ sung điều hướng vùng A vào chính `read_query_citation_context`: tối đa 12 preview đoạn mỗi trang, có previous/next; chọn vùng để đọc nguyên văn. Xem preview/trang không giả thành raw delivery hay assessment. Không thêm phase.

Model quyết định ý nghĩa viện dẫn. Host kiểm cấu trúc, vai trò A/B, ref đã nhận, nguồn/hash/offset và bound scope; host không chứng minh semantic của `bound` hay `cites_B`. B trích C không tự động bị bác; thiếu metadata không tự động chứng minh khác án.

## Phiên bản và trạng thái

CLI CM4 mới với `--survey-first` và adapter `cm4_review_replay prepare` mặc định `citation_v1`. Có thể pin rõ `--decision-contract citation_v1`. Shared `Engine` và CLI không survey-first giữ mặc định legacy cho các caller khác. Mỗi run khóa một contract trong config/prompt/code binding; không chạy hai tiêu chí song song, không đổi contract khi resume.

Cạnh chứa hypothesis ID/revision, source scope, query/need/B, packet ID, source binding, refs, request/action ID, relation và reason. Resume dựng lại từ durable context; final theo `(query,B)` đã khóa, không có tự động rejudge/supersession trong bản đầu này. Nhu cầu khác có thể ghi cạnh khác. Commit kiểm nguồn; controller completion và evaluator freeze kiểm lại nguồn của cạnh dương. Operator/error stop giữ cạnh đã commit và trạng thái partial, không phải chứng nhận mới rằng corpus vừa được kiểm lại.

## Kiểm tra đã thực hiện

| Nhóm | Kết quả | Evidence |
|---|---:|---|
| Citation contract + passage/live/runtime/query/guard + probe | 91 PASS | [log](unit_final.log), [runner receipt](unit_final.json) |
| Evidence packet, survey prompts, raw fit | 36 PASS | [log](additional_regression.log) |
| Prompt registry và source gate | 14 PASS | [log](prompt_source_regression.log) |
| Native integration dùng citation schema mới | 4 PASS | [log](native_integration.log), [receipt](native_integration.json) |
| Legacy event replay | 3.451 event; 832 guard outcomes khớp | [differential](full_event_differential.json), [wrapper](replay_legacy_guard.py) |

Integration kiểm select/negative → union, permit tiếp, partial, evaluator, resume idempotent/crash và unknown không resend bằng local scripted controller. Unit kiểm positive không doctrine refs/assessment, empty B evidence → unresolved, unbound không positive, nguồn drift, khóa contract, rebuild cạnh và local negative không xóa positive. Differential đọc ledger lịch sử read-only, giữ state/usage/prediction 14 B và queries; wrapper ghi report mới, không ghi đè benchmark cũ. Đây không phải benchmark tăng tốc mới.

Implementer đã giao code; tester độc lập đã được giao review nhưng cả hai dừng do giới hạn usage của model. Main hoàn tất phần còn lại, kiểm code và chạy kiểm tra trên đây. **Không tuyên bố có independent review cuối hoàn chỉnh** hoặc âm thầm thay model reviewer.

## Token và namespace thử thật

[Token preflight](token_preflight.json) dùng tokenizer/template pin thật: fixture review 2.524 input token, final 1.382; output mẫu biên 16 unique refs + reason 240 ký tự tối đa 284 token, dưới cap 1.024. Đây là kiểm khả năng chứa schema, không phải chứng minh model xuất đủ hoặc structured decoder trên worker compile được.

P0 `cache/cm4-citation-p0-preflight-20261126`: **37 quyết định lịch sử × 2 arm = 74 initial submissions**, 0 admission/provider call. Arm legacy giữ đúng bytes payload/instructions lịch sử; schema wire được dựng từ offered tool gốc. Arm mới đổi contract trên cùng excerpts/refs; thứ tự arm đảo luân phiên. Rendered input 1.465–2.978 token; output mẫu trên role refs lịch sử tối đa 117 token. Một ca pending trong 38 hồ sơ không được bịa thành quyết định. Không đọc gold/annotations vào payload; probe không ghi canonical citation edge và không giả rằng target cũ đã được bind theo runtime mới.

Native replay `cache/cm4-citation-review-021095-preflight-20261126`: import đúng **58 permit / 290 pairs / 166 B / 472 passages**, preview đầu 1.976 input token, 0 provider request. Reuse discovery đã freeze; đây chưa phải phép so toàn pipeline và không đo lại retrieval recall. Code/source/plan seals và prepared bindings đã kiểm lại.

Hai namespace chỉ là preflight local. ID controller ghi trong plan cần AG xác minh theo profile đang dùng trước inference. Code host mới không yêu cầu deploy worker; khả năng compile schema vẫn phải qua real smoke. Không sửa seal namespace cũ để đổi pin/code.

## Còn phải kiểm bằng model thật

Theo phân công repo, AG/người dùng thực hiện inference. P0 trước: schema completion, refs, token/latency/unknown và chẩn đoán paired trên nguyên evidence. Nhãn model không thay gold; ca disputed giữ chưa xác định. Sau đó mới cân nhắc native P1/P2 và paired multi-query P3 theo gate của kế hoạch. Chưa có kết quả actual-model, semantic acceptance, chi phí live hoặc so micro P/R/F1 sau sửa. Chưa commit/push.
