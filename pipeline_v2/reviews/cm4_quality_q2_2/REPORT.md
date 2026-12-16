# Q2.2 — Case Profile tại host

**LOCAL ACCEPTED · 16/12/2026, 21:45 ICT.** Nhánh `codex/review-quality`, worktree `C:/Users/ducva/.codex/worktrees/review-quality/coliee-case-retrieval`, tiếp tục từ Q2.1 `41eb361c0a850ed88ab0a7abe8bb6abd3d3f4145`. Đọc hướng dẫn CM4_Q2_2_CASE_PROFILE_CODEX.md và kế hoạch mục 2–5, 8 từ main commit `9604695`, AGENTS.md, CM4_CURRENT.md, CASE_TERMINOLOGY.md và báo cáo/index/store Q2.1. Không tạo lại branch hoặc merge main. Không đọc output/tập tham chiếu mới của AG; không sửa file của Retrieval Quality hoặc AG.

## Sản phẩm và ranh giới

Thêm duy nhất production module `pipeline_v2/experiments/context_manager_v2/case_identity_profile.py`. Extractor/validator CPU dùng chung cho query case và candidate case. Không sửa API Q2.1, không thêm runtime dependency, không tạo cache production, DTO model, context injection, tool hay prompt integration. [REUSE_MAP.md](REUSE_MAP.md) ghi quyết định tái dùng và phần còn thiếu; [HOST_MODEL_MATRIX.csv](HOST_MODEL_MATRIX.csv) là ma trận dữ liệu nội bộ và điều kiện chỉ có thể xem xét trong Q2.3.

Adapter nhận bytes cùng `case_id`, `source_role`, `source_version`, hash mong đợi và optional index đã có. Q2.1 dùng tên kỹ thuật `query_case_id` làm source locator; adapter kiểm ID thực ở biên này, profile chỉ xuất `case_id` trung tính và `source_role` đúng `query case`/`candidate case`. Không serialize index hoặc tên vai trò kỹ thuật đó vào profile. Single-source CLI đã kiểm candidate case giữ đúng role và không có khóa `query_case_id` trong host record.

Các đối tượng profile/field/value được factory trả về dưới dạng frozen dataclass và tuples. Host record bắt buộc có `source_hash`, source version, profile version và extractor version. `to_dict()` là bản sao tách biệt **chỉ để lưu/kiểm tại host**, có metadata riêng tư; không phải object gửi model. Không triển khai serializer model dùng chung với host object.

## Contract và API

```python
from pipeline_v2.experiments.context_manager_v2.case_identity_profile import (
    build_profile, validate_profile, resolve_ref,
)

profile = build_profile(case_id, source_role, source_version, expected_hash, raw_bytes, index=index)
validate_profile(profile, raw_bytes, expected_role=source_role,
                 expected_version=source_version, expected_case_id=case_id,
                 expected_hash=expected_hash)
date_field = profile.field('decision_date')
literal = resolve_ref(profile, value_ref, raw_bytes)
host_record = profile.to_dict()  # Chỉ host; chưa có đường gửi model.
```

`index=None` dựng một index trong lần build. Index có sẵn được kiểm type/version/ID/hash, raw bytes, full partition và binding/span từng row; không build lại. Query case/candidate case giữ cùng ID nguồn thật. Các expected flags ở validator nên được caller cấp đủ khi dùng lại dữ liệu trong một context khác, đặc biệt role và source version. Ref bind profile/extractor version, ID/role, source version/hash, field, span và extraction method; resolve trả đúng nguyên văn nguồn. Đây là host ref, không phải offered evidence ref của request và không cấp receipt/coverage/quyền conclude.

Validator kiểm strict UTF-8 toàn nguồn, SHA-256 toàn raw bytes, metadata/version, bộ trường/method cho phép, field/value/check-level consistency, span nửa mở không cắt codepoint, literal text, normalized date, derived-year linkage, ref và suppression marker. Giữ nguyên source bytes và Unicode/CRLF. Đối chiếu provenance không phải bằng chứng semantic identity đúng trên mọi bản án; không gọi validator này là bộ đánh giá COLIEE hoặc một bộ chứng minh chủ thể ngôn ngữ tổng quát.

P0: `case_name`, `decision_date`, `decision_year`, `court`, `judges`, `neutral_citation`, `reporter_citations`. P1: `docket_number`, `parties`, `case_aliases`, `judgment_author`, `language`, `decision_type` hiện **unknown/unchecked**, không tự điền từ tên án, chữ ký hay body. Không tạo holdings/relevance/verdict.

Mỗi giá trị giữ normalized value khi phù hợp, `raw_text`, UTF-8 byte span, method, value status, reason và ref. Nguồn/hash/version được liên kết ở cấp profile. Hai trục độc lập:

- Value/field status: explicit, inferred, suppressed, conflicting, unknown.
- Check level: unchecked, partially_checked, checked. Phiên bản extractor này chỉ đánh dấu P0 **partially_checked** vì chỉ kiểm vùng/header/pattern được hỗ trợ; không tuyên bố đã kiểm mọi vùng whole source. P1 luôn unchecked. Không có field được tự nâng thành checked.

`explicit` chỉ dùng self-header labels hoặc các dạng standalone có vị trí/chủ thể phù hợp. Các đoạn quoted, appealed/under-review, party/body, summary/statute/counsel/footnote bị loại khỏi phạm vi self-header theo guards bảo thủ. Quotation signals chỉ là cue hỗ trợ; không suy identity từ quote depth. Bare date có court/judge clues chỉ là **inferred**, reason giữ rõ khả năng hearing date chưa giải quyết. Ngày hành chính/hearing được nhận diện không tự biến thành decision date.

Ngày EN/FR/ISO hợp lệ được normalize ISO; ngày không hợp lệ không trở thành explicit date. `decision_year` dẫn xuất giữ nguyên span/ref evidence của ngày, status inferred và lý do dẫn xuất, không lấy một năm bất kỳ trong source. Bilingual date/court aliases có thể giữ cả evidence mà không tạo conflict giả. Tên án khác raw string chưa được tự hợp nhất thành alias; vẫn giữ hypotheses conflicting. Nhiều judges/reporter citations được giữ như danh sách giá trị có nguồn riêng, không tự quyết định một người/án duy nhất.

Suppression phải nằm trong value evidence phù hợp field được nhận diện; không dùng marker lẻ để đánh dấu mọi trường bị che hoặc phục hồi tên. Unknown không phải thông tin không tồn tại, nhất là khi own identity nằm trong paragraph đầu hay cue ngoài dạng hỗ trợ. Không suy field vắng từ cue Q2.1 vắng.

## Benchmark CPU và dữ liệu phát triển

[offline_profile.py](offline_profile.py) cung cấp benchmark và CLI single-source offline. [BENCHMARK.json](BENCHMARK.json) giữ số đo/profile field evidence và provenance host; [FIELDS.csv](FIELDS.csv) là bảng kết quả nhỏ. Không chứa whole index/corpus/ledger. Không dùng gold, verdict history hoặc ID ngoại lệ để điều khiển extractor. Không đọc annotation/reference mới của AG trước khi chốt commit.

**MEASURED:** 15 nguồn = 11 fixture phát triển + 4 nguồn lịch sử đã biết từ Q1/Q2.1. Fixture gồm EN/FR/bilingual, nhiều judges/dates, date conflict, suppressed name/date, hearing/administrative-only, multiline quote, appeal source, statute-style trap, punctuation date và empty. Bốn nguồn lịch sử: query case `024310.txt`/`053591.txt`, candidate case `030760.txt`/`086229.txt`; raw hash được đối chiếu binding trong original Q1 manifests, paths/request IDs/manifest hashes được giữ trong JSON. Không chọn query case chạy thật.

Source version lịch sử trong benchmark là nhãn content-addressed `historical-content-v1:<hash>` do caller chọn để tái hiện, không phải pin/campaign mới hoặc giả định revision corpus khác. Cả fresh/reused profile có output giống nhau. Mọi value ref resolve về đúng raw slice; reused path có test/mock cấm gọi build_index. Fresh gồm một lần dựng index, reuse không dựng lại; build index riêng được đo thành cell khác để tách chi phí. Không lặp nhiều lần để chọn mẫu đẹp.

| Nguồn lịch sử | Source bytes | Fresh CPU / wall ms | Reuse CPU / wall ms | Peak Python fresh / reuse bytes | JSON index / profile bytes |
|---|---:|---|---|---|---|
| 024310.txt · query case | 1.854 | 31,250 /40,980 | 0 /1,104 | 100.678 /6.469 | 19.451 /1.457 |
| 053591.txt · query case | 13.312 | 296,875 /298,831 | 0 /3,667 | 721.191 /45.774 | 96.695 /2.560 |
| 030760.txt · candidate case | 22.510 | 562,500 /568,114 | 15,625 /6,924 | 1.247.341 /73.393 | 159.826 /2.560 |
| 086229.txt · candidate case | 25.349 | 484,375 /483,338 | 0 /7,577 | 1.327.415 /83.373 | 136.948 /1.775 |

Tất cả mẫu gồm tracemalloc overhead; peak là Python allocations tăng trong operation, không phải RSS hoặc tổng source memory. Retained/index-build/validator timings và fixture cells có trong JSON. CPU Windows coarse ~15,625 ms, CPU=0 không có nghĩa không làm việc. Đây là một mẫu mỗi chế độ/nguồn, không phải median, SLA, provider latency hoặc token savings. Index JSON size thay đổi so Q2.1 vì nhãn source_version trong benchmark khác, không sửa index algorithm.

Kết quả host 195 field records: **25 explicit, 10 inferred, 155 unknown, 2 conflicting, 3 suppressed**. Check levels: **105 P0 partially_checked, 90 P1 unchecked**. Đây là phân bố output, **không phải precision/recall**. Conflict gồm date thực sự khác trong fixture và hai tên EN/FR chưa được giải quyết như alias; giữ đầy đủ raw evidence.

- 053591/030760 có court và judges explicit; bare header dates/năm giữ inferred, không promote thành decision identity xác minh.
- 024310 chưa trích được P0 bằng policy header hiện tại: nội dung tự giới thiệu nằm ở paragraph [1], không trong preamble. Tất cả giữ unknown/partially_checked; không kết luận source thiếu tên/ngày.
- 086229 chỉ giữ judicial header evidence suppressed; headnote/citation/statute/summary không được biến thành own case name/citation. Prefix suppression cạnh judicial header vẫn là lexical ambiguity, cần đánh giá field attribution độc lập sau này.

Extractor SHA-256 bản đã kiểm: `67716af5260140ab17b4782c000fe115b902e0fb60c1a7159fa1797540da4b24`. Profile version `cm4-host-case-identity-profile-v1`; extractor version `cm4-case-identity-extractor-v1`. Benchmark kiểm source file không đổi qua lần đo. Chưa chấm trên tập AG; chỉ bàn giao commit cố định để AG có thể đối chiếu khi được giao riêng.

## Kiểm thử và review

Tester độc lập chỉ thêm `tests/test_case_identity_profile.py`. Bản cuối **67/67 tests PASS, 0 error/failure/skip**:

- Case Identity Profile mới: **18/18**.
- Whole Case Source Index: **13/13**.
- Q1 Review Routing: **9/9**.
- Review Evidence Lifecycle: **27/27**.

Test phủ EN/FR/bilingual, nhiều judges/dates và xung đột, field-scoped suppression, administrative/cited/nested/party/appealed subjects, no-marker preamble/footnote/signature, wrong role/hash/version/source/index, invalid UTF-8/mid-codepoint spans, forged status/ref/orphan derived year, index reuse, immutability, determinism và empty. Actual `Engine.prepare` trước/sau trích host profile giữ payload như nhau; host hash không tự xuất hiện trong fixture payload. Static import search cũng xác nhận không consumer runtime nào import module mới.

Các lỗi tìm trong development được tái hiện rồi sửa trong đúng module cho phép: multiline quote/appealed header labels bị nhận sai chủ thể; calendar/status/derived-year validator guards; EN date có dấu chấm cuối bị bỏ do regex grouping; statute chapter `c.` bị nhầm style-of-cause/suppressed case name. Hai lỗi cuối có test đỏ độc lập trước patch và xanh sau patch. Review cuối còn tái hiện biến thể statute không heading; nhánh standalone style nay loại legislative reporter/chapter/section cues và test subcase đã PASS trên bản cuối, không chỉ dựa vào Summary stop. Tradeoff bảo thủ: tên bên thực sự chứa cue luật trong caption không label có thể giữ unknown; không ép explicit để tăng recall. Không dùng historical case ID để thêm ngoại lệ. Lần benchmark đầu và test draft trước sửa không được gọi là nghiệm thu cuối.

Main review implementation, benchmark/data, matrix host/model và staged diff với base Q2.1. Single-source CLI được chạy bằng fixture temporary, candidate role đúng, host JSON/hash/ref verification PASS. Không sửa source index, prompt, payload, schema, feedback, retry/recovery, tools, receipts hoặc guard. Kiểm rò host metadata qua mọi actual render/fitting/retry/fallback vẫn thuộc **Q2.3**, chưa triển khai và chưa tuyên bố PASS ở Q2.2.

Gián đoạn credits: một lệnh benchmark bị automatic approval review từ chối thực thi vì workspace hết credits; không có provider call từ lệnh đó. Sau người dùng yêu cầu tiếp tục, hai agent resume artifact đã lưu, benchmark và nghiệm thu chạy lại thành công; không thay model âm thầm hay chạy lại inference. Tổng remote inference/helper/deploy calls **0**, input/output/cost remote mới **0**, không có request unknown/retry provider phát sinh. Các phép thử ở đây là CPU/mock, không phải run tiết kiệm token.

## Bàn giao offline và giới hạn

Từ worktree review-quality, dùng venv repo:

```powershell
$python = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
& $python -B pipeline_v2/reviews/cm4_quality_q2_2/offline_profile.py
$modules = @('test_case_identity_profile','test_whole_case_source_index',
  'test_quality_review_routing','test_review_evidence_lifecycle') |
  ForEach-Object { 'pipeline_v2.experiments.context_manager_v2.tests.' + $_ }
& $python -B -m unittest -q @modules

# Single-source host extraction; thay toàn bộ placeholder bằng nguồn được phép.
& $python -B pipeline_v2/reviews/cm4_quality_q2_2/offline_profile.py `
  --source '<SOURCE_BYTES_PATH>' --case-id '<SIX_DIGIT_CASE_ID>.txt' `
  --source-role 'candidate case' --source-version '<SOURCE_VERSION>' `
  --expected-hash '<TRUSTED_SOURCE_SHA256>' --output '<HOST_AUDIT_DIRECTORY>'
```

CLI tạo `HOST_PROFILE.json` có metadata **chỉ host**. Không đưa file này vào prompt hoặc model request. Khi xác minh evidence, đọc lại đúng source/version, cấp đầy đủ expected metadata cho validator rồi resolve từng ref và so `raw_text` với source slice. Hash sai dừng; không thay bằng hash tự tính lại để vượt gate. Máy khác thiếu lịch sử/manifest phải báo missing hoặc cung cấp đúng tài sản, không bịa source/evidence.

Giới hạn: extractor chủ yếu self-header, chưa dùng first-paragraph/footer signatures để trích identity; chưa hỗ trợ mọi reporter/date/court spelling, subject cues hoặc chồng lấn quotation. Unknown/partially_checked không chứng minh vắng mặt. Courts/dates normalization chỉ cho các dạng đã hỗ trợ; names/aliases/P1 không được tự suy. Validators bảo vệ contract/provenance hiện hành, không chứng minh semantic ownership cho mọi văn bản hoặc thay thế review con người/model.

Không có blocker hiện hành cho code/test/benchmark/CLI đã giao. Độ chính xác trên tập AG/nguồn độc lập, false attribution rộng, model token cost và chất lượng retrieval/Review còn **UNKNOWN**. Q2.3 cần object mới theo allowlist/need, lựa dữ kiện có ích, kiểm ref sau final fit và sentinel leak checks qua actual render; chưa được thực hiện. Giữ M2c.2 OFF, release alias legacy và Retrieval Quality ngoài phạm vi. Không inference/retrieval mới/prepare/pin/seal/deploy/migrate/resume. **Dừng sau Q2.2**; commit/push thực tế báo trong bàn giao chat.
