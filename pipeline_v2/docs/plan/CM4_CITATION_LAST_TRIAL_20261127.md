# Lần thử P2 cuối — packet tự động, nguồn nguyên văn

## Cập nhật sau model run — vòng sửa P2 đã đóng

AG chạy18requests/6pairs, protocol và canonical host summary đạt trên các đường thực đi; source reasoning chưa đủ. [Audit actual](../../reviews/cm4_citation_last_results_20261127/REPORT.md) xác nhận stop_rule xảy ra ở Q38/Q49. Không thí nghiệm prompt/judge/context thêm trong vòng P2 này, không tự mở P3/full290. Các ca tranh luận vẫn giữ binary null; phần dưới là kế hoạch và checkpoint trước inference.

Người dùng giao “thử lần cuối” ngày 27/11/2026. Codex chuẩn bị code/local/namespace; AG chạy Modal theo phân công hiện hành. Tập cố định: Q38→020605, Q39→008851, Q49→087624, Q52→038636, Q56→024069, Q58→041791. Không mở P3 inference/full290, đổi model, thêm judge hay thêm fields quyết định.

## Thay đổi và phạm vi

Package riêng `cm4_citation_last` dùng native replay và frozen shortlist cũ, original closure58 giữ nguyên. Sáu pairs có scope boundary riêng, ngoài scope52permits/284pairs chưa xử lý; completed experiment không phải completed case.

Collector lấy literal query case anchor/support và candidate case hits gốc, kiểm raw SHA/UTF-8/offsets. Bổ sung structural neighborhoods quanh chúng; pointer “para./paragraph N” chỉ lấy từ anchor/support gốc, không lấy marker `[N]` của chính query case hoặc tự đổi target sang authority lân cận. Marker lặp giữ mọi occurrence; marker vắng chỉ là metadata. Khi candidate case nhỏ và pointer vắng, giao đủ candidate case bằng union original+gaps. Không biến các quan sát này thành host identity verdict.

Các original refs được giữ riêng. Supplement chỉ giao các khoảng chưa có; target metadata xác định span yêu cầu và coverage union, không gọi một mẩu gap là cả paragraph. Caps A2400/B4800 unique supplemental bytes và24targets/side; vượt cap bỏ cả target và ghi rõ, không cắt rồi giả đầy đủ. Không bảo đảm mọi quote/attribution trong mọi án đều trọn vẹn.

Auto rows có trong **review và frozen final**, kể cả model chỉ chọn một phần làm role refs. Ở final, roles vẫn là packet đã khóa; context bổ sung không tự mở rộng source hypothesis hoặc đổi refs được phép. Readiness vẫn theo normal admission/receipt, preview không tạo delivery.

## Điều chỉnh sau đo token

Hai preflight local đầu không fit dưới cap8500 khi thêm context vào catalog navigation đầy đủ; logs được giữ. Đã loại text trùng bằng gap union và chuyển trial sang **fixed supplied packet**: trong review chỉ có conclude_candidate/request_identity_check/return_to_candidates, không có reads tùy chọn. Thiếu căn cứ có thể unresolved/pending. Các phase open→review→existing final check→final→close vẫn giữ; đây là controlled-packet diagnostic, không phải kiểm autonomous navigation.

Literal CITATION_V2, model/revision/vLLM, input8500/output1024 và final5fields giữ nguyên. Vì evidence và catalog cùng thay đổi, không gọi đây là causal evidence-only ablation. Native shared hook là opt-in; callers khác giữ hành vi cũ nhưng code binding đổi, không resume namespace cũ.

## Summary và điểm dừng

Host tạo query summary từ accepted relation counts/selected/unresolved/pending. Nguyên văn model reason lưu riêng, không sửa edge/label và không gọi đó là model reasoning đã tốt hơn. Các nhận định thiếu căn cứ không được đổi thành mismatch chỉ bằng prose đóng query.

[Tiêu chí đóng băng](../../reviews/cm4_citation_last_20261127/evaluation_criteria.json) chỉ dùng evaluation, không vào payload model. Các binary còn tranh luận giữ null. Nếu model vẫn lặp factual/source-attribution errors dù packet đã giao, **dừng vòng sửa P2 này**, báo giới hạn; không tự thêm prompt/judge/context iteration hoặc promote P3/full290.

Một namespace/một lượt diagnostic, không semantic rejudge từng pair. Budget60totalcontrollerrequests đã pin, không tăng trên run cũ. Native protocol repair nếu có phải giữ receipt/cost; unknown không resend. Model inference chỉ do AG/người dùng chạy.

## Checkpoint local

**97/97 PASS**:94unit/regression và3native integration, gồm receipt/preview, full6scope, source bytes, canonical summary, completed/unknown resume. Real tokenizer24scriptedpayloads input1105–6820,6finalsamples outputmẫu99; không upper-bound mọi model path. Tester viết tests nhưng hết quota trước bản cuối; Main cập nhật/chạy, independent final review chưa hoàn tất.

Namespace `cache/cm4-citation-last-auto-20261127`:6pairs,0providerrequests,firstpreview1134token. Năm historical namespaces byte hashes giữ; P3snapshot hợp lệ và20jobs vẫn planned. [Report/checks](../../reviews/cm4_citation_last_20261127/REPORT.md), [lệnh AG](../../reviews/cm4_citation_last_20261127/AG_RUN.md).
