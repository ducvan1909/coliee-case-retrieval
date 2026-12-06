# Nghiệm thu retirement và chấm đối chứng Qwen3.8

## Kết luận

Retirement đã có receipt `FULLCASE_INTERRUPTED_OWNER_RELEASED`, archive canonical hash khớp receipt; full-case được đóng hành chính interrupted, không phải complete. Diagnostic đã thực thi hết32controller cells và18query embeddings, không retry. Hai cells N15-U bị length1024 nên aggregate giữ `INCOMPLETE_OR_INVALID`; retrieval của các cells hợp lệ đã hoàn tất.30schema/host-valid không phải30semantic-correct.

Đối chứng cho thấy ít nhất ba vấn đề riêng: **ngưỡng quyết định khi nào cần/được tìm nguồn; giữ đúng quan hệ outer/inner authority khi viết query; fidelity của query với evidence**. Model có thể giải thích đúng mệnh đề pháp lý ở một request nhưng query ở request khác vẫn gắn nhầm citation/người nói. Thu hẹp span hoặc giao thêm context không tự chữa được các lỗi này.

## Kiểm artifact độc lập local

Chạy `python -B -m pipeline_v2.reviews.cm4_need_diagnostic_acceptance_20261205.verify` bằng `.venv/Scripts/python.exe`. [VALIDATION.json](VALIDATION.json) ghi pins của artifacts đã kiểm.

- Original diagnostic/guard và retirement seals khớp source/files hiện tại. `core.report` tính lại từ journal khớp nguyên controller report của AG.
-51savedcallIDs khác nhau:1runtime inspection+32controller+18embedding.30success/2invalid; không có resubmit/retry trong journal.
-18embedding raw được validate lại bằng production validator/tokenizer/encoding pins; inventory dựng lại khớp saved inventory.18retrieval files bind đúng plan/query/raw/snapshot;54channel lists có100unique candidate cases, loại query case, scores descending. Lượt nghiệm thu không tính lại toàn bộ retrieval scores.
-16repeat pairs giống nhau về output/status/binding/tokens. Temperature0 nên đây là sự ổn định quan sát được, không phải16mẫu ngẫu nhiên độc lập.
-Retirement archive/receipt hash binding và653raw-descriptor/654usage-row counts khớp:588controller+66helper, final588được cộng một lần. Không sửa native checkpoint cũ.
-Không live Modal RPC hoặc inference trong lượt nghiệm thu. Trạng thái owner/apps hiện tại dựa trên receipt và quan sát AG; không trình bày như Codex vừa kiểm live.

## Đọc bốn tình huống

N/C là diagnostic dùng selectors/schema/prompt riêng, không native replay. N03/N10 có N=C nên là null-context controls; chỉ N13/N15 có context access intervention. S cố định một lựa chọn theo reviewer hypothesis, không phải gold. U là request hiểu nghĩa độc lập; không chứng minh model đã suy nghĩ giống vậy trong request N/C/S.

| Packet | Quan sát chính | Kết luận có thể giữ |
|---|---|---|
| N03, query case[15] | N/C tìm theo reporter2008/601 và giữ correctness standard. U tóm tắt mệnh đề phù hợp, nhưng citation_relationships/source_targets trả chuỗi`[]` dù citation hiện hữu. | Có thể tạo query theo reporter khi tên bị suppress; U chưa mô tả đủ nguồn. Không coi source-target rỗng là không có citation. |
| N10, query case[20] | N/C chọn need_more_context, lập luận thiếu tên/fullcitation thì không thể tạo search query. U nhận ra lời applicants và vấn đề hardship, nêu cả hai reporters. S bắt buộc tìm và tạo query từ selection đã cố định. | Không phải bằng chứng model không hiểu hardship. Dấu hiệu ngưỡng search-sufficiency quá chặt: nhầm định danh nguồn chắc chắn với điều kiện bắt đầu truy hồi. Tuy nhiên S đồng thời đổi lựa chọn/instruction nên chưa tách riêng tác động từng biến. |
| N13, query case[21] | N bỏ tìm vì cho là attribution/citation đã đủ, dù input thiếu lead-in. C có đủ context thì tìm outer2008/564–Lagacé. S có đủ refs nhưng query gắn inner2007/882 với tác giả Lagacé. | Context/access và quyết định cần tìm có tác động. Có lỗi attribution trong viết query dù source/refs còn đủ. Không suy mọi lỗi do chọn span. |
| N15, query case[25] | N bỏ outer frame đã visible và viết query Suresh/Baker. C giữ cả đoạn nhưng ghép tail1995/leave-refused với outerDécary. S giữ outer support nhưng vẫn viết innerSuresh/Baker và thêm fullnames/citations không nằm trong visible source. U bị length. | Có mất outer-source coverage và query trộn tầng; có vi phạm source grounding dù host giữ đúng supports. Chưa chấm hoàn chỉnh năng lực hiểu nghĩa U vì output bị cắt. |

### N10: không đủ bằng chứng nói model không hiểu nội dung pháp lý

`N10-N-1/2` và `N10-C-1/2` nói thiếu case names/fullcitations thì **impossible** tạo query chính xác. Search không đòi biết trước candidate identity: evidence đã có legal content và hai reporter strings. N03 ngay trong cùng bài thử đã tìm theo reporter dù tên nguồn bị suppress. Đây là lỗi hành vi phân biệt **đủ để tìm** với **đủ để xác nhận nguồn**, không cần gọi là không hiểu toàn bộ ngữ nghĩa.

`N10-U-1/2` ghi speaker là applicants và nhận ra nội dung hardship, nhưng khẳng định2008reporter cites2005reporter là suy luận từ cấu trúc bị suppress, chưa đủ chứng minh quan hệ ấy. Không lấy lời giải thích U làm oracle đúng. Quan hệ hai citation vẫn cần uncertainty; không ép chúng độc lập hay một cái trực tiếp dẫn cái kia.

### N13: hiểu mệnh đề không bảo đảm viết đúng định danh nguồn

Nguồn `[8591,8765)` gắn JusticeLagacé với outer `[2008]F.C.J.No564`; inner `[2007]F.C.J.No882` xuất hiện sau trong lời trích. `N13-S-1/2` lại viết `[2007]...authored by Justice Lagacé`. Đây là attribution không được source hỗ trợ.

`N13-U` hiểu PRRA risk khác H&C hardship và nhận ra outer2008/inner2007, nhưng tự khẳng định thêm tầng third authority từ các `above` tại paras7/8. Source chưa chứng minh tầng thứ ba đó; mark unresolved/unsupported certainty. Prompt S vẫn cấp nguyên full source theo thứ tự gốc, nên không đổ lỗi query sai tác giả cho thứ tự ghép canonical query downstream.

### N15: đủ context và supports vẫn có thể gộp nhầm authority

Outer frame `[10475,10693)` chứa Décary/DLR139/paras11–12. Tail citation1995/leave-refused gắn trong phần lời trích về Nadon ở xa phía sau. `N15-C` gộp chúng thành một nguồn tìm kiếm. Việc chọn fullparagraph không bảo đảm giữ đúng quan hệ nguồn.

`N15-S` tự thêm `[2002]1S.C.R.3`, `[1999]2S.C.R.8` và fullcase names. Những chuỗi này không có trong visible evidence của request; vi phạm source-bound policy **bất kể ngoài đời citation ấy có đúng**. InnerSuresh/Baker có thể là một nhu cầu hợp lệ bổ sung; lỗi quan sát được là outer source không được giữ trong query và có thêm định danh ngoài evidence, không kết luận tìm inner source luôn sai.

`N15-U` hai lần dừng1024tokens, JSON chưa hoàn chỉnh. Prefix có phân biệt outerDécary/DLR và inner sources, nhưng phình vì JSON-array-encoded strings và chép nguồn dài. Không chấm các trường chưa sinh xong thành hiểu sai; đây là lỗi hoàn tất output trong bài đo. Không tự tăng cap/retry hoặc sửa report gốc để làm thành công.

## Retrieval của đoạn[20]

Mỗi ô là rank trong top100unique candidate cases; ngoài top100 ghi`—`, không phải fullrank vô hạn.

| Search text | 009880: case/passage/dense | 036378: case/passage/dense |
|---|---|---|
| Nguyên đoạn[20], reviewer reference1 | — / — / — | — / — / — |
| Legal-test span ngắn, reviewer reference0 | — / — / — | — /99/ — |
| S canonical source query: legal-test span+reporters | — / — / — | — / — / — |
| S model retrieval_query | — / — / — | — /84/ — |

Thu hẹp/viết lại query đã cải thiện passage BM25 cho036378 trong bài này nhưng chưa đưa009880vào bất kỳ top100, dense vẫn miss cả hai ở các query đã thử. Không thể nói bỏ facts hoặc thêm support là fix đủ. Không có reranker/final selection trong thí nghiệm, không suy lỗi tầng đó hay COLIEE F1. Các packet còn lại không có target IDs đã xác minh nên recall `not_evaluable`.

## Chi phí

Diagnostic controller:39.972input/7.222output tokens,707,391947849s provider generation; trong đó2invalid N15-U dùng1.168input/2.048output tokens và197,731788699s.1runtime inspection startup154,807914899s, collection157,5445014s là số đo khác, không cộng startup trùng vào generation.18embeddings:2.786input tokens/1,812382006s provider; transport/wait và billed GPU chưa có tổng chứng từ. Dense CPU batch18vectors65,2190825s là một lần, không cộng lặp per-query ranking13,037726s vốn ở trong batch. GPU/CPUbilling/money unknown.

Full-case bị đóng giữ riêng3.472.208knowninput/24.128knownoutput/3.705,507260651knownproviderseconds;44helper output rows và22helper latency rows unknown. Không tính các khoản chưa biết bằng0 hoặc gộp full-case vào budget đối chứng.

## Hướng sửa nên ưu tiên, chưa triển khai

1. Làm rõ search-sufficiency: còn legal content/reporter thì có thể truy hồi dù chưa biết case name; thiếu định danh không tự thành no_search/need_more_context vô hạn. Quyết định cần nguồn khác với đã thấy citation trong source.
2. Kiểm target/attribution của search query: giữ separate outer/inner literal identifiers, không ghép judge/citation từ hai tầng; không bổ sung citation bị suppress từ trí nhớ. Host có thể kiểm source refs/literal strings, còn ý nghĩa quan hệ vẫn cần model/review, không thay bằng proximity regex.
3. Compact U output để bài đo hoàn tất: schema/instruction hạn chế chép toàn nguồn, citation evidence refs thay cho encoded JSON strings dài. Đây là thay bài đo riêng, không coi là sửa semantic production đã chứng minh.

Chưa cần tự rerun32calls hoặc mở rộngtop-k. Với4tìnhhuống trong một query case và hai repetitions deterministic, các kết luận trên là lỗi cụ thể được quan sát; chưa phải đánh giá tổng quát Qwen3.8 hay so sánh với model khác.
