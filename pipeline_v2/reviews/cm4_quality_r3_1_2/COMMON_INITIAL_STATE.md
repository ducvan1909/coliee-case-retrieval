# Đề xuất điểm bắt đầu chung · chưa cấp quyền chạy R3.2

1. AG chọn capture read-only của cùng prefix trước action search đầu tiên được so sánh; ghi commit/runtime closure, corpus/source/navigation hashes, query case identity, Survey decisions và thứ tự search query cố định. Xác minh event prefix và actual state bằng reader đúng phiên bản; không chỉnh snapshot đã seal.
2. Giữ nguyên need, source-bound-v5, retrieval query, branch responses, candidate pool, passage order và raw nguồn. Chỉ can thiệp score vector BASELINE/CONTEXT đã khóa từ B2 với provenance/alias đủ điều kiện. BASELINE phải đạt trước CONTEXT.
3. Hai nhánh phải xuất phát từ bản sao cô lập cùng prefix và state, Case Profile OFF, cùng schema/model/prompt/tokenizer/caps. Không mang catalog, received evidence, passage_session, verdict, cached decisions hoặc usage sau điểm phân kỳ từ một nhánh sang nhánh kia. Tool R3.1.2 không thực hiện việc tạo state/campaign này.
4. Phân biệt fixed-input replay với chạy toàn pipeline: Review có thể thay Survey/search query về sau. Nếu ordered history hoặc prefix phân kỳ, dừng kết luận “cùng trạng thái”; báo từng scope bị ảnh hưởng. Mọi phép thử mới cần authorization riêng, cơ chế continuation và accounting thích hợp; không fresh lại run thật để áp code mới.
5. Với capture thiếu producer, dùng CLI để xuất per-ref missing trước. Chỉ có thể đề xuất phép thử cô lập trên dữ liệu đầy đủ được thu riêng; không dùng input synthetic làm bằng chứng cho B2 thật. Đúng shortlist/observation chưa đủ chứng minh post-fit input hoặc F1.

R3.1.2 chỉ cung cấp diagnostic offline. Chưa mở R3.2, chưa chọn campaign/pins, không chạy Survey/Review hoặc inference và không tích hợp Q3.
