# R3.2b.4 · Ranh giới và giới hạn chứng minh

Ba cây nguồn lịch sử được xuất bằng Git raw blobs vào thư mục tạm riêng, rồi kiểm hash trước và sau probe. Guard chỉ là đối tượng ngoài runtime; không sửa file đã pin, không thay oracle R3.2b.3a.

| Bước | Đường native | Kiểm của prototype |
|---|---|---|
| Nguồn | source store/raw_reader → canonical excerpts | Case, ref, source hash, UTF-8 byte span, literal text; hash tùy chọn trên wire phải khớp |
| Projection/fit | model_view → Engine._fit_review_payload → InputPolicy.prepare | Bản ghi có cấu trúc sau fit, alias phát hành từ manifest; không dùng tìm substring hoặc yêu cầu whole-dict equality |
| Admission | Engine.prepare → request_admitted → Engine._manifest | Request ID, exact payload bytes, schema, prompt spec, source revision, full admission và context đã bind |
| Gửi | ModalQwenTransport.send_structured/send_frozen → _send → generate.spawn | Positive mock dùng entrypoint và formatter native; tokenizer/counter và remote leaf là fixture, không gọi provider |
| Receipt | ModelReply/transport receipt → Engine.reply | Chỉ nhận proof cùng request/body/manifest; sai binding phải dừng trước delivery |
| Ghi delivery | IntegratedHarness._write trước request_result/request_reconciled | Instance fence ngoài source, từ chối received_response chưa có proof; không sửa receipt sau commit |
| Cite/recovery | state/ledger → passage_review.delivered → role/source checks | Kiểm quyền theo coverage nguồn, không đồng nhất số refs với semantic correctness |

INTENT bền vững trước khi bước vào transport. INTENT không có terminal proof hợp lệ là UNKNOWN và không cho gửi lại; thiếu artifact không chứng minh chưa gửi. Thành công không cấp quyền gửi lần hai. Proof chỉ có giá trị trong nguồn, admission và receipt đã bind. Prototype không tự sửa prefix cũ, không suy ra tính đáng tin của delivery lịch sử từ state.delivered.

Các wrapper chỉ có hiệu lực trên instance được chủ sở hữu worker cài trước khi dùng. Gọi qua worker khác, giữ bound method trước khi cài, sửa trực tiếp ledger hoặc dùng đường vận hành chưa được kiểm không thuộc phạm vi chứng nhận. Không được lấy kết quả fixture làm giấy phép chạy pilot. Ba worker vẫn cần audit prefix độc lập của AG, kiểm tích hợp đường gửi thực tế và quyết định mở lại riêng.

R3.2b.4 không đo F1, TP/FP/FN hay model sử dụng evidence. Token/latency trong fixture không phải phép đo model thật. Không suy luận mất evidence lịch sử từ fault injection.
