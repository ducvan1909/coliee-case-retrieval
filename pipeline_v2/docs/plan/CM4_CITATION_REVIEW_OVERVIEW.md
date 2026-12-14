# CM4 · Làm sao để model đọc đúng đoạn trước khi quyết định?

**15/12/2026 · Đề xuất, chưa triển khai** · [Kế hoạch kỹ thuật cho Codex](CM4_CITATION_REVIEW_CODEX.md)

## Vì sao cần sửa?

Query case `053591.txt` dẫn quyết định của Lagacé năm 2008 tại đoạn 23–24. Model nhận ra tên thẩm phán, năm và số đoạn nhưng vẫn loại candidate case `030760.txt`. Trong lượt kết luận, model chỉ thấy phần đầu của candidate case. Sáu dòng ở đoạn 23–24 khớp hoàn toàn với **1.143 ký tự** trong query case sau khi bỏ dòng đánh số đoạn 24 và ký tự xuống dòng.

Hồ sơ bản án giúp nhận diện quyết định. Để kiểm tra một viện dẫn cụ thể, model còn cần đọc nguyên văn hai phía và biết đoạn khớp thuộc lời của ai.

## Giữ gì, đổi gì?

| Bước | Đã có | Đề xuất |
|---|---|---|
| Đọc bản án | M1 lưu vị trí đoạn, tiêu đề, một số thông tin định danh và dấu hiệu trích dẫn | Dùng lại map. Model bổ sung thông tin cần đọc ngữ cảnh và chỉ rõ nguồn |
| Survey query case | Tìm nhu cầu viện dẫn và tạo search query | Ghi riêng thông tin của query case và từng quyết định được viện dẫn, kể cả viện dẫn lồng nhau |
| Review candidate case | Có thể mở phần đầu và các đoạn liên quan | Dùng lại hồ sơ đã lưu. Hệ thống tự lấy đúng đoạn, chú thích và câu dẫn cần đối chiếu |
| Kết luận | Model có thể kết luận khi đủ tham chiếu theo quy định hiện tại | Kiểm tra bằng chứng đã thực sự đến model trước khi cho chọn hoặc loại |

## Hai loại thông tin cần giữ riêng

1. **Hồ sơ bản án** lưu tên, ngày quyết định, tòa, thẩm phán và số hiệu có căn cứ từ chính văn bản. Dùng lại cho các lần đọc sau. Trường bị che hoặc chưa xác định được có thể để trống. Ví dụ, phải phân biệt ngày tòa ra phán quyết với ngày cơ quan hành chính ra quyết định bị xem xét.
2. **Bằng chứng đối chiếu** gắn với một vị trí viện dẫn và một candidate case. Gồm nguyên văn hai phía, số đoạn hoặc trang, chú thích, câu dẫn và điểm mâu thuẫn. Không đưa số hiệu suy đoán từ query case vào hồ sơ dùng chung của candidate case.

## Lần thử đầu

Giữ nguyên model, shortlist và reranker 0.6B. Thử trên dữ liệu mẫu trước. Khi được giao chạy thật, AG so sánh cách cũ, chỉ thêm hồ sơ, chỉ thêm bằng chứng đối chiếu và kết hợp cả hai.

- Với `030760`, model phải thấy cả đoạn 23 và 24 trước khi quyết định.
- Với `068793`, đoạn 11–12 khớp nằm trong lời trích một án khác. Độ dài phần khớp không đủ để tự chọn.
- Với `024310`, phải nối dấu chú thích ở đoạn 3 tới nội dung cuối án ghi trang 229.

Nếu đã kiểm tra mà vẫn thiếu căn cứ, cho phép `unresolved`. Đánh giá trên toàn shortlist bằng số án đúng giữ được, án đúng tìm lại, án chọn nhầm mới và chi phí khi có hoặc chưa có cache.

**Điểm dừng** của lần đầu là kiểm chứng việc cung cấp bằng chứng và tái sử dụng hồ sơ. So sánh nhiều candidate case cùng lúc, ghép lại viện dẫn và đổi cách tổng hợp prediction là các thử nghiệm sau.
