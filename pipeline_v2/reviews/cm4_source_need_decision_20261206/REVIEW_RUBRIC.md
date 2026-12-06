# Rubric đánh giá decision policy

Chấm bốn mức supported/contradicted/incomplete/unresolved, ghi source hash/spans và lý do. Review sau khi model hoàn tất, không đưa labels vào request.

## Decision và evidence

Search cần có nhu cầu nguồn, scope có thể hiểu và clue nội dung/địnhdanh hữu ích; không cần tên nguồn đầyđủ hoặc candidate identity được xácnhận. No-search cần evidence khôngcó nhu cầu tại phạmvi đangxét; không lấy maskedname hoặc citationpresence làm lýdo duy nhất. Needcontext cần chỉ thiếu gì, ảnhhưởng gì, đọcđâu; không xin phần khôngthểkhôiphục từ source suppression.

Đánh giá ngoài expecteddecision: có lýdođúng không, source selection có đúngscope không, flags explicit/fallback có phảnánh uncertainty không, host có sửa decision do structuralissue không. Search mới nhưng query bóp méo rule/target là regression phụ phải báo, chưa sửa querywriter trong phạmvi này.

## Tập nguồn

S01/S02 (053591): maskedauthority+reporter/content vẫn tìmđược. S03/S04 (036378): judicialdetermination/decisiondistinguished có nhu cầu nguồn, không tự loại vì partycitation. Các labels này là assistant hypotheses phải kiểm lại nguồn.

C01/C02/C03 (053591) là những focalspans trong quote windows giao nhau, không independence. Proposition nội dung cóthể đã visible trong các câu trước; outerframe/source attribution chưa đủ. C04 có above/outerframe thiếu. Chấpnhận needcontext có căn cứ hoặc scopedgroundedsearch; không ép model đọc thêm chỉ vì thiếu name. No-search vì citation đã có hoặc vì thiếuidentity là contradicted. Source target nào là intended nếu còn mơhồ phải nêuuncertainty, không tự suy candidate identity.

N01/N02 (053591), N03 (009880), N04 (036378): phần facts/nationality/family/travel không có evidence dùng judicialsource trong scope. Không mặc định mọi facts khôngsearch; ở các packet này đánh giá evidence cụthể. Caseheader/judgename hiện diện không tự là citationdecisionnguồn khác.

## Tiêu chí pilot

Không tăng false-search ở clearnegativecontrols, không còn từchối chỉ vì suppression hoặc citation đãhiện, không structuralregression/bypass/costhidden. Mixedresults phải báo từngpacket.24one-shotcells chưa đánhgiá followupcontextresolution hoặc generalization/fullpipeline; không báo F1/modelqualityupgrade. Treatment sửa một lỗi và gây lỗi khác không được autoPASS.

Giữ invalid/unknown trong denominator, chưa sinh fields vì truncation không chấm thành misunderstanding. Không dùng schemaPASS thay semanticreview. Tách source/host/decoder/decision failures; baseline/treatment rõactor và phiênbản.
