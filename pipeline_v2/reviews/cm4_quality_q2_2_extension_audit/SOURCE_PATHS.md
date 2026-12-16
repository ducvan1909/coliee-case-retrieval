# Đường bytes → index → vùng đã kiểm thật

Audit từ base `f03d4a16fb017bb85fc56b03fc609018bafb9503`; chỉ đọc production. Không đọc tập tham chiếu/kết quả/script AG hoặc gold/verdict. Bốn nguồn lịch sử cho phép lấy đường nguồn và expected hash từ BENCHMARK Q2.2 đã công khai; fixture mới do tester độc lập cố định trước đo.

| Bước | Hành vi hiện hành | Ý nghĩa đối với audit |
|---|---|---|
| Raw bytes / source store | Strict UTF-8, SHA-256 toàn nguồn, exact source span/provenance | Giữ nguyên raw; offsets nửa mở; index/host refs không là receipt |
| WholeCaseSourceIndex | Full-byte partition, paragraph markers, overlapping heuristic sentence/quote/header/footer/judgment/signature/footnote cues | Bytes có trong partition không có nghĩa vùng được nhận diện đúng; thiếu marker/cue không chứng minh nội dung không tồn tại |
| Profile `_source` | Kiểm source ID/role/version/hash, index binding, partition/span; dựng một lần nếu không có index | Reuse chỉ index ở host; không cache production hoặc đổi source role |
| Profile checked scope | Prefix trước paragraph signal đầu; cắt tiếp tại các stop headings/subject guards hiện hành | Khác với toàn positional-header signal của index; đoạn sau Summary có thể ở index nhưng chưa được xét |
| Profile value candidates | Self-header labels/standalone patterns, bỏ quoted/other-subject/party/admin cues; date chưa rõ giữ inferred | Một span được mở rộng tới chỉ là khả năng tiếp cận, không phải giá trị trích mới hoặc sự thật own decision |
| Unknown / partially_checked | Không có candidate trong scope/pattern đang hỗ trợ hoặc bị guard loại | Tách index không nhận diện vùng, index có vùng nhưng extractor không xét và guard vì chủ thể; không biến unknown thành vắng mặt |
| P1 parties | Chưa hỗ trợ, unchecked | Chỉ mô phỏng giá trị phân biệt trên facts fixture có span/subject cố định; không thêm party extractor |
| Kết luận mâu thuẫn | Profile giữ hypotheses và provenance; không có quyền semantic verdict | Signature date không tự là decision date; tác giả reasons không tự là toàn panel; footnote/court trong quote có thể thuộc nguồn khác |

Extractor Q2.2 phải giữ SHA-256 `67716af5260140ab17b4782c000fe115b902e0fb60c1a7159fa1797540da4b24`; báo cáo audit so trước/sau và với Git base. Việc mô phỏng chọn vùng không sửa profile, validator, prompt, API hay runtime tests.
