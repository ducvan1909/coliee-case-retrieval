# Q2.2 · Trường hiện có và phần bổ sung

Lập trước triển khai từ Q2.1 `41eb361`. Không đọc tập tham chiếu mới của AG; chỉ tài liệu main `9604695`, code/index/store và fixture phát triển.

| Thành phần | Có sẵn | Quyết định Q2.2 |
|---|---|---|
| WholeCaseSourceIndex | Immutable raw bytes/partition/overlapping cues, source/version/hash và lookup | Adapter xác minh binding, tái dùng index nếu có; không sửa API Q2.1 hoặc serialize index trong profile |
| Legacy index.query_case_id | Tên kỹ thuật của ID nguồn trong API Q2.1 | Chỉ đọc tại adapter; profile dùng case_id + source_role đúng query case/candidate case, không xuất tên vai trò sai |
| source.core.extract_metadata | Regex header tạo candidates và source spans | Không đủ kiểm subject/status/check level/conflict; không coi regex là explicit identity |
| EvidenceStore.verify | SHA-256 raw, exact UTF-8 span, source provenance | Validator profile dùng cùng hash convention và kiểm ref/span/raw text; không tạo receipt hoặc coverage |
| Q2.1 signal header/quotation/footnote | Cấu trúc và lexical hints, có bỏ sót cue tiếng Pháp | Không suy field vắng mặt từ cue vắng; extractor xem bytes bằng policy bảo thủ, giữ unknown/unchecked phù hợp |
| Payload/runtime consumer | Chưa có import Case Profile | Giữ nguyên; kiểm prepare trước/sau host extraction, Q2.3 mới thiết kế model representation |

Trường P0 triển khai trước, P1 chưa hỗ trợ giữ unchecked. Giá trị và mức kiểm tra là hai trục độc lập. [HOST_MODEL_MATRIX.csv](HOST_MODEL_MATRIX.csv) ghi ranh giới host và lựa chọn có thể xem xét ở Q2.3; không tạo DTO model trong mốc này.
