# P0 sau 74 responses v1 — chuẩn bị prompt citation_v2

Ngày 26/11/2026. **Giữ native review ở trạng thái chưa chạy.** P0 v1 đã qua protocol/decoder, nhưng có lỗi factual và attribution trong reason; chưa đủ semantic acceptance. Lần này chỉ thêm arm prompt `citation_v2` trong response probe, chưa thay prompt/contract native. Không inference/deploy bởi Codex.

## Kết quả v1 đã đối chiếu lại

[Audit 74 receipts](v1_audit.json), [toàn bộ quyết định](v1_decisions.json), [ví dụ nguyên văn/hash/offsets](v1_evidence_examples.json), [hash namespace đã complete](v1_namespace_hashes.json). 74 unique call IDs, toàn bộ success/received/stop, schema/refs/token parity và model/revision/vLLM/GPU đúng pin. 0 canonical edges.

| Arm | Calls | Nhãn | Input | Output | Provider latency ms |
|---|---:|---|---:|---:|---:|
| legacy_frozen | 37 | 10 same / 11 different / 16 insufficient | 74.710 | 8.481 | 843.965,49 |
| citation_v1 | 37 | 24 cites_B / 11 cites_other / 2 unresolved | 83.516 | 6.160 | 620.346,75 |
| Tổng đã tiêu | 74 | Không phải nhãn gold | 158.226 | 14.641 | 1.464.312,23 |

Tăng từ 10 lên 24 positive là **dịch chuyển phân bố**, chưa phải phép đo false positive. Trong 37 ca đã có quyết định, chỉ 5 Q58 có binary expected label `not_select`, và cả 5 đều được v1 trả `cites_other`. 32 ca còn lại giữ `null`; không tự đổi nhãn từ `different_decision_evidence` thành ground truth. Không có positive controls được adjudicate binary, nên chưa chứng minh được positive semantic acceptance hay recall.

Dù vậy, có lỗi lý do kiểm được trực tiếp trên packet: Q52 nói B [78] chứa nguyên văn A trong khi B nói Atlantis Two/cylinder heads; Q47 tự gán Mosley khi B excerpt không có tên đó; Q19 gán reporter 244 F.T.R. 256 không xuất hiện trong B excerpt. Q22 dùng B trích C như chứng cứ nhận diện B; Q49 có vấn đề attribution dù nhãn pair vẫn disputed. Đây là lý do giữ native, không phải phép suy “chọn ít hơn thì tốt hơn”. Phản biện độc lập cũng xác nhận các giới hạn và lỗi này.

Việc v1 thay identity-only instructions và nhấn mạnh các ngoại lệ thiếu metadata là **giả thuyết nguyên nhân hợp lý**, chưa được chứng minh nhân quả từ lượt P0 này. V1 đồng thời đổi prompt/schema so với baseline và chỉ có một generation mỗi arm/case.

## Điều thay đổi ở v2

Prompt mới yêu cầu một bằng chứng trong excerpts nối nguồn A đang nhắm tới với **B chính nó**, xét cả counterevidence. Quote trùng chỉ có thể chứng minh B đang dẫn C; cần attribution/context riêng cho A→B. Không bịa nội dung đoạn, thẩm phán, reporter hoặc ngày. Trùng parties/judge/topic/paragraph number không đủ.

Vẫn cho phép nhận diện từ tổ hợp ngữ cảnh khi thiếu reporter hoặc không có exact quote. B trích C vẫn có thể được A viện dẫn; không có quy tắc cấm B trích C hay bắt thêm header identifier. Thiếu metadata không tự chứng minh khác án và cũng không tự cung cấp bằng chứng dương.

Giữ nguyên schema năm fields, ba nhãn, reason 240 ký tự, output cap 1.024, excerpts/roles/current refs, model/deployment/tokenizer và source provenance. Không thêm judge, reasoning fields hay phase. `citation_v2` ở đây là **prompt version của P0**, còn `decision_contract='citation_v1'` là schema/contract chưa đổi. Native runtime và registry v1 giữ nguyên cho tới khi kiểm model thật; không âm thầm sửa phiên bản đã chạy.

P0 mới chỉ chuẩn bị **37 new calls cho v2**. Comparator là 74 responses legacy/v1 đã complete, được audit và khóa file hashes trong plan mới; không trả phí sinh lại baseline. Lịch chạy và generation variability vẫn là giới hạn của phép so reuse, không gọi đây là thí nghiệm random hóa đồng thời.

Runner thêm inspect archived read-only `--allow-code-drift`: vẫn kiểm seals/request/results/runtime receipts, chỉ cho phép đọc khác code binding; **run không được dùng cờ này** và vẫn bác binding drift. Reference không đủ/khác pin/tampered bị chặn; thay bất cứ reference file đã khóa nào cũng chặn run v2 trước submission tiếp.

Code thay đổi nằm ở `cm4_citation_probe/core.py`, `cli.py`, `prompts.py` và `tests/test_probe.py`. Không sửa code `context_manager_v2` hay native adapter trong lượt này.

## Nghiệm thu và bước tiếp

Xem [validation local](local_validation.json), [preflight](preflight_validation.json), [review độc lập](independent_review.json), [hướng dẫn AG](AG_RUN.md). Những kiểm tra này chỉ chứng minh code/version/protocol/token fit; chưa chứng minh v2 suy luận tốt hơn. Giữ nguyên toàn bộ kết quả v1; không có new provider calls trong lượt Codex này.

Bản chốt **15/15 local tests PASS**, code binding ổn định. Namespace `cache/cm4-citation-p0-v2-20261126` có 37 jobs, 0 admission/result; exact input 1.996–3.271 token, tổng input dự kiến 94.357 token, output mẫu tối đa 117 token dưới cap 1.024. Đây là output mẫu theo schema, chưa phải output model. Pin 557 reference files; kiểm lại toàn bộ namespace cũ không thay đổi và native code/prepared binding giữ nguyên.

AG smoke rồi chạy đủ 37 nếu protocol hợp lệ. Kiểm năm Q58 riêng; audit factual claims/attribution từ refs trên từng packet, đặc biệt Q52/Q47/Q19/Q22/Q49. Theo dõi bốn strong links nhưng không giả chúng thành positive gold. Báo cả abstention, changed decisions và chi phí cũ/mới; giảm `cites_B` đơn thuần không đủ qua gate. Chưa chuyển sang native 290 pairs hoặc tuyên bố cải thiện COLIEE F1.
