# Q4.1 — Citation & Identity Audit offline

Kiểm ngày21/12/2026, giờ Việt Nam. Nhánh `codex/review-quality`, base `c039e3c51833ec4d33d79c14ec43fe85b2cc6b5f`; kế hoạch/AGENTS/CM4_CURRENT đọc từ main `1a9cdca`. Dữ liệu đánh giá từ `0d1d5b4`, nguồn pilot dừng tại `E:/r3b/p`, runtime pilot `a4544ef`. Main giao implementer script và tester_advanced độc lập, kiểm lại code cuối. Chỉ ghi trong thư mục audit này; không cập nhật CM4_CURRENT vì quy tắc riêng chỉ cho phép thư mục Q4.1 và Main tổng hợp trạng thái chung sau ba audit.

**Kết luận:** model có biểu hiện phân biệt án gốc của quote với án chứa quote; không đủ căn cứ nói mọi lỗi do không hiểu attribution. Điểm yếu được quan sát là bridge định danh chính thức và scope của negative conclusion: cùng author/date/text không xác nhận official case ID; candidate đang cite án khác cũng chưa đủ để kết luận query target không phải candidate. Case Profile hiện có bổ sung ít nguồn thông tin chưa thấy, không giải quyết được các formal IDs bị thiếu. Không có evidence counterfactual chứng minh precision/recall sẽ đổi nếu bật profile hoặc sửa kiến trúc.

## Tập cặp và trạng thái

| Variant | Shortlist pairs | select | not_select | Chưa kết luận |
| --- | ---: | ---: | ---: | ---: |
| BASELINE |49|0|43|6|
| CONTEXT |45|2|32|11|
| Tổng |**94**|**2**|**75**|**17**|

77canonical conclusions gồm2`cites_B`,42`cites_other`,33`unresolved`. Giữ17pending riêng, không gán thành negative; not_select/unresolved không đồng nghĩa model đã xác định đúng một án khác. [PAIR_ROWS.csv](PAIR_ROWS.csv), [ASSESSMENTS.csv](ASSESSMENTS.csv) giữ đủ94khóa query case/need/search query/candidate/variant/session; [DECISION_ROWS.csv](DECISION_ROWS.csv) giữ77request/attempt/action IDs và reason. Có77native conclude actions trong pilot boundary, không kết luận lặp cùng session/need/search/candidate. Bốn cặp053591 có relation khác giữa variants (056675,086229,098047,039734), được giữ nguyên trong [DECISION_HISTORY.csv](DECISION_HISTORY.csv), không collapse theo candidate. Script history dành đúng cohort một need/search đầu mỗi query case, không dùng để suy contrast xuyên need trong corpus khác.

Reason chịu cap240characters của contract và một số kết thúc giữa câu; giữ nguyên bản ghi, không viết tiếp ý model. `hypothesis_id`, `target_status=bound` và identity packet có sẵn không tự chứng minh official citation identity: bound source-target scope khác semantic source resolution.

## Đầu vào, quyền và evidence model thấy

LOCKED_OUTPUTS raw SHA đúng pin **`878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004`**. Kiểm40input hashes và các tệp được đọc trước/sau; nguồn giữ nguyên. Không dùng `p4_locked_final.json` lỗi alias, không khởi tạo controller hoặc resume để lấy dữ liệu. Không đọc Q4.2/R3.3 trước hoặc sau khóa audit này.

77quyết định liên kết đúng77attempt bằng full scope, không chỉ native request ID hoặc alias. Payload prepared khớp payload admission; manifest/payload/excerpts/schema SHA và receipt binding khớp record registry. [ATTEMPT_ROWS.csv](ATTEMPT_ROWS.csv) ghi từng lớp. Mức proof là **HOST_PREPARED_ADMITTED_RECEIPT_BOUND_NOT_NETWORK_CAPTURE**, không phải packet capture độc lập hoặc semantic PASS.

477canonical evidence rows đều khớp post-fit wire text/case/span/ref alias;293rows được canonical conclusion dùng,184rows visible nhưng không chọn cite. [EVIDENCE_ROWS.csv](EVIDENCE_ROWS.csv) tách hai nhóm. Kiểm thêm sealed manifest → source mapping → raw bytes: **477/477literal slices, UTF-8 boundaries và source hashes khớp**, trên87physical source files, trước/sau không đổi. [SOURCE_BYTE_CHECKS.csv](SOURCE_BYTE_CHECKS.csv), [SOURCE_BYTE_SUMMARY.json](SOURCE_BYTE_SUMMARY.json). Tên `.bin` là storage ID, không phải raw source SHA; đã đối chiếu hash đúng, không suy từ filename.

**Quyền cite có nhiều lớp:**

-77/77exact receipt actions hợp lệ theo frozen **response `manifest.schema`**, không strip `ready`, không sửa alias/args: [RESPONSE_SCHEMA_AUTHORITY.csv](RESPONSE_SCHEMA_AUTHORITY.csv). Đây là membership của schema được cung cấp, chưa replay dynamic Source Gate hoặc identity-packet readiness.
-Kiểm **tool descriptor** riêng có48match và29UNKNOWN vì root descriptor thiếu `ready` trong properties dù anyOf branch có; authoritative response schema không lỗi đó. Không gọi29UNKNOWN là model dùng ref sai.
-Selected-role subset proxy có2match/75UNKNOWN, không phải quyền cite đầy đủ. Hai match không phải cả haiselect.004608 có query ref không nằm trong mutable review_evidence roles nhưng vẫn thuộc frozen response schema; cần packet/retained-context contract đúng thời điểm để chốt, không suy gate violation từ proxy. Registry full opaque binding algorithm chưa tái tính; chuỗi receipt-binding trùng không thay thế proof đó.

Visibility, schema permission, retained/selected packet refs, model reason và legal citation correctness được giữ riêng. Host action result success không chứng minh đúng ngữ nghĩa. Không tự mở quyền đọc/cite hoặc dùng profile thay evidence.

## Điều tra năm case

Nhận định đầy đủ, hỗ trợ/phản bác, request/attempt/ref/hash/span và hypotheses đã khóa tại [MODEL_ASSESSMENT.md](MODEL_ASSESSMENT.md), [FOCUS_MATRIX.csv](FOCUS_MATRIX.csv).

| Query case → candidate case | BASELINE | CONTEXT | Phát hiện chính |
| --- | --- | --- | --- |
|028250→003821|Ngoài shortlist|select|Query introductiondeMontigny/reporteryear và candidate ownheader/body hỗ trợ giả thuyết original quote; thiếu formal ID.|
|028250→004608|Ngoài shortlist|select|Cùng hỗ trợ và giới hạn; hai official IDs giữ riêng, không normalize theo text.|
|028250→063754|Ngoài shortlist|not_select|Reason phân biệt ownShore với quoteddeMontigny; different judge không tự là negative về toàn query case.|
|024310→064454|not_select|pending|Rule đã thấy; footnote identity chưa thấy, candidate cites other/topical mismatch không đủ disprove cùng target.|
|024310→092108|not_select|pending|Model thấy candidatequoteRemington; queryTeitelbaum/p299 không hiện trong snapshot quyết định này.|

Không có paired-arm đối chứng cho ba028250targets vì ngoài BASELINEshortlist. Hai024310CONTEXTpendingkhông có decision snapshot, không mượn reason/evidence từ BASELINE. Query case có thể có nhiều citation target; kết luận đúng cho một target không tự giải thích gold quan hệ toàn án.

Model đã thấy các nguồn lồngMandamin/Gibson/MacKay/Baker và có thể dùng author/date/body cues, nhưng own formal reporter ID/tên án bị che không được khôi phục. Legal rule ở một candidate có thể vừa là quote vừa được tòa chấp nhận; không phân loại chỉ từ quote marker hoặc tên judge. Thông tin chỉ thấy khi đọc full source offline (footnote/introduction khác target) được ghi riêng, không giả làm evidence model nhận.

## Case Profile hiện có

Chạy nguyên **extractor v3**, không sửa extractor hoặc bật profile. Sealed-source chain được kiểm: LOCKED manifest SHA → session mapping pin → raw source pin → profile spans.104source-role invocations (94candidate +10query),73unique profiles;13fields/profile =1.352field instances.1.361value rows do một số field có nhiều giá trị. [PROFILE_FIELDS.csv](PROFILE_FIELDS.csv), [PROFILE_SUMMARY.json](PROFILE_SUMMARY.json).

| Candidate profile value rows ở94cặp | Số |
| --- | ---: |
| Có value và đã nằm trong post-fit evidence |159|
| Có value nhưng offline/partial ở decision |4|
| Không có profile value |843|
| Pending, không có decision snapshot |221|

Mẫu sốvalue rows1.227khác field instances; đây không phải precision/recall của extractor. Bốn bổ sung đều judges **inferred** (Heneghan002706,McKeown007516,Mosley086090ở hai variants), không đủ điều kiện judges explicit của projection hiện hành. Năm focus không có thêm own case_name/neutral/reporter IDs; judge/date observations có sẵn chủ yếu đã visible.003821/004608datesinferred phải giữ uncertainty; Rouleau/Teitelbaum/Shoreinferred không được tự nâng thành explicit.

Extractor trả0field-statusconflicting trong batch; span validation không chứng minh semantic error0. Kiểm thủ công nămfocus không xác nhận sai own judge, nhưng không có independent field gold cho toàn104profiles. Missing profile value không chứng minh toàn source không có thông tin.

Projection upper bound bằng hàm hiện có, cho toàn allowed fields **chưa xét need eligibility/final fitting**:22/77CORE và22/77CORE_WITH_JUDGES nonempty. Phần lớn dateinferred/uncertainty lặp header đã thấy; không phải22nguồn phân biệt mới,22request sẽ inject hoặc22verdict đổi. [PROFILE_COMPARISON.csv](PROFILE_COMPARISON.csv), [COMPACT_POTENTIAL.csv](COMPACT_POTENTIAL.csv). Profile thực tế giữOFF. CPU profile batch6,426s wall/6,313s CPU, một mẫu local, không latency/cost live.

## Khóa độc lập rồi mới nối nhãn

[INDEPENDENT_LOCK.json](INDEPENDENT_LOCK.json) khóa6files, gồm bảng94cặp, matrix10focus-arm rows, profile comparison và MODEL_ASSESSMENT trước khi đọcEVALUATION. Đã từng biết các nhãn lịch sửQ3.1/giả thuyết và số tổng hợp từ kế hoạch, nên không gọi đây là blind evaluation. Không đưa gold vào tín hiệu hoặc thay nhận định để khớp nhãn.

Sau khóa nối đúngEVALUATION từ0d1d5b4, raw SHA `f657fe67a9ca19bec9f5f2fdaba8094e27f071c02a784202a2c603051801d310`;6/6finding hashes vẫn nguyên. [POST_LOCK_EVALUATION.csv](POST_LOCK_EVALUATION.csv), [POST_LOCK_EVALUATION_SUMMARY.json](POST_LOCK_EVALUATION_SUMMARY.json): trong94cặp có2selectednon-gold,3concludednot-selectgold,2pendinggold và15pendingother. Ngoài shortlist được giữ ở gói đánh giá, không thêm thành cặp đã Review.

EVALUATION ghi observed partial outputs: BASELINE TP0/FP0/FN12 (4/5phiên hoàn tất), CONTEXT TP0/FP2/FN12 (3/5hoàn tất). Đây là số gói đã khóa, **không F1 toàn pipeline hoặc target-specific identity gold**. Nhãn toàn query case chấm003821/004608FP và063754miss, không làm mất các hỗ trợ/phản bác đã khóa về current source target.024310có2goldnot_select ởBASELINEvà2pendinggold ởCONTEXT, không coi pending là model đã xác nhận negative. Main cần đối chiếu đúngneed với R3.3 sau các bảng độc lập; Q4.1 chưa đọc kết quả đó.

## Thay đổi nhỏ nhất đáng thử và giới hạn

Ưu tiên **làm rõ/kiểm bridge trong identity packet và hypothesis hiện có**, không tạo thêm judge hay thay extractor: tách querycitation-introduction/antecedent, candidateownidentity và quotedauthorityrefs, ghi target scope của positive/negative assertion. Với `cites_other`, cần evidence về nguồn khác của đúngquerytarget; việc candidateciteánkhác hoặc khác topical context chưa đủ. Khi bridge thiếu, giữ uncertainty hoặc targetedread hiện hành đúng quyền chofootnote/introduction, không auto-reject.

Đó là proposal cho thử nghiệm có fixture/regression và needed-target annotations riêng, không triển khai trong audit. Cần kiểm trường hợp adoptedquote và candidateđược cite qua nguồn khác để không giảm recall; hard gate bắt formalID ở mọi án bịche có thể làm tăng unresolved. Không gộp officialIDs, cache verdict theo candidate hoặc bật profile đại trà. Chưa đo precision/recall gain hoặc modelcounterfactual. Hypotheses/support/counterevidence/minimalchange table nằm trong MODEL_ASSESSMENT đã khóa.

Tester_advanced độc lập: **17/17tests PASS**, tái hiện94/77/477, verifyactualresponse schema77/77 và6/6finding lock; read-only review codecuối và sourcepins. [INDEPENDENT_REVIEW.md](INDEPENDENT_REVIEW.md), [TEST_RESULTS.json](TEST_RESULTS.json), [FINAL_CHECKS.json](FINAL_CHECKS.json). Chỉ chạy test phù hợp audit, không sửa/đòi chạy toàn runtime. Source before/after/hash/UTF-8 PASS không chứng minh COLIEE relation đúng.

Giữ raw source/ledger/context ngoài Git trong `local/` ignored; Git chỉ code, metadata, findings, checksum và CLI.0provider requests/token/cost mới, không prepare/inference/retrieval/rerank/deploy, không sửa prompt/runtime/pins/nhãn, không resume hoặc mở46nhóm. Không sửa artifact audit khác. [CLI bàn giao](AG_HANDOFF.md). **Dừng sau audit Q4.1.**
