# Nhận định Q4.1 trước khi nối EVALUATION

Nhận định này dựa trên LOCKED_OUTPUTS đúng pin, nguồn pilot read-only và frozen post-fit evidence/receipt theo từng session–variant–query case–need–search query–candidate case. Chưa đọc EVALUATION.json hoặc kết quả Q4.2/R3.3 khi khóa. Đã biết các nhãn và giả thuyết trong audit Q3.1 trước đây, số tổng hợp pilot từ kế hoạch và năm candidate case người dùng yêu cầu; **không tuyên bố đánh giá mù**. Đây không phải một tập gold identity mới.

## Toàn bộ 94 cặp

BASELINE49cặp:43not_select,6pending. CONTEXT45cặp:32not_select,2select,11pending. Tổng77có kết luận và17chưa kết luận. Pending không là negative. `cites_other` và `unresolved` trong canonical conclusion được giữ riêng; not_select không chứng minh model đã nhận diện đúng một án khác. Mỗi kết luận là về target của need/search query hiện tại, không tự là whole-query-case negative.

77quyết định có đúng77attempt liên kết đầy đủ khóa session/variant/query/need/search/candidate,477evidence rows khớp wire alias/canonical ref/case/span/text. Manifest/admission payload/schema/excerpts và receipt registry-binding được đối chiếu. Đây là **host records cho payload sau fit và receipt**, không network capture độc lập, không chứng minh legal citation đúng. Native timeline trong locked boundary có77conclude actions, không có conclude lặp trên cùng session/need/search/candidate; khác biệt giữa variants được giữ riêng trong DECISION_HISTORY, không collapse theo candidate ID.

Kiểm đúng authoritative response schema:77exact receipt actions hợp lệ, không strip field hoặc đổi alias.29tool-descriptor checks có UNKNOWN do root descriptor thiếu `ready` trong properties dù anyOf branch có; authoritative response schema không lỗi này. Đây là hai lớp khác nhau, không phải29model citation lỗi. Selected-role subset checker chỉ proxy:2match,75UNKNOWN; không tương đương gate authority. Cụ thể004608 có một query ref hợp lệ theo schema nhưng không nằm trong mutable review_evidence roles; cần identity-packet/retained-context contract để chốt authority, không suy vi phạm hoặc tự cấp quyền từ visibility.

## Năm candidate case và hai variants

| Query case → candidate case | BASELINE | CONTEXT | Nhận định độc lập theo evidence ở quyết định |
| --- | --- | --- | --- |
|028250→003821|Ngoài shortlist|select|Có giả thuyết original quoted authority hợp lý; formal citation ID chưa được xác minh.|
|028250→004608|Ngoài shortlist|select|Cùng author/date/body cues với003821; hai official IDs vẫn riêng, không gộp từ tương đồng.|
|028250→063754|Ngoài shortlist|not_select|Model phân biệt tác giả Shore của án chứa đoạn trích với deMontigny đang được dẫn; chưa chứng minh query không sử dụng candidate ở target khác.|
|024310→064454|not_select|pending|Rule text đã thấy; lý do cites_other chưa có bridge định danh mạnh từ query footnote pointer.|
|024310→092108|not_select|pending|Model thấy rule trích Remington; query paragraph4 nêu Teitelbaum không hiển thị tại quyết định này. Không thể coi nguồn offline đó là evidence model đã thấy.|

Không có matched-arm contrast cho ba candidate case028250 vì BASELINE không shortlist chúng. Hai pending024310không có decision-time snapshot, không đánh như model đã bác bỏ. Model có thể thể hiện phân biệt đúng cấu trúc citation mà vẫn không khớp nhãn outcome toàn query case; cần tách hai câu hỏi trước mọi thay đổi.

### 028250 →003821 và004608

SessionCONTEXT `02f944dc4b6d677351776fc8608e8a1656ccaf59ceaa5a56621d125e035841c0`, need `need-56213750b531574746d8401e`, search query `93fa25daad49ad8819d67e8bc36dec7186d07e216df96d95e1f9d258e4a1e058`.

-003821: native request `e86d97e52f401f51416eaf640bcab7e38a45b21a8b67be6d8f7f794169b180a8`, attempt `e18556fab22a842afb4e11370ea7968b2818dc3563688c38277ad4db99195d2f`; query r1 `[15687,17235)` có introduction “Justice de Montigny”/reporter2009FCJ1387 và quoted paragraph17–20. Candidate r4 `[0,900)` có deMontigny,15/6/2009 và Ramsawak; r5 `[9723,11460)` có phần văn bản được trích. Canonical chosen refs được giữ trong DECISION_ROWS/EVIDENCE_ROWS.
-004608: request `d9dcb080394f8d8b7f4a09e4b70982c9f87af83bbfef2d6f14512b89b2d5b2fc`, attempt `7cb4f06519e4462cde872e28c2a6c5ce3873e9d82360b36c6489ff55e899c454`; header r5 `[0,1772)` cùng judicial/date observations, rule r6 `[10856,12666)`. Query includes introduction và các đoạn17–20 qua r1/r2/r3.

**Ủng hộ model:** không chỉ câu chữ giống; query chỉ đích danh judicial voice deMontigny, candidate own header phù hợp, body có numbered reasoning tương ứng. Đây là giả thuyết candidate là nguồn của quote, khác “bất kỳ án nào có câu tương tự”. **Phản bác/thiếu:** candidate own formal reporter/neutral identifier không hiển thị đầy đủ; names/citations bị che. Trong quote còn Mandamin/Gibson/MacKay/Baker là các nguồn cấp dưới. Không được đồng nhất mọi tên hoặc pinpoint trong block với candidate. Không có proof chính thức từ query2009FCJ1387 đến mỗi official dataset ID. Hai bản có raw hash khác, cùng thông tin nhận diện không chứng minh được phép gộp IDs.

### 028250 →063754

Request `678c53a153e86f122d1579bb6cb51b978bb312be57f4b2285818a9ef7edb62d1`, attempt `4c799d158ee3bf0a95f11e39afd9ef8c5d562805ba99886d1efc5fe382328a1d`. Query r1 `[15069,19330)` có context26–28 và deMontigny attribution; candidate r5 `[0,900)` có **Shore, J.**, r8 `[29261,31019)` có đoạn quote tương tự, r6 có Leobrera party context.

Reason lưu rõ candidate authored byShore nhưng quote deMontigny. Vì vậy không có căn cứ nói model hoàn toàn không biết phân biệt chính án với án chứa quote. **Giới hạn:** different author không tự là negative, vì tòa hiện tại có thể adopt quoted reasoning hoặc query cite cả containing case và original case. Scope hiện tại cần bridge riêng; không áp judge mismatch làm filter, không suy whole-query-case rejection từ một source target. Những citation IDs không có trong evidence hiện tại vẫn UNKNOWN.

### 024310 →064454

BASELINE session `deb908ce9ff0a3d0cf4874099bc74eee1016710cbed17b1a9160d3f281f5c50e`, need `need-c0176ba84d3d020620bb6d2a`, search query `1817549ab2003a96c8aa1b4a2fab81476ed02aef6a56d9462d3825f195b129fd`; request `64bdc4cfc13355d6c3d6e5560ce311730db349173b5e395732511a2952c71346`, attempt `93ea9612230e68b24abe1232905d921199a1e360ae8e5074431e85582af275a9`.

Query r4 `[583,1051)` chứa bốn nguyên tắc và footnote1pointer; candidate r5 `[0,900)` có Rouleau/trademark appeal, r6 `[5989,7138)` chứa đúng rule và suppressed authorities. Model reason nói candidate quy rule cho án khác và khác procedural context. **Ủng hộ:** model nhận ra citation/attribution phía candidate, không thiếu rule text. **Phản bác:** query footnote identity chưa được mở tại quyết định; candidate chứa/viện dẫn authority khác không loại khả năng query đang cite chính candidate vì adoption. Khác chủ đề trademark không đủ disprove identity. `cites_other` cần chứng minh đúng target khác, không đơn thuần “candidate cũng cite một án khác”. Unresolved có thể phù hợp hơn khi bridge thiếu, nhưng chưa chạy counterfactual hoặc đổi verdict.

Full query source offline có footnote sau `[1641,…1854)` với C.P.R.(3d)225/p229, còn source paragraph4 giới thiệu Teitelbaum/p299. Đây là hai source targets có thể khác nhau; không tự gán một need thành toàn bộ query case. Những thông tin offline không tự trở thành evidence được model nhận ở request trên.

### 024310 →092108

Request `d0338791af58fac19c10fbbe9baa9eed3817639ac09f93f1fc5002e44e27a3e5`, attempt `b47a7268f7482c423bd55a4204fd03260e9a6ad61f975c1d183d6269f36a5f43`. Query r1 `[583,675)`, r2 `[291,583)`, r3 `[583,1051)` chỉ có current principles/footnote pointer, **không có đoạn Teitelbaum/p299**. Candidate r4 `[0,900)` có Teitelbaum, r5 `[17830,19519)` dẫn Remington/Rouleau và rule.

Model nhận ra candidate đang dẫn nguồn khác, nhưng chưa có bằng chứng current query target là nguồn khác candidate. Đồng thời không được phê model đã bỏ qua query Teitelbaum introduction: introduction đó không hiện tại. Claim source identity và claim legal rule use phải tách; cùng rule không đủ select, candidate cites other không đủ not_select. CONTEXT pendingkhông được gán lý do của BASELINE hoặc tưởng tượng evidence cuối đã đủ.

## Case Profile có sẵn: bổ sung gì và không bổ sung gì

Chạy nguyên extractor `cm4-case-identity-extractor-v3` trên104source-role invocations/73unique profiles, nguồn theo sealed manifest pins; không bật profile trong pilot.13fields/profile =1.352field instances; nhiều giá trị trên cùng field khiến value rows khác field count. So77decision snapshots:159value rows đã hiện trong post-fit,4offline/partial,843missing-profile-value;221rows thuộc17pendingkhông có decision snapshot. Không gọi missing “không có dữ kiện trong toàn án”; chỉ extractor chưa xuất.

Bốn value rows bổ sung đều **judges inferred**: Heneghan002706,McKeown007516,Mosley086090 ở hai variants. Chúng không đủ điều kiện judges explicit của projection hiện hành. Trong năm case trọng tâm, giá trị profile có ích về judge/date đã visible; profile không khôi phục own case_name/neutral/reporter IDs đang thiếu. deMontigny ở003821/004608explicit, datesinferred; Rouleau/Teitelbaum/Shore chỉinferred. Không biến inferred thành explicit hoặc coi khác judge là verdict.

Upper-bound test gọi projection hiện có với tất cả fields được mode cho phép, **chưa xét actual need eligibility/final fit**:22/77CORE và22/77CORE_WITH_JUDGES còn nonempty, chủ yếu dateinferred vẫn giữ uncertainty dù raw header đã thấy. Đây không phải22request thật sẽ inject hoặc22verdict đổi; không có inference. Field-status conflicting0 và mọi literal span validate không chứng minh semantic error0. Năm focus đọc thủ công không xác nhận profile gán sai một own judge, nhưng formal identity vẫn thiếu, chưa có reference độc lập để chấm toàn bộ fields.

## Giả thuyết và thay đổi nhỏ nhất đáng thử — chưa triển khai

| Giả thuyết | Bằng chứng ủng hộ | Phản bác/giới hạn | Thử nghiệm nhỏ nhất |
| --- | --- | --- | --- |
| Identity bridge bị thay bằng text/author/date match | Hai select028250dùng matching header và quote nhưng thiếu formal ID | Model đã nhận ra containing-case khác; bridge có thể hợp lý cho current target | Bổ sung structured bridge provenance vào identity packet hiện có: query introduction/target span ↔ candidate own identity refs, giữUNKNOWN khi formal ID thiếu. Không auto-reject. |
| Negative target mất scope |024310reason “candidate cites other” và topical mismatch khi footnote chưa mở|Có thể not_select đúng cho một target nhưng không toàn query|Kiểm negative assertion cùnghypothesis_id/need: xác định nguồn khác bằng querytargetrefs; nếu chỉ cócandidatequote-otherthì unresolved. Fixture cần giữ hợp lệ trường hợpadopted_quote.|
| Lack citation context ngoài fit |092108decisionkhông thấy queryp4;064454footnotepointer|Không tự chứng minh haiđoạn cùngneed|Cung cấp targeted read offer cho introduction/footnote/antecedent đúng source target và current rights, đo receipt sau fit. Không mở mọi source.|
| Profile tự sửa identity |CaseProfile cấu trúc hóa judge/date|Phần lớn đãvisible,formalIDsunknown,4newjudgesinferred|Ưu tiênsource-target/quote-role provenance trước bậtprofile. Nếu thửprofile thì selectivecurrentpolicy+uncertainty, giữOFFchoaudit/pilot.|
| Hai ID cùng án có thể gộp |003821/004608cùngfacts và overlap|Official IDs/hash khác,nguồn bịche,không có aliasauthority|Chỉ báo possible duplicate; không merge IDs hoặc cache verdict theo candidate.|

Không có căn cứ audit này để tự sửa runtime, prompt, extractor, tăng corpus/query groups hoặc resume17pendingcandidates/ba phiên dở. Không định lượng precision/recall gain từ proposal. Cần Main đối chiếu các bảng đã khóa theo need với audit độc lập khác, giữ bất đồng và bổ sung nhãn target-specific trước khi quyết định triển khai.
