# Kết quả P0 v2 và quyết định bước tiếp — 26/11/2026

Cập nhật triển khai: người dùng đã giao tiếp tục; [P1 evidence đã được triển khai/prepare local](../cm4_citation_p1_20261126/REPORT.md), 29/29 tests PASS, 37 packet mới và 0 provider calls. [Lệnh AG hiện hành](../cm4_citation_p1_20261126/AG_RUN.md). Báo cáo dưới đây giữ checkpoint audit trước triển khai; native vẫn chưa chạy.

**Giữ native 290 pairs chưa chạy. Không tự thêm prompt v3.** Đề xuất bước tiếp là P1 bổ sung evidence theo quy tắc cơ học, giữ nguyên prompt v2 để kiểm riêng giả thuyết thiếu thông tin. Lượt Codex này chỉ audit và viết đề xuất, không sửa solver/runtime/schema, không prepare hay gọi model mới.

## Đã kiểm lại từ artifacts

[Validation](validation.json), [37 quyết định đối chiếu](decisions.json), [nguyên văn/hash/offsets các ca chính](evidence_examples.json), [hash namespace complete](completed_namespace_hashes.json). Hai subagent review read-only đã được giao riêng semantic/evidence và protocol/native compatibility; kết luận được Main đối chiếu artifacts. Schema được đọc UTF-8, không có maxLength violation.

37/37 success/received/stop, không invalid/failure/unknown; model/revision/vLLM/GPU/input-token pin hợp lệ, 0 canonical edges. Phân bố **16 cites_B / 8 cites_other / 13 unresolved**. Chi phí v2 thật **94.357 input / 6.348 output token; 494.541,39 ms provider latency**. Tổng cả ba arm đã tiêu **111 calls / 252.583 input / 20.989 output token; 1.958.853,62 ms provider latency**. Đây không phải wall time hay tiền GPU; không cộng lặp startup_seconds của mỗi receipt.

22 reason dài đúng 240 ký tự. JSON vẫn hợp lệ; một số reason dừng giữa ý do giới hạn field. Không gọi đó là token truncation hoặc tự tăng cap để xử lý lỗi semantic.

## Điều chỉnh cách diễn giải báo cáo AG

1. **Q58 vẫn 5/5 not_select ở phép chiếu binary.** Một `cites_other` và bốn `unresolved` đều không vào prediction. Có mất mức khẳng định khác án, tăng unresolved/partial, nhưng chưa phải chứng cứ precision/recall giảm. Giữ hai loại lý do riêng, không ép unresolved thành different để bảng nhìn đẹp.
2. **Q19 là reporter-match thiếu căn cứ trong packet**, không phải đã chứng minh reporter thực của B sai. A được giao có `244 F.T.R. 256`; B được giao trích Lemieux tại `C.P.R.(4th) 491`, không có reporter đó. B vẫn có thể là nguồn trung gian mà A dẫn; chỉ việc B trích C không bác B. Tương tự, Q08/Q57 có lỗi bước suy luận từ “B chứa lời C” sang A→B, chưa đủ biến cả case pair thành nhãn binary sai.
3. **Hai `cites_other` thiếu identity_refs là lệch điều kiện P0/native**, không phải lỗi JSON. Q22_032817 và Q49_011064 qua schema P0 nhưng không đạt điều kiện B refs không rỗng của native `citation_contract.validate`. P0 không tạo canonical edge/bound packet. Không phải mọi negative action P0 đều sẽ bị native bác: direct-negative route có thể tự tạo hypothesis từ trạng thái received refs hợp lệ. Không được import raw probe outputs thành native accepted decisions.
4. 32 decision cases vẫn chưa có binary adjudication; bốn strong links không tự thành positive gold. Ít cites_B hơn chưa chứng minh F1 cao hơn.

## Lỗi nào do thiếu evidence, lỗi nào do suy luận?

| Ca | Packet thực sự có gì | Kết luận chẩn đoán |
|---|---|---|
| Q19_011064 | A quote và fragment reporter tách rời; B opening + [39] trích Lemieux | Thiếu cầu nối reporter/source scope; model còn khẳng định match không có trong B |
| Q52_038636 | A [38039,38157) chỉ nói Order của Hargrave; B [0,900) về Atlantis Two, order 11/6/1999 | A quá hẹp để bind nguồn; model nối từ cùng officer/order. Không dùng số [78] của A làm citation sang B |
| Q56_024069 | A nêu `Visx ... para.17`; B có opening và [135]–[136], chưa giao [17] | Có khoảng trống đọc có thể thử bổ sung; cùng tên VISX không đủ nhận diện. A chỉ còn supra nên có thể không phục hồi được antecedent |
| Q08_011064, Q57_011064 | B đã ghi rõ đang trích Lemieux | Có lỗi inference ngay trên evidence hiện có; thêm context không bảo đảm sửa được |

Các passage gốc, wire refs, hashes, offsets và model reasons nằm trong evidence JSON, không dựng lời án mới. Nhãn local disputed vẫn null.

## P1 đề xuất, chưa triển khai

Giữ v2 instructions, model/revision/deployment, token cap, ba nhãn và năm fields. Áp dụng một chính sách đóng băng trước run cho **toàn bộ 37 ca**, không chỉ các lỗi vừa thấy, không chọn đoạn theo gold:

- A: mở đủ đoạn chứa các A spans đã giao và ngữ cảnh citation/quote liền kề theo giới hạn được đo; theo `supra` chỉ từ manh mối còn nguyên văn, đánh dấu không tìm được nếu redacted. Không hứa phục hồi một tên án đã bị che.
- B: giữ opening/identity evidence hiện có, hoàn chỉnh quote lead-in/attribution của hit đang dùng; nếu A có citation pointer thực sự như `at para.17`, mở các vùng B chứa marker tương ứng cùng ngữ cảnh. **Không** coi số đoạn mở đầu `[78]` của chính A là pointer tới B. Marker trong quotation vẫn chỉ là vị trí cần đọc, chưa phải B tự nhận dạng.
- Dùng các route hiện có `read_query_citation_context`, B identity/attribution/purpose reads để thiết kế chính sách. Lưu raw source hash/UTF-8 byte offsets, refs mới và lý do mở; giữ old packet, không sửa receipt hay giả model đã đọc. Ghi rõ supplemental packet này là offline diagnostic, chưa chứng minh runtime tự chọn đúng evidence.
- Fit bằng tokenizer/rendered request thật. Khi không vừa, báo context_unfit hoặc phạm vi chưa giao; không âm thầm cắt bỏ phản chứng. Không thay budget sau khi xem kết quả. Phải đo local token trước mới chốt policy/call budget.

Refs mới cần enum refs mới; do đó **giữ cấu trúc schema, không hứa schema bytes/hash giống P0**. Đối chiếu old/new evidence dưới cùng v2 prompt; schema enum thay theo evidence là phần cần khai báo. Chưa có namespace hay request mới trong lượt này.

## Xử lý protocol trước native

Không nới native validator chỉ để nhận hai outputs thiếu refs. Kiểm schema/host preconditions theo từng label, gồm bound scope, received A/B evidence và minItems. Cần một phép kiểm compatibility riêng; nếu sửa cấu trúc schema để đồng nhất điều kiện thì version riêng và kiểm decoder thật, không trộn vào P1 rồi quy cải thiện cho evidence.

Ở P1 probe vẫn báo riêng các outputs đạt schema nhưng thiếu native precondition; không commit. Trước promotion cần kiểm actual native state/packet/readiness và decoder phù hợp, không chỉ ánh xạ labels.

## Gate và giới hạn

P1 chỉ giúp phân biệt thiếu thông tin với model không dùng thông tin. Nếu bổ sung đúng vẫn suy A→B từ B→C hoặc bịa identity bridge, phải ghi thất bại suy luận; không tiếp tục vòng prompt v3/v4 vô hạn hay chuyển sang full native để mong tự hết. Không tự đổi model/judge trong phạm vi này.

Đánh giá reason/ref fidelity và counterevidence trên từng ca; Q58 binary negatives tách khỏi unresolved; strong links/disputed giữ riêng. Positive acceptance còn thiếu adjudication, P0 không đo retrieval recall hay native navigation. Chưa kết luận thắng baseline/COLIEE F1. Cần chốt artifact/policy P1 cụ thể trước lần giao AG tiếp theo; **không có lệnh inference mới được phát hành ở checkpoint này**.
