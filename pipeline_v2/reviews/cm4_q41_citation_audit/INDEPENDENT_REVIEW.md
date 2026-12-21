# Kiểm độc lập tester_advanced

Agent `q41_tester_advanced`, chỉ đọc; không sửa artifact, không đọc EVALUATION.json hoặc Q4.2/R3.3. Main ghi bản bàn giao này từ evidence/lệnh agent báo. Không thay tester bằng model khác.

- Tái tính LOCKED_OUTPUTS rawSHA đúng878bc044…527004,94pairs49/45,77conclusions43/34,17pending6/11. BASELINE43not_select;CONTEXT32not_select+2select.
- Gọi audit() độc lập trên pinned raw/object và pilotroot:94pair/77decision/77attempt/477evidence, trước/sau sourcehashkhớp. Code cuối audit.py SHA`878ec0badf7ed1b7ee1b6834edbba46fa07e0d66556a451a5adcb54614b4a90a`.
- Chạy `E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m unittest discover -s pipeline_v2/reviews/cm4_q41_citation_audit -p test_*.py -v`: **17/17PASS** (12audit mutation/protocol +5profile/coverage controls).
- Verify6/6INDEPENDENT_LOCKfinding hashes nguyên, gồmMODEL_ASSESSMENT/profilecomparison; không xem labeljoin để chấm lại semantic.
- Kiểm exactreceipt.action với frozenprepared.manifest.schema:77/77PASS, rawprepared/schemahashkhớp, không stripready.29tooldescriptorerrors chỉ do rootpropertiesready, không phải citealias sai.
- Selected-role subset2match/75UNKNOWN không phải gateauthority:086229BASELINEnot_select(emptycandidate/identityrefs) và003821CONTEXTselectmatch;004608queryref hợp lệ theo response schema nhưng không ở mutablepacketroles. Không coi UNKNOWN là vi phạm.
- Review fivefocus:028250003821/004608cóauthor/date/body supports nhưng khôngformalreporterID;063754reason táchownShore khỏiquoteddeMontigny.024310064454rulevisible nhưng footnote bridge thiếu; topicalcontextkhác không đủ identitynegative. Không xác nhận verdictsemanticđúng từ protocolPASS.
- Phát hiện và yêu cầu sửa raw/object digest trust, payload/manifest/receipt binding, futurestate contamination do recursiveactionIDsearch và profileexpectedsourcepins. Các sửa đã được review, không còn defect xác nhận trên artifacthiện tại.
- ReviewMainprofile_compare/authority/verify_source_bytes/historyscripts: phân biệt visibility/pins/literal/UTF8 và semanticproof; projectionupperboundkhôngverdict. History summary chỉ đúngcohort1need/searchperquery, không dùnggroupquery/candidateđểsuycontrastxuyênneed trongdata khác.

Giới hạn còn lại: không network capture, không replay dynamicgate hoặc tái tínhopaque fullregistrybinding; không semanticgold cần theo target/field. Những giới hạn này được ghi UNKNOWN, không chặn bàn giao audit và không cấp quyền triển khai.
