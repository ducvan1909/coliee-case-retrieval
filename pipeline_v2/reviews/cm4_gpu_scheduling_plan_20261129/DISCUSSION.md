# Thảo luận tối ưu GPU một án — 29/11/2026

User yêu cầu tự thảo luận phương án tối ưu sau khi chủ động ngắt run vì quá lâu. Hai subagent của chat đã tham gia read-only; không code/deploy/provider. Main kiểm lại currentclosure/token và SDK local, không mở gold. Đây là biên bản quyết định mới, không sửa nhận định lịch sử của audit trước.

**Implementer:** bulk materialization các approved permit đã khóa rồi review tuần tự. Source query đã dựng cơ học từ closure nên không thêm approve-all modelcall. Cache compute không consume hoặc publish. Lookahead2 có thể không trúng thứ tự model chọn và vẫn nhiều vòng cold start.

**Tester, phản biện ban đầu:** giữ controller ấm hữu hạn +lookahead2 ít tính thừa hơn. Bulk có thể tính need sau bị sửa/bỏ; embeddingbatch21 chưa đo, rerank thiếu VRAM peak, nhiều lỗi có thể ảnh hưởng cả đợt. Bốn embedding actual có khoảng end-to-next-start601–689s, bốninstance khác nhau; giữnóng qua ba khoảng≈32,8phút cấp phát tiềm năng, không phải billing đã xác nhận.

**Main phản biện:** mục tiêu user là cả idlecost lẫn walltime; hotcontroller+lookahead2 vẫn có thể giữ GPU đợi helper và tạo khoảng11đợt cho21needs. Currentjob được giao xử lý fullremaining. Với query đã khóa và không publish sớm, thay đổi thứ tự evidence không phải hệ quả bắt buộc của compute trước. Tính thừa/invalidations phải được debit và đo, không giấu.

**Tester sau đối chiếu:** đồng ý bulk làm chính, hai gate: chặn itemunknown hiện hành; receipt/cache perquery, không all-or-nothing. Thử4query trước, đopeak/padding/firstready, fallbackwave4–8 nếu không đạt; khôngdefault3hot/cohost.

**Implementer bổ sung:** require permit hợp lệ/fingerprint/revision/query/nguồn/supports/cap448 chứ không chỉ statusapproved; giữ rerank perquery/internalbatch8. Nếu tensorbatch làm đổi near-tie ranking, singleton gửi liên tiếp trên cùng container vẫn xử lý lifecycle. Không dùng search_cached documentvector diagnostic thay queryvector thật.

**Main kiểm local:** cả21approved đều bound, valid permit hiện hành và tokenfit;58–229tokens, tổng1977,21queryhash khác nhau. Một needunknown69tokens bị chặn;20eligible1908tokens. SDKmodal1.5.3 có Function.update_autoscaler, chưa có Function.autoscaler namespace. Kết quả [feasibility.json](feasibility.json).

**Quyết định chung:** closure-scoped compute trước theo các đợt embedding→CPUfullsearch→rerank→controllerreview; chỉ publish khi model chọn search và permit vẫn đúng. Giữ logicalphases/model/semanticcontract; khôngpresethot3, khôngcohost hoặcparallelcontroller. Lập journal/recovery/parity và benchmark nhỏ trước khi rollout; chưa hứa hệsố tăngtốc/tiếtkiệm hayqualityPASS. [Kế hoạch chi tiết](../../docs/plan/CM4_GPU_PHASE_SCHEDULING_20261129.md).
