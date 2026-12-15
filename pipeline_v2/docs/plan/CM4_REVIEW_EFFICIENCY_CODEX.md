# CM4 · Kiểm soát chi phí review trên compact-survey

**PLAN_ONLY · 15/12/2026** · [Bản ngắn](CM4_REVIEW_EFFICIENCY_OVERVIEW.md) · [Điểm vào](../CM4_CURRENT.md)

## 1. Phạm vi và điểm dừng

Khi được giao thực hiện kế hoạch này mà chưa chỉ rõ mốc, **chỉ làm M1**. M2 và M3 là hai thí nghiệm tiếp theo, cần giao riêng. Không sửa Phase 1 E1, search query, model, chunk, index, retrieval, reranker, shortlist, scoring, citation contract hoặc tiêu chí dừng. Không triển khai Case Profile, registry, mở cặp mới, gộp candidate case hoặc đổi quyết định semantic. [Kế hoạch Citation Review](CM4_CITATION_REVIEW_CODEX.md) nằm trên đường thử nghiệm riêng từ main.

Đọc AGENTS.md hiện hành, CM4_CURRENT.md và CASE_TERMINOLOGY.md. Kiểm tra `git worktree list`, `git rev-parse --show-toplevel`, nhánh, HEAD, trạng thái và đường dẫn import. Code tham chiếu là `compact-survey` tại `34dd508f153c151bedb45d2ccb39dc96bc509b4e`. Đọc commit thực tế trước khi sửa. Không sửa checkout đang vận hành hoặc chạy lại bằng pins cũ. Khi đã có lệnh triển khai, dùng worktree thử nghiệm cách ly từ base đã xác minh, giữ main và run đối chứng nguyên trạng. Không kéo thay đổi Citation Review vào phép đo.

Codex chỉ triển khai code và kiểm offline bằng fixture/mock. Không chọn tập chạy thật, prepare, chốt cấu hình, seal, migrate, resume run thật, inference hoặc deploy. Mỗi mốc có diff, test và kết quả riêng. Main ghi phạm vi và base, giao implementer sửa file chỉ định, tester viết test độc lập rồi kiểm code cuối. Có thể dùng tester_advanced thay tester cho kiểm tra state. Tối đa hai subagent. Ngoài danh sách file cho phép, chỉ đọc. Nếu cần vượt phạm vi, cung cấp bằng chứng và dừng phần đó.

## 2. Số liệu đối chiếu và giới hạn

Các thư mục audit AG ngày 15/12 là đầu vào local, chưa mặc định có trong Git. Dưới `pipeline_v2/reviews/` tại checkout main đọc `cm4_review_token_audit_20261215/REQUEST_LEDGER.csv`, `AUTOMATION_OPPORTUNITIES.md` cùng thư mục, `cm4_review_runtime_audit_20261215/PROFILE_RESULTS.json` và `cm4_review_semantic_audit_20261215/GOLD_PATH_DETAILS.json`. Ở worktree compact-survey đọc `cm4_phase2_audit_20261215/REPORT.md`. Đối chiếu `RESULT.json` và trace của `024310.txt` trong `compact-survey-e1-2cases-v2-20261214`, `053591.txt` trong `compact-survey-e1-053591-v4-20261215`. Đây là bằng chứng lịch sử, không phải danh sách chạy thật.

| Phạm vi E1 | Physical attempts | USD đã biết |
|---|---:|---:|
| Survey | 11 | 0,009764 |
| Search corpus, kể cả retry | 22 | 0,004285 |
| Mở candidate case, chuyển trang, đóng search query | 263 | 0,035690 |
| Đánh giá và kiểm tra định danh | 406 | 0,205835 |
| Dừng | 2 | 0,000343 |
| Tổng | 704 | 0,255916 |

Hai nhóm giữa của review gồm 263 + 406 = 669 attempts, 3.023.026 input và 52.513 output tokens. Phạm vi hẹp loại 39 lượt chuyển trang và 21 lượt đóng search query, còn 609 attempts. Đối soát request ID và attempt index, báo cả retry, lỗi, unknown và latency. Không cộng reserved vào phí đã biết. Không lấy mô phỏng làm ngưỡng PASS. Cả ba mốc đều phải có 0 provider/helper calls thật khi Codex kiểm.

Audit ngữ nghĩa ghi nhận 124/126 kết quả unresolved chưa gắn được target. Giữ nguyên quy tắc này khi giảm token. Phải tách việc có mặt trong danh sách án khỏi việc có passage thực sự được rerank. Ví dụ trong `GOLD_PATH_DETAILS.json`, đường của `053591.txt` tới `036378.txt` với search query ID `afbeae1c7e969c0199729c4ee44d8b2c66e7a5f35bbc1d19a5af5b98b8571465` có hạng 61 nhưng danh sách passage rỗng. Chưa đủ cơ sở quy mọi ca bỏ sót cho review.

## 3. M1 · Giảm chi phí kiểm ngân sách, giữ nguyên payload

**Được sửa** trong `pipeline_v2/experiments/` chỉ `context_manager_v2/runtime_snapshot.py`, `cm4_modal_runtime/controller_budget.py` và test mới `context_manager_v2/tests/test_review_budget_view.py`. Giữ phiên bản ledger, checkpoint, guard, cách ghi receipt, source hash và cách xử lý retry. Không đụng transport, logic tính giá hay `StateView.__getattr__` cho người dùng khác.

1. Đo trước sửa bằng fixture có lịch sử tăng dần, ví dụ 1, 50, 250, 535 requests cùng kích thước payload nhỏ/lớn. Tách riêng prepare có admission, reply, kiểm usage và thời gian ngoài các stage. Không gọi provider. Không tính toàn bộ khoảng trống trace là CPU.
2. Trong `_usage_reason`, truy cập `state.requests` qua StateView hiện sao chép sâu cả payload lịch sử để lấy giới hạn. Bổ sung accessor hẹp, đọc đúng generation và trả dữ liệu tách biệt, chỉ gồm các số cần so sánh theo request ID. Không trả tham chiếu mutable hoặc cache qua generation. Ưu tiên phép chiếu nhẹ trước khi xây index tăng dần. Giữ đường cũ cho loại state khác và làm đối chứng trong test.
3. Giữ nguyên thứ tự, loại lỗi và điều kiện kiểm tra cho hai chế độ provider/local, invalid receipt, unknown usage/latency, in-flight, active action, missing request, payload/output overage, tổng input/total, request/action cap, trường hợp bằng ngưỡng và vượt một đơn vị. Không bỏ lịch sử lỗi để tăng tốc.
4. Tester so sánh kết quả, exception, request ID, payload/schema hash, usage, số lần admission và checkpoint sau resume từ bản sao cách ly. Test view cũ sau commit, invalidation, mutation và replay. Mọi khác biệt chưa giải thích đều chặn nghiệm thu.
5. Chạy ít nhất ba lần cho mỗi kích thước trên cùng máy và cùng fixture. Báo median CPU, wall, peak memory, số lần sao chép payload đầy đủ trước/sau, cold và warm riêng. Đạt khi không còn copy toàn bộ payload qua đường kiểm ngân sách mới, kết quả kiểm tra khớp và chi phí ở mốc lớn giảm lặp lại được. Không suy từ microbenchmark ra % wall time live.

## 4. M2 · Sửa trạng thái evidence và giảm lặp trong một request

Chỉ khi được giao M2. Trong `context_manager_v2/` chỉ sửa `evidence_packet.py`, `action_contract.py`, `shared_query_source_context.py`, phần tạo payload của `passage_review.py` và test `tests/test_review_evidence_projection.py`. Chia hai thay đổi thành hai diff đo độc lập.

- **M2a.** Tái dựng 64 lượt release. 44 lượt có khoảng yêu cầu trong excerpts cùng request là tín hiệu cần kiểm chứng. Phân biệt prepared, thật sự hiển thị sau fitting, delivered đã ghi nhận và released. Kiểm tra `refresh` và `project`. Không đánh dấu delivered bền trước receipt. Chỉ mở lựa chọn kết luận khi toàn bộ bằng chứng bắt buộc thực sự khả dụng theo contract và hành động có thể xác minh lại lúc commit. Nếu cần đổi protocol, dừng và báo.
- **M2b.** Giữ nguyên dữ liệu writer đã đóng băng cho từng need. Chỉ giảm phần lặp ở bản trình bày cho model. Bảo toàn source hash, refs hợp lệ, vai trò, offsets, lead-in, antecedent và trích dẫn lồng. Không cắt cả batch về một câu, không bỏ schema hay metadata hàng loạt. Khi chưa chứng minh tương đương, giữ nguyên phần đó.
- Test đủ/thiếu một byte, UTF-8, trùng chữ khác nguồn, cùng span khác vai trò, overlap, payload bị cắt, stale receipt, retry và resume. Xác minh từng ref có thể resolve và chọn hợp lệ sau projection. Đo bằng tokenizer thật, báo request có thay đổi schema/tools và chi phí bổ sung nếu phải đọc lại. Không suy diễn tương đương semantic từ hash hay replay.

## 5. M3 · Giảm lượt điều hướng an toàn

Chỉ khi được giao M3. Giới hạn trong `context_manager_v2/engine.py`, `passage_review.py`, `query_review.py`, test `tests/test_review_navigation.py`. Dùng cơ chế action bền hiện có. Không tạo receipt model giả. Nếu chưa có cách commit host action an toàn, chỉ bàn giao kết quả kiểm tra điều kiện, không tự đổi ledger.

- Tự mở khi chỉ còn đúng một candidate case hợp lệ trên toàn search query và không có quyết định khác cần model. Chỉ chuyển trang nếu là đường duy nhất đến công việc còn lại. Chỉ tự đóng search query khi không pending, không còn evidence request và không cần lý do ngữ nghĩa. Giữ đường cũ cho lựa chọn mơ hồ.
- Không coi 203 lượt mở đều tự động hóa được. Chỉ 21/203 lượt mở còn một candidate case chờ trên toàn search query. Có 15/203 lần model chọn khác mục đầu trang. Không thay thứ tự với nhiều lựa chọn. Không tự release chỉ vì còn một option. Không tự suy verdict.
- So sánh chuỗi cặp canonical, pending, evidence bindings, target, verdict, guard và trạng thái terminal với fixture cũ. Không bỏ hoặc kết luận trùng cặp qua crash/resume. Không tạo vòng lặp khi không có tiến triển. Báo số lượt thực sự đủ điều kiện và số lượt còn phải gọi model.

## 6. Hồi quy và bàn giao từng mốc

Giữ các tình huống `053591.txt` với `030760.txt` (nguồn 2008 chứa viện dẫn 2007), `086229.txt` (trùng đoạn trích chưa xác nhận cùng án), `045501.txt` (đọc và release lặp), `024310.txt` với `064454.txt` (vào shortlist nhưng bỏ sót). Không đưa gold vào prompt. Không dùng số lần candidate case lặp làm số review có thể bỏ. Giữ điều kiện target rõ và evidence định danh trước verdict xác định.

Main lưu kết quả nhỏ trong `pipeline_v2/reviews/cm4_review_efficiency_<moc>/` và cập nhật trạng thái nhánh triển khai. Artifact lớn ở cache thử riêng. Chạy test mới, regression liên quan và kiểm diff. Nêu lệnh thực chạy, commit/push thực tế, hạn chế và cách dùng CLI kế thừa với placeholder. Không push main trong đợt triển khai. AG phụ trách mọi thao tác vận hành theo [runbook](../CM4_AG_RUNBOOK.md) và [giám sát](../CM4_AG_MONITORING.md). Dừng sau mốc đã giao.

**Chưa đưa vào phạm vi** batch review, cache profile xuyên query case hay thay đổi cách chọn citation target. Trước khi chọn batching cần benchmark payload thật 1/2/3/4 candidate case cùng target, so chi phí đọc sâu, overflow, repair và kiểm tra nhầm refs. Trước khi chọn cache cần đo chi phí tạo profile, hit rate cold/warm và tính độc lập dữ liệu. Những câu hỏi này không chặn M1.
