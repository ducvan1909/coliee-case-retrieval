# Thuật ngữ vai trò án

Quy ước có hiệu lực từ 05/12/2026 cho toàn pipeline và mọi trao đổi tiếp theo:

| Thuật ngữ | Nghĩa |
| --- | --- |
| **query case** | Toàn bộ án đầu vào, nơi phát hiện các nguồn được viện dẫn hoặc sử dụng. |
| **candidate case** | Án ứng viên được truy hồi và đối chiếu với nguồn mà query case nhắc đến. |
| **search query** / `retrieval_query` | Chuỗi tìm kiếm cho một nhu cầu nguồn; một query case có thể tạo nhiều chuỗi này. |
| **third case** | Một án khác được nhắc hoặc trích trong nguồn; không tự động đồng nhất với candidate case. |

Luôn diễn đạt chiều quan hệ là **query case viện dẫn hoặc sử dụng candidate case**. Candidate case trích third case không tự phủ định quan hệ này; việc hai án có cùng nội dung trích cũng không chứng minh quan hệ đó.

Dùng thuật ngữ trên trong prompt, hướng dẫn tool, thông báo lỗi, comment, tài liệu và báo cáo mới. Không dùng chữ cái làm tên vai trò án.

## Tương thích kỹ thuật

Các tên sau thuộc contract đã có trong schema, state, receipt hoặc checkpoint. Khi cần giữ khả năng replay/restore, chúng được giữ nguyên và phải được hiểu theo bảng này:

| Khóa hoặc giá trị lịch sử | Vai trò |
| --- | --- |
| `a_refs`, `a_context_refs`, `a_paragraph_ref`, `a_paragraphs` | Ref hoặc paragraph của query case. |
| `b_refs`, `b_passage_refs`, `b_rule_refs` | Ref nội dung của candidate case. |
| `b_identity_refs` | Ref định danh chính candidate case. |
| `cites_B` | Nhãn model: query case viện dẫn candidate case; không phải gold. |
| Side `A` | query case. |
| Side `B`, `B_by_candidate` | candidate case hoặc refs theo từng candidate case. |
| Side `A+B` | Cả query case và candidate case. |

Đây là tên kỹ thuật phục vụ tương thích, không phải cách gọi vai trò trong lời giải thích. Đổi contract phải có version và migration riêng; thay chuỗi trong dữ liệu lịch sử có thể phá hash, provenance hoặc replay.

Giữ nguyên văn án, tên đương sự, ID nguồn, refs, hashes, byte offsets, dữ liệu đã seal, receipt và báo cáo kết quả lịch sử. Nhãn **nhánh thí nghiệm A/B** độc lập với vai trò án và vẫn giữ đúng nhãn gốc. Không đổi tên đường dẫn hoặc run ID đã được pin chỉ vì chứa chữ cái.
