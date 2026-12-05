# Nâng allowance fresh CM4 —03/12/2026

User: “nâng allowance lên”. Áp dụng cho fresh dual reason+source hiện vừa chuẩn bị; không mở quyền chạy inference/deploy cho Codex.

| Thành phần | Cũ | Mới | Lý do |
|---|---:|---:|---|
|Embedding requests|23|46|Hai query khác nhau cho mỗi nhu cầu.|
|Embedding input tokens|261.360|522.720|Gấp đôi ngân sách tổng, giữ giới hạn mỗi request.|
|Reranker requests|24|24|Vẫn rerank một lần/nhu cầu sau fusion.|
|Reranker reserved pair tokens|74.842.112|149.684.224|Có thể nhận leads từ cả hai nhánh.|
|Controller requests|1.109|1.109|Không đổi controller hoặc policy model.|

Đây là trần ngân sách, không tự phát sinh calls. Giữ top-k, shortlist10passages, caps8500/1024, model/index/chunk/reranker. Giữ cùng RUN và once grant key để gói thay thế không tạo thêm admission cho cùng case. Không clear owner/grant/unknown, không sửa paid spec/base manifest hoặc sealed package trước.

Profile/request mới được version riêng. Gói cũ vẫn được giữ để collect đúng saved call nếu có; gói mới cần preflight xác nhận chưa admitted. Chưa đọc remote state trong thay đổi này.
