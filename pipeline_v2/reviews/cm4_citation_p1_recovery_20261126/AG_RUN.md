# AG — tiếp tục 27 ca P1, không gửi lại 10 ca đã nhận

**Đã complete27/27 continuation, đủ37 bản ghi P1. Không chạy thêm inference theo các lệnh dưới.** [Kết quả và audit semantic](../cm4_citation_p1_results_20261126/REPORT.md):36strict+1formatrecovered,4outputs thiếu native-required refs, chưa positive semantic acceptance; native290pairs vẫnheld. Phần dưới lưu protocol đã dùng, hiện chưa có lệnh inference bước tiếp.

Run cũ `cache/cm4-citation-p1-context-20261126` giữ nguyên **9 success / 1 invalid**, không resume hay sửa seal. Lỗi duplicate-only Q19 đã được lưu recovery offline riêng; không có model retry. [Report](REPORT.md), [preflight](preflight_validation.json).

Namespace mới: **`cache/cm4-citation-p1-continue-dedup-20261126`**, chỉ 27 request chưa từng admitted trong parent. Bốn file payload/schema/spec/evidence của mỗi request bằng nguyên bytes bản cũ. Model/prompt/cap/evidence không đổi, không deploy. Chính sách host mới `stable_role_ref_dedup_v1` được ghi rõ, không sửa arm/prompt model.

AG kiểm profile/deployment vẫn đúng pin trong plan, rồi chạy phần còn lại:

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -c "from pipeline_v2.agent_harness.modal_qwen import _load_qwen, MODAL_FUNCTION_ID; _load_qwen(); print(MODAL_FUNCTION_ID)"

$p1Continue = 'cache/cm4-citation-p1-continue-dedup-20261126'
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p1.cli inspect --run-dir $p1Continue
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p1.cli run --run-dir $p1Continue
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p1.cli inspect --run-dir $p1Continue
```

Không chạy lại smoke/10 ca cũ: prompt/schema đã thử, chỉ host chuẩn hóa ref lặp thay đổi và đã kiểm local. Trước run mong đợi planned27/finished0, parent_summary9success1invalid, parent_recovered_decisions1, context_unfit[], bindingkhớp. `all_success` của namespace mới chỉ nói về 27 calls, không phải cả37 theo protocol cũ.

Nested `parent_summary.code_binding_matches=false` là expected do parent giữ hash host cũ, đã audit read-only. Root `code_binding_matches` của continuation phải true. Không chạy parent bằng code mới.

Khử trùng chỉ áp dụng khi JSON đầy đủ qua **schema gốc trước**, receipt/model pin hợp lệ, và chỉ xóa chuỗi ref giống hệt bị lặp trong cùng role. Giữ thứ tự lần xuất hiện đầu, không đổi relation/reason hay thêm ref. Raw reply và audit normalization được lưu. JSON lỗi/key trùng/ref ngoài enum/maxItems overflow/length/receipt sai vẫn invalid; unknown và admission chưa có result vẫn chặn, không resend.

Model pending thì poll cùng call, không thêm host deadline. Không xóa file, sửa source/reference/cap/prompt hoặc mở parent bằng code mới để chạy tiếp. Code binding đổi thì cần namespace mới theo quy trình; không sửa seal.

Sau run, dùng **analysis mới** để hợp 10 parent và 27 continuation, giữ các loại trạng thái riêng:

```powershell
$p1Report = 'pipeline_v2/reviews/cm4_citation_p1_recovery_20261126/result-' + (Get-Date -Format 'yyyyMMdd-HHmmssfff') + '.json'
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_citation_p1_recovery_20261126/analyze_results.py --run-dir $p1Continue --out $p1Report
```

Báo **9 strict + 1 offline format-recovered + 27 calls mới**; nếu calls mới cũng cần normalization, tách số đó. Không đổi historical invalid thành success hoặc nói nguyên protocol37/37PASS. Tính chi phí parent49.951input/2.402output/259.782,79ms đúng một lần, cộng usage mới; ca invalid đã tiêu vẫn nằm trong tổng. Input27 ca dự kiến129.529token, không có retry10 ca.

Đánh giá semantic trên nguồn/refs, không coi formatting recovery là sửa được suy luận. Nhãn Q19 vẫn là model-derived, chưa adjudicate đúng/sai; Q58 binary negatives và strong links/disputed giữ riêng như kế hoạch. Native290pairs vẫn chưa chạy; không tạo citation edges hay nới native validator.

Nếu phải prepare continuation mới trước khi inference (binding/path đổi), namespace riêng:

```powershell
$p1Continue = 'cache/cm4-citation-p1-continue-dedup-' + (Get-Date -Format 'yyyyMMdd-HHmmssfff')
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p1.cli prepare-continuation --run-dir $p1Continue --parent-run cache/cm4-citation-p1-context-20261126
```

Chỉ làm khi chưa gửi calls ở namespace continuation khác; không tạo hai continuation để gửi trùng27. Runner pin parent inventory và chặn nếu parent xuất hiện admission/result mới.
