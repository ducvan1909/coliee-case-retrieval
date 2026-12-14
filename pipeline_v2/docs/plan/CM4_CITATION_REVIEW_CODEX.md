# CM4 · Kế hoạch triển khai hồ sơ bản án và bằng chứng đối chiếu

**15/12/2026 · PLAN_ONLY** · [Bản ngắn](CM4_CITATION_REVIEW_OVERVIEW.md) · [Trạng thái CM4](../CM4_CURRENT.md)

## 1. Phạm vi giao việc

Khi được giao triển khai kế hoạch này, hoàn thành **Mốc 1–4** trong một thử nghiệm bật bằng cấu hình, mặc định tắt. Mục tiêu là kiểm tra liệu model nhận đủ bằng chứng để quyết định từng cặp vị trí viện dẫn–candidate case và có thể dùng lại thông tin định danh an toàn hay không. Dừng sau kiểm local và bàn giao. Tài liệu này chưa giao chạy campaign.

| Trong phạm vi | Ngoài phạm vi |
|---|---|
| Dùng map M1, metadata và nguyên văn hiện có. Bổ sung hồ sơ định danh, cache, vị trí viện dẫn, bằng chứng hai phía, kiểm tra trước verdict | Viết lại M1, rebuild index, sửa snapshot, đổi model, chunk, retrieval, shortlist, reranker 0.6B, caps hoặc scoring |
| Kiểm tra từng cặp đã được đưa vào review. Giữ khóa và định dạng kết quả cũ ở biên tương thích | Review cạnh tranh, chọn bản gần trùng, mở thêm cặp ngoài tập review, đổi reducer, xây đồ thị viện dẫn hoặc tóm tắt toàn văn |
| Fixture, mock, test tích hợp và hướng dẫn CLI mẫu | Codex chọn tập chạy thật, tạo campaign, khóa pins, seal, gọi provider, deploy hoặc chạy inference |

Độc lập với [E1-Compact](CM4_E1_CODEX.md). Giữ nguyên thử nghiệm `compact-survey`. Dùng checkout thử nghiệm riêng từ commit đối chứng trên `main` khi triển khai, ghi SHA. Không ghép thay đổi Phase 1 của E1 vào phép đo này. Không resume run cũ bằng pins đã sửa.

## 2. Bằng chứng và điểm nối cần đọc trước khi sửa

Đọc `AGENTS.md`, [quy ước](../CASE_TERMINOLOGY.md) và CM4 hiện hành. Kiểm tra repo root, trạng thái Git và symbol tại commit đang dùng. Giữ thay đổi của người khác.

| Điểm nối | Đã có | Việc cần làm |
|---|---|---|
| [source/core.py](../../source/core.py) · `parse_source`, `extract_metadata` và [case_map](../../full_search/source_tools.py) | Unit, marker, byte span, quote cue, metadata header | Đọc dữ liệu có sẵn. Giữ mọi lần xuất hiện của cùng số đoạn |
| [engine.py](../../experiments/context_manager_v2/engine.py), [survey_policy.py](../../experiments/context_manager_v2/survey_policy.py), [model_view.py](../../experiments/context_manager_v2/model_view.py) | Survey, quản lý state và chiếu context cho model | Ghi nhận định danh và vị trí viện dẫn khi đọc. Kiểm sau bước rút gọn context |
| [passage_review.py](../../experiments/context_manager_v2/passage_review.py) · `compile_view`, `_identity_view`, `execute` | Mở passage, identity refs, kết luận trực tiếp và qua identity check | Tạo bằng chứng trước khi mở quyền kết luận. Kiểm lại khi nhận action |
| [citation_contract.py](../../experiments/context_manager_v2/citation_contract.py) · `hypothesis`, `validate`, `reduce` | Kiểm ref, role, scope, tổng hợp prediction | Liên kết bản ghi mới với hypothesis cũ. Bổ sung kiểm tra khi bật thử nghiệm, giữ nguyên `reduce` |

Ca chẩn đoán lịch sử thuộc `selected10-evidencefix-20261213/cases/0002-053591`. Request `cbdb2a5892199cf30db376ca6bc685f2e9ac8b80089c71d57604ec0c6d6d6914`. Đối chiếu `work/native/session/manifests/<request_id>.json` với `work/native/openrouter_requests/<request_id>/attempt.json` và `RESULT.json` trong thư mục ca. Candidate case chỉ được gửi các span nằm trong [0,1874), trong khi đoạn 23–24 nằm ở [9686,10137) và [10139,10851). Reason dài 240 ký tự không chứng minh nguyên nhân suy luận. Không mã hóa ID, offsets hoặc gold thành rule.

## 3. Mốc 1 · Contract, cờ thử nghiệm và lưu trữ

Đặt logic mới trong `pipeline_v2/experiments/context_manager_v2/`, test tại `tests/` của package. Chỉ nối thêm config, CLI, manifest và checkpoint hiện hành ở mức cần thiết. Không tạo controller thứ hai. Tên dưới đây là đề xuất cho API mới.

| Bản ghi | Nội dung tối thiểu | Phạm vi |
|---|---|---|
| `case_profile` | Case ID, source hash, revision, tên, tòa, thẩm phán, ngày quyết định, năm, neutral citation, reporter. Mỗi giá trị có trạng thái, phương pháp và refs | Một văn bản, dùng chung hai vai trò |
| `citation_target` | Hash query case, span của dấu viện dẫn, câu dẫn, quote, pinpoint có loại paragraph/page, footnote, metadata được dẫn, liên kết cha nếu biết | Một lần xuất hiện. ID ổn định theo nguồn và vị trí, lưu riêng liên kết tới need, search query và hypothesis cũ |
| `pair_evidence` | Target ID và revision, candidate case ID và hash, profile revisions nếu bật, từng phép kiểm, refs hai phía, trạng thái gửi, manifest/request ID | Trong run, theo cặp và revision. Không dùng verdict làm metadata |

Mọi ref lưu case ID, hash, khoảng byte gốc [start,end) và loại nguồn. Bản chuẩn hóa phục vụ so khớp phải truy ngược tới byte gốc. Kiểm nội dung bằng nguồn trước khi chấp nhận. Không dùng gold, prediction hoặc reason lịch sử làm đầu vào.

Hai cờ độc lập cho hồ sơ và bằng chứng. Cả hai tắt phải giữ nguyên payload, hành vi và khả năng đọc checkpoint cũ. Ghi chế độ bật vào cấu hình bất biến của run thử nghiệm. Chế độ chỉ bằng chứng lấy target từ survey hoặc anchor gốc, không phụ thuộc cache. Chế độ chỉ hồ sơ giữ nguyên đường kết luận cũ.

**Đạt mốc 1** khi fixture round-trip giữ nguyên hash, offsets, revision và phân biệt được hai viện dẫn lồng nhau trong cùng đoạn. Ref sai nguồn, vượt biên hoặc khác revision bị bác.

## 4. Mốc 2 · Tạo và dùng lại hồ sơ định danh

1. Dùng metadata M1 làm quan sát ban đầu. Trong các lượt survey đã có, cho model bổ sung trường từ văn bản thực nhận. Phân biệt ngày phán quyết với ngày hearing, ngày quyết định bị xem xét và năm của án được dẫn. Giữ năm độc lập khi thiếu ngày tháng.
2. Khi mở candidate case, tra cache trước. Nếu thiếu trường liên quan, tận dụng lượt đọc hiện có để bổ sung từ phần đầu, chữ ký, cuối án hoặc đoạn có căn cứ. Không bắt mọi candidate case trải qua một survey toàn văn. Chỉ đưa kết quả có nguồn từ chính văn bản vào hồ sơ chung.
3. Dùng `explicit`, `inferred`, `suppressed`, `unknown`, `conflicting`. Phân biệt chưa đọc với đã đọc nhưng chưa biết. Thông tin model suy luận vẫn là giả thuyết. Nếu các nguồn mâu thuẫn, giữ cả hai refs. Không đoán giá trị để điền đủ trường.
4. Dùng SQLite ngoài snapshot, đường dẫn cấu hình được. Khóa theo case ID, source hash, schema, phiên bản parser/extractor, model và prompt trích xuất. Dùng transaction và revision bất biến. Lưu refs nguồn bền vững, không lưu alias tạm của request. Tạo lại refs hợp lệ trong request mới. Ghi revision đã dùng vào checkpoint để resume không tự lấy bản mới hơn.
5. Cache trống, stale hoặc hỏng phải được phân biệt trong log. Với lượt mới, bỏ bản không hợp lệ và đọc lại trong ngân sách. Khi resume, dùng bản đã ghim hoặc dữ liệu đã lưu trong run. Nếu không thể tái tạo đúng thì báo lỗi có thể truy vết. Không ghi cache từ response chưa xác nhận. Không tự gửi lại request có outcome chưa rõ.

**Đạt mốc 2** khi mock chứng minh lần đọc lặp không gọi lại bước trích xuất cho trường đã đủ, đổi hash làm cache miss, ghi đồng thời không mất evidence, resume giữ nguyên revision. Reporter chỉ xuất hiện trong query case không được ghi vào hồ sơ candidate case.

## 5. Mốc 3 · Thu thập và kiểm tra bằng chứng trực tiếp

Khi bật bằng chứng, trích target trong lượt survey và liên kết với anchor có sẵn. Phân biệt citation ngoài, citation lồng và các dấu bị che riêng biệt. Không suy ra cùng danh tính chỉ vì cùng đoạn. Tận dụng công cụ đọc nguồn hiện có. Không thêm vòng tìm kiếm mới.

| Tín hiệu | Host cần làm trước khi kết luận |
|---|---|
| Có số đoạn | Lấy mọi unit có marker tương ứng, giữ câu dẫn, role, ngôn ngữ và vị trí. Phân biệt đoạn chính, trích lồng, chưa rõ. Không lấy bản cuối bằng cách ghi đè marker |
| Có số trang hoặc footnote | Nối dấu chú thích với nội dung cuối án. Giữ loại trang. Không chuyển trang 229 thành đoạn 229 |
| Có quote | Tìm trong toàn văn candidate case, ghi span khớp và phần khác biệt. Tách khớp tại pinpoint với khớp nơi khác. Giữ dấu suppression và ranh giới quote để kiểm chứng |
| Có viện dẫn lồng | Giữ câu dẫn của hai phía và quan hệ cha–con. Không mặc định đoạn tiếp theo cùng chủ thể khi M1 ghi `unknown` |
| Thiếu định danh, chỉ có diễn giải | Dùng passage đã có. Ghi giới hạn bằng chứng và cho phép bỏ ngỏ |

Mỗi phép kiểm có trạng thái `not_applicable`, `pending`, `found`, `not_found`, `ambiguous` hoặc `unavailable`. Chỉ ghi `not_found` sau khi kiểm đủ phạm vi cần thiết. Ghi riêng việc model đã nhận nội dung hoặc kết quả kiểm tra. Hash khớp hoặc ref tồn tại trong store chưa chứng minh model đã thấy nội dung.

**Quy tắc khóa verdict**

- Với positive và kết luận viện dẫn án khác, giữ các kiểm tra hiện có. Bổ sung điều kiện các phép kiểm áp dụng đã được xử lý và evidence cần thiết có trong payload cuối sau projection. Áp dụng cho cả hai đường gọi `conclude_candidate`, kiểm ở lúc tạo tool và lúc thực thi. Chặn action cũ hoặc giả mạo bằng kiểm tra revision và manifest.
- Nếu thiếu đoạn có thể lấy được, ưu tiên đưa nó vào lượt hợp lệ tiếp theo. Không lặp cùng một yêu cầu khi không có dữ liệu mới. Nếu không thể gửi đủ trong caps, ghi rõ lý do, cho phép `unresolved` theo contract hiện hành. Lỗi đọc nguồn hoặc hash không hợp lệ đi theo đường lỗi hiện hành.
- Không tự chọn hoặc loại theo năm, tên thẩm phán, độ dài quote, thiếu marker hay dấu trích án thứ ba. Bằng chứng mơ hồ không đủ cho verdict dứt khoát nếu chưa có căn cứ độc lập. Không tự coi `unresolved` là negative đã xác minh.

**Đạt mốc 3** khi test kiểm tra được nội dung ở payload cuối, cả hai đường kết luận đều bị chặn khi thiếu evidence bắt buộc và có đường thoát hữu hạn khi thiếu nguồn hợp lệ hoặc hết chỗ.

## 6. Mốc 4 · Kiểm thử và bàn giao

Main giao implementer phần code, tester phần fixture và test độc lập. Có thể dùng tester_advanced thay tester khi cần kiểm tra state/cache/resume. Main review diff và chạy lại test liên quan trên bản cuối. Dùng dữ liệu mẫu tối thiểu, không đưa toàn văn án hay cache vào Git.

| Ca mẫu lấy cảm hứng từ lịch sử | Điều phải chứng minh |
|---|---|
| `053591 → 030760` | Chỉ có header thì chưa được chọn hoặc loại. Payload hoàn chỉnh có cả đoạn 23 và 24, câu dẫn và citation lồng. Không bắt buộc mock trả positive |
| `053591 → 068793` | Marker 11–12 lặp trong bản song ngữ và quote. Không gán đoạn lồng thành nhận định chính chỉ vì khớp dài |
| `053591 → 034675 / 064698` | Phân biệt ngày query case, năm citation và ngày quyết định hành chính. Không áp đoạn 23–24 cho target 1, 7, 8 |
| `024310 → 064454` | Có nội dung footnote 1 và trang 229. Không tự xác nhận reporter của candidate case |
| `016438 → 033345` | Lời Board tại đoạn 9 tách khỏi các dấu viện dẫn tại đoạn 11. Không tự mở rộng tập cặp |
| Lỗi và hồi phục | Cache rỗng, stale, ghi cạnh tranh, resume, ref khác case, cắt payload, budget cạn, action cũ, retry và outcome chưa rõ |

Kiểm bốn tổ hợp cờ. Chạy các test mới và regression liên quan bằng Python của repo. Ví dụ nếu đặt tên test mới theo tiền tố `test_citation_review_`:

```powershell
./.venv/Scripts/python.exe -B -m unittest discover -s pipeline_v2/experiments/context_manager_v2/tests -t . -p "test_citation_review_*.py"
./.venv/Scripts/python.exe -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_citation_contract
git diff --check
```

Xác nhận số test thực chạy lớn hơn 0. Không dùng test mock để kết luận F1 tăng. Bàn giao commit, file, lệnh test thực tế, kết quả, cách bật/tắt qua CLI với placeholder, giới hạn và phần chưa kiểm. Cập nhật CM4 theo quy định repo. Codex dùng **0 request inference, 0 token inference, 0 chi phí provider** khi kiểm local.

## 7. Cách đánh giá sau bàn giao

AG phụ trách chọn dữ liệu và vận hành khi được giao theo [runbook](../CM4_AG_RUNBOOK.md) và [giám sát](../CM4_AG_MONITORING.md). Bốn chế độ gồm đối chứng, chỉ hồ sơ, chỉ bằng chứng và kết hợp. Để đo riêng review, dùng cùng danh sách cặp, target nguồn và shortlist đã đóng băng cho các chế độ. Nếu survey làm đổi đầu vào thì báo riêng kết quả đầu cuối, không gán chênh lệch đó cho review. Giữ cache từng chế độ tách biệt và đo riêng lần trống với lần tái sử dụng.

Đối chiếu toàn shortlist, tính TP giữ/mất, FP mới/đã loại, FN phục hồi, precision, recall, F1 và số unresolved. Đo tỷ lệ trường có nguồn đúng, tỷ lệ pinpoint thực nhận, số lần chặn verdict và cache hit. Báo request, token, latency, chi phí kể cả lỗi, retry và unknown. Chỉ mở gold sau khi cố định output. Gold toàn án không xác nhận từng vị trí viện dẫn. Tách tập chẩn đoán khỏi tập đánh giá độc lập.

**Dừng tại bàn giao kỹ thuật.** Chưa bật mặc định hoặc mở rộng sang review cạnh tranh và reducer. Nếu profile bổ sung chi phí mà không cải thiện so với chỉ bằng chứng, báo riêng để quyết định có giữ bước đó hay không.
