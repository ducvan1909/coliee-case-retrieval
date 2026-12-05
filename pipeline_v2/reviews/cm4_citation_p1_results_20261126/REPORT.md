# P1 complete — kết quả và giới hạn nghiệm thu, 26/11/2026

Cập nhật sau khi người dùng giao tiếp: [P2 schema alignment và native nhỏ đã được triển khai/prepare local](../cm4_citation_p2_20261126/REPORT.md). [Lệnh AG hiện hành](../cm4_citation_p2_20261126/AG_RUN.md). Đây là bước kiểm lifecycle riêng, chưa modelP2, chưa semantic acceptance hoặc full290. Nội dung audit P1 bên dưới giữ theo checkpoint trước.

**P1 đã hoàn tất 37 calls. Chưa mở native 290 pairs.** Evidence bổ sung giúp định vị nguồn ở một số ca, nhưng chưa khắc phục các lỗi nhận diện chính và còn lệch điều kiện refs giữa probe/native. Không sửa production, prompt/schema hoặc gọi model thêm trong lượt audit này.

## Kết quả đã kiểm lại

[Validation](validation.json), [37 quyết định](decisions.json), [nguyên văn/hash/offsets của mọi packet](source_packets.json), [review từng ca](semantic_review.json), [hash hai namespace complete](completed_namespace_hashes.json). Audit đọc actual raw receipts/schema/spec/source bytes, không chỉ lấy số từ báo cáo AG.

| Nhóm | Calls | Trạng thái gốc | Input | Output | Provider latency ms |
|---|---:|---|---:|---:|---:|
| Parent | 10 | 9 success + 1 invalid | 49.951 | 2.402 | 259.782,79 |
| Continuation | 27 | 27 success, 0 normalization mới | 129.529 | 7.192 | 791.224,03 |
| Tổng P1 | 37 | **36 strict + 1 recovery offline** | **179.480** | **9.594** | **1.051.006,81** |

37 call IDs khác nhau, không retry10calls cũ, không unknown/pending admission. Q19_059569 vẫn invalid trong parent; bản dẫn xuất chỉ khử một ref lặp, không chấm semantic. Runtime/model/tokenizer/prompt/render/input-token parity hợp lệ; 0 canonical edges. Provider latency không phải wall time/billed GPU time; không cộng lặp startup_seconds.

So với P0 v2, P1 thêm **85.123 input và 3.246 output token**. 21 reason dài đúng 240 ký tự, một số dừng giữa ý; JSON vẫn đầy đủ và finish_reason stop. Không xem đây là token truncation hoặc đủ lý do tự nâng cap.

## Evidence mới đã làm gì?

Phân bố nhãn: **19 cites_B / 16 cites_other / 2 unresolved**, so với P0 v2 là16/8/13. Cả16 positive cũ đều giữ positive; có thêm3 positive. Mười unresolved chuyển other, hai còn unresolved. Đây là label shift, không phải metric accuracy/F1.

Năm Q58 đều `cites_other` và giữ binary not_select; bốn ca trước đó unresolved nay có kết luận nguồn khác. Tuy nhiên, reason của Q58_003112 và Q58_092225 vẫn có metadata/attribution không được packet hỗ trợ. **Đúng control outcome không đồng nghĩa toàn bộ lý do đúng.** Ngoài5Q58,32case binary labels vẫn null, không ép thành đúng/sai mới.

Có cải thiện evidence cụ thể:

- **Q49_087624:** A bổ sung hoàn chỉnh `124 F.T.R.251 (T.D.), per Dubé, J., at para.9`; B là Dubé và [9] chứa ba tests tương ứng. B đang trích Cote không tự loại B là nguồn trung gian. Đây là cầu nối ngữ cảnh mạnh hơn, dù reporter-match trong B chưa được xác minh trực tiếp.
- **Q18_038540:** Noël, para.19 và nội dung interest-of-justice/affidavit tạo tổ hợp có căn cứ hơn; vẫn chưa binary adjudicate.
- **Q22/Q41/Q46/Q48 và Q58:** A mới làm rõ FCA/nguồn được quy thuộc; B opening và attribution cung cấp phản chứng nhận diện tốt hơn. Những lý do dựa “không thấy reporter” hoặc “không thấy tác giả” vẫn phải tách ra.
- **Q04_011064:** A mới có citation para.39, B [39] chứa đúng đoạn Lemieux. Không được bác B chỉ vì nó trích C; cần xác định A đang viện dẫn nguồn trung gian hay nguồn gốc. Chưa coi đó là positive gold.

## Vì sao chưa thể nói chỉ thiếu context?

| Ca | Phản chứng/ngữ cảnh đã nhận | Suy luận còn thiếu |
|---|---|---|
| Q56_024069 | B bổ sung `[6760,9164)` có [17] về chuyên gia Howard Gimbel/ophthalmology; A dẫn nguồn về procedural order | Reason vẫn chọn vì cùng VISX và tự giả định cùng patent context |
| Q39_008851 | P1 đã giao **hết B `[0,2264)`**, chỉ [1]–[6] và end-of-document; A dẫn [7] | Reason nhận ra thiếu [7] nhưng vẫn chọn từ Hargrave/topic |
| Q52_038636 | A `[36839,39357)` rõ reply-affidavit order; B opening về Atlantis Two/in-rem priorities và [78] cylinder heads | Reason vẫn nối từ cùng Hargrave/order và nhầm vai trò số đoạn A |
| Q19_011064 | A reporter/para.39 đã rõ; B [39] dẫn Lemieux tại C.P.R.(4th)491 | Reason tự đồng nhất reporter chưa có bằng chứng tương ứng trong B |
| Q08/Q57_011064 | B đã ghi rõ attribution cho Lemieux; A rộng hơn nhưng nguồn bị che | Câu trùng/chuỗi trích dẫn chưa tự chứng minh B là nguồn A đang dẫn |

Source hashes trong [packets](source_packets.json): A021095=`a2d761af…a3bf`; B024069=`2bf032c9…4ab8`; B008851 và các spans/refs khác giữ full hash ở từng case. Các nhận xét trên là lỗi/cầu nối chưa được thiết lập từ **received evidence**, không tự đổi binary label hoặc chứng minh toàn A không viện dẫn B ở chỗ khác.

P1 còn làm xuất hiện vấn đề **source scope**: Q21_070847 ban đầu nhắm Dubé/para.2; đoạn A bổ sung chứa thêm một nguồn Hargrave, và reason chuyển sang nguồn này. Có thể A thực sự dẫn B tại đoạn khác, nhưng không được gọi đó là xác nhận target ban đầu. Trước native phải ghi rõ target đã bind/rebind vào nguồn nào; không biến label shift thành đo lường trên cùng claim khi claim đã đổi.

## Bốn ca thiếu native-required refs

Q20_061836, Q22_032817, Q46_087624, Q48_011064 đều `cites_other` nhưng `identity_refs=[]`. Tất cả đều **có B identity refs được offer** (lần lượt2/2/3/2); không phải host thiếu giao opening. P1 schema cho minItems0 trong khi native validator đòi B evidence cho cites_B/cites_other. P1 schema-valid không chứng minh native-ready; source_hypothesis bound/readiness vẫn not_assessed.

Alignment đề xuất cho bước code tiếp theo, tách khỏi arm P1 đã chạy:

1. Giữ đúng5fields và không thêm judge/call bắt buộc. Schema buộc nonempty B identity refs với cites_B/cites_other; unresolved vẫn được rỗng. Không có B pool hoặc chưa bound thì chỉ unresolved.
2. Giữ host provenance/role/source checks. Không tự điền ref còn thiếu hoặc đổi nhãn model để nhận output.
3. Dùng schema branches nếu cần; test local bằng bốn real outputs và các case valid/unresolved/b_refs rỗng, rồi kiểm structured decoder thật trong namespace/version riêng. Không gọi local JSON-schema PASS là decoder/model PASS.

Đây là sửa tính tương thích protocol, **không chữa model suy sai nguồn**. Lượt này chỉ ghi đề xuất, chưa thay schema/runtime hoặc phát hành inference mới.

## Quyết định sau P1

- Chốt P1 là thí nghiệm đã complete, protocol/cost audit được, có **36 strict +1 formatting recovery**, không gọi nguyên protocol37/37PASS.
- Ghi nhận lợi ích evidence và các lỗi vẫn tồn tại; không mở rộng cửa sổ, viết promptv3 hoặc fullnative290 theo phản xạ. Q56/Q39 cho thấy có trường hợp đủ context để thấy vấn đề mà model vẫn chọn.
- Trước promotion, cần protocol alignment và một bộ controls có source scope rõ, positive/counterevidence được kiểm độc lập; không đổi32null thành nhãn thuận tiện. Có thể thiết kế P2 nhỏ kiểm riêng source binding/readiness/navigation, nhưng không gọi đó là semantic acceptance hoặc tự mở full290.
- G3/model completion có evidence; **G4 positive semantic acceptance chưa đủ, G5 chưa chạy**. P0/P1 không đo native retrieval/navigation hay micro P/R/F1 toàn pipeline.

Hai subagent review read-only riêng nhóm12positive có rủi ro và18negative/unresolved; Main review7positive còn lại và protocol/cost. [Review status](independent_review.json). Giữ nguyên mọi run/result/source/seal, không model calls/deploy/commit/push bởi Codex. Hiện **không có lệnh inference mới**; native290pairs vẫn giữ.
