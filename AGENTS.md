# Luồng điều phối Codex

## Nguyên tắc đánh giá

Hãy đánh giá vấn đề độc lập. Không mặc định quan điểm hoặc lựa chọn ban đầu của người dùng là đúng. Xác định giả định, tìm điểm thiếu bằng chứng và cách giải thích khác; khi có phương án tốt hơn, so sánh cụ thể. Nếu không đồng ý, nói rõ lý do.

## Vai trò

- Main: GPT-6.1 Sol, effort medium. Chat điều phối hiện tại chịu trách nhiệm kế hoạch, kiến trúc, giao việc và nghiệm thu cuối.
- `implementer`: GPT-6.1 Sol, medium; triển khai và sửa code theo phạm vi Main giao.
- `tester`: GPT-6 Luna, high; thiết kế và chạy kiểm thử độc lập.
- `tester_advanced`: GPT-6.1 Sol, medium; review chuyên sâu khi logic, thuật toán, trạng thái, retrieval hoặc bảo mật vượt kiểm thử thông thường. Dùng thay tester khi phù hợp.

## Quy trình

1. Main đọc yêu cầu, code và artifact thật; xác định phạm vi cùng tiêu chí đạt có thể kiểm tra.
2. Với công việc triển khai đáng kể, giao `implementer` code và `tester` kiểm thử. Việc nhỏ có thể do Main làm trực tiếp.
3. Chỉ chạy song song phần độc lập. Giao rõ file được sửa; không để hai agent sửa cùng file. Tester có thể lập tình huống trước, nhưng phải kiểm tra bản code cuối sau triển khai.
4. Tester báo lỗi có evidence và lệnh tái hiện. Main quyết định, giao implementer sửa rồi kiểm tra lại phần bị ảnh hưởng.
5. Chốt khi đạt tiêu chí hoặc báo rõ blocker. Không lặp vô hạn vì giới hạn ngoài như provider, GPU, quota hoặc dữ liệu đánh giá thiếu.
6. Báo ngắn gọn file thay đổi, kiểm tra đã thực thi, kết quả và hạn chế.

## Điều phối

- Từ 23/12/2026, khi lập kế hoạch hoặc viết prompt, giao **AG (Antigravity) chạy audit** và **Codex làm code**. Áp dụng cả offline. Phân công này thay các chỉ dẫn cũ giao Codex chạy audit, trừ khi người dùng giao khác.
- AG đọc code và artifact, chạy công cụ sẵn có để audit, profiling, benchmark độc lập, đối soát và báo cáo bằng chứng. Nếu thiếu công cụ, AG gửi Codex đầu vào, phép đo cần có và cách tái hiện. AG không tự viết hoặc sửa script, test, instrumentation hay runtime.
- Codex viết và sửa code, kể cả công cụ audit, bổ sung test, kiểm local bằng fixture/mock và bàn giao commit, CLI cùng giới hạn cho AG chạy. Giữ review code và kiểm thử độc lập của tester trong quy trình triển khai. Main tổng hợp bằng chứng và nghiệm thu.
- Nếu nhiệm vụ gồm cả hai phần, tách rõ đầu ra và thứ tự bàn giao. AG có thể phân tích dữ liệu sẵn có song song với Codex khi không ảnh hưởng phép đo. Quyền audit không cấp thêm quyền vận hành.

- Tối đa hai subagent đang mở, không tính Main; đóng agent đã xong trước khi thay bằng vai trò khác.
- Dùng subagent của chat này cho nhiệm vụ con. Không tự tạo chat riêng hoặc gửi sang chat khác nếu người dùng chưa yêu cầu.
- Không dùng model thay thế âm thầm nếu model được chỉ định không khả dụng; báo Main để quyết định.
- Mỗi lần giao việc phải nêu tài liệu đầu vào, file/scope được phép sửa, đầu ra và tiêu chí nghiệm thu.
- Dùng báo cáo/checkpoint ngắn khi mất kết nối; resume từ artifact hợp lệ, không chạy lại công việc đã xác minh.

## Quy ước dự án

- Thuật ngữ bắt buộc: **query case** là án đầu vào cần tìm các án được viện dẫn hoặc sử dụng; **candidate case** là án ứng viên đang được truy hồi hoặc đối chiếu. Dùng hai tên này trong trao đổi, prompt, mô tả tool, thông báo, tài liệu và code mới; không dùng tên vai trò bằng chữ cái thay thế. Phân biệt `query case` (toàn bộ án đầu vào) với `search query` / `retrieval_query` (chuỗi tìm kiếm).
- Các khóa protocol/checkpoint lịch sử như `a_refs`, `b_refs`, `cites_B` và giá trị side cũ chỉ được giữ tại phần tương thích kỹ thuật để đọc/ghi đúng contract; chúng không phải tên gọi vai trò trong lời giải thích. Không đổi nguyên văn án, ID nguồn, hash, offsets, snapshot đã seal hay nhãn nhánh thí nghiệm A/B. Xem [quy ước và phạm vi tương thích](pipeline_v2/docs/CASE_TERMINOLOGY.md).
- Repo triển khai là checkout chứa file này. Kiểm tra `git rev-parse --show-toplevel` và đọc [CM4 hiện hành](pipeline_v2/docs/CM4_CURRENT.md) trước khi sửa. Khi chuyển máy, đọc thêm mục phục hồi môi trường và tài sản trong [CODEX_HANDOFF.md](CODEX_HANDOFF.md).
- Pipeline hiện hành nằm trong `pipeline_v2/`, kế hoạch ở `pipeline_v2/docs/plan/`, điểm vào trạng thái hiện hành ở `pipeline_v2/docs/CM4_CURRENT.md`, tiến độ theo mốc ở `pipeline_v2/docs/PROGRESS.md`. Giữ phạm vi mốc được giao, không tự mở sang mốc tiếp theo hoặc đổi model/chunk/reranker.
- Giữ nguồn, hash, offsets và provenance. Không sửa snapshot đã seal hay báo cáo lịch sử để làm kết quả mới trông tốt hơn.
- Protocol/schema/offset PASS không chứng minh liên kết viện dẫn đúng ngữ nghĩa hoặc chất lượng COLIEE. Nhãn suy luận từ model phải phân biệt với gold chuẩn.
- Báo token/request/latency cả run lỗi và retry. Không coi dừng sớm hoặc thiếu evidence là tiết kiệm.
- Dùng `.venv/Scripts/python.exe` cho kiểm tra local. Chỉ chạy test phù hợp thay đổi.
- Phân công từ 14/12/2026: Codex chỉ chuẩn bị/sửa code nền, phần chức năng cơ bản dùng chung, kiểm local bằng fixture/mock và bàn giao cách dùng CLI cùng giới hạn kỹ thuật. Kiểm local và đọc Qdrant local được thực hiện trong phạm vi đã giao. Codex không tự chọn tập query case chạy thật, tạo/prepare campaign thật, khóa cấu hình/pins, seal manifest/READY, migrate/resume run thật hoặc gọi inference/deploy, kể cả khi bước chuẩn bị không gọi provider. Các việc vận hành này thuộc AG (Antigravity). Khi người dùng giao khác, ghi rõ authorization mới.
- Không in/lưu credential vào báo cáo hay commit; `.env` chỉ dùng local.

## Điều hướng code và bằng chứng

- Tìm bằng `rg -n <pattern> <package>` trong package liên quan trước, mở rộng sang toàn bộ tracked source khi lần dependency hoặc nơi gọi. Các thư mục tên cũ như `context_manager_v1`, `uncapped_probe` và `compatibility` vẫn có thể tham gia runtime hiện hành.
- Đọc code theo symbol và khoảng dòng trên checkout đang mở. Lọc JSON/ledger tại máy trước khi đưa vào hội thoại, giữ nguyên request/call IDs và đường artifact để đối chiếu. Theo liên kết lịch sử tới đúng mục cần đọc.
- Khi đổi run, bước tiếp theo hoặc có bằng chứng nghiệm thu mới, cập nhật `CM4_CURRENT.md` cùng đợt bàn giao. Ghi thời điểm kiểm và phân biệt trạng thái runtime với kết quả rehearsal.

## Bàn giao vận hành cho AG và lưu thay đổi

- Codex đọc hướng dẫn, định hướng, code và artifact liên quan để triển khai đúng phạm vi; bàn giao commit, kiểm local đã thực thi, cách dùng CLI/lệnh mẫu có placeholder và hạn chế còn lại. Không cần chờ có tập query case, campaign hoặc pins vận hành để hoàn tất phần code. Ưu tiên phần hiện hành trong handoff/runbook; không sao chép lệnh lịch sử đã bị thay thế.
- AG đọc [CM4 hiện hành](pipeline_v2/docs/CM4_CURRENT.md), đối chiếu [runbook](pipeline_v2/docs/CM4_AG_RUNBOOK.md), chọn query case theo mục tiêu và phạm vi người dùng giao; xác định campaign mới hay continuation, kiểm commit/tài sản/trạng thái/in-flight, chốt cấu hình và khóa pins, chạy prepare/preflight/verify rồi seal theo CLI. AG ghi lệnh chạy cụ thể, đường log/trace/ledger/checkpoint, guard mode/ngưỡng, giới hạn request/token/cost và cách pause/stop vào gói vận hành trước execute. AG không tự đổi model/chunk/reranker hoặc vượt ngân sách/phạm vi đã được giao; thiếu authorization thì hỏi người dùng, thiếu chức năng hay gặp lỗi code thì trả evidence cho Codex.
- AG chịu toàn bộ phần chạy và giám sát, gồm deploy, inference, migrate/resume và đánh giá kết quả theo phạm vi được giao. Luôn theo [quy trình giám sát AG](pipeline_v2/docs/CM4_AG_MONITORING.md), kiểm tiến triển evidence/trạng thái trên canonical need–candidate case thay vì chỉ nhìn action success hoặc alias. AG dừng khi lỗi, outcome unknown, nguy cơ gửi trùng hoặc lặp vô nghĩa đã xác nhận theo ngưỡng vận hành; không để retry/cooldown kéo dài vô hạn. Không chờ terminal mới đọc log.
- Khi dừng, AG giữ nguyên artifact và báo nguyên nhân, thời điểm, query case/candidate case, phase, request/call IDs, checkpoint cuối, evidence lặp/lỗi, trạng thái request/helper còn in-flight và usage/cost gồm lỗi/retry/unknown. AG không tự sửa code, đổi model/caps, reset state hoặc chạy lại sau lỗi/lặp; bàn giao Codex điều tra, sửa và đưa hướng dẫn tiếp.
- Không sửa code đã pin rồi chạy/resume campaign cũ bằng pins đã chỉnh. Nếu cần đổi runtime, Codex sửa code và cơ chế tương thích/migration cần thiết, kiểm bằng fixture hoặc bản sao thử nghiệm cách ly. AG lập và thực hiện campaign mới/continuation bằng cơ chế đã kiểm, giữ provenance, query case đã chạy và toàn bộ usage/cost; không fresh lại các query case đã có inference chỉ để áp bản sửa. AG không vá code hoặc seal/pins bằng tay để vượt gate.
- Sau mỗi đợt thay đổi phù hợp, Codex kiểm phần bị ảnh hưởng, review diff rồi commit và push lên remote đang dùng theo phân công của người dùng. Chỉ stage file thuộc phạm vi công việc; giữ credential, cache, checkpoint và dữ liệu lớn ngoài Git. Không force-push hoặc ghi đè thay đổi của người khác. Báo commit/push thực tế và blocker nếu chưa push được; không chỉ hứa push.

## Hiệu lực cấu hình

`.codex/config.toml` đặt mặc định Main và giới hạn subagent. `.codex/agents/*.toml` định nghĩa agent chuyên trách. Runtime override và lựa chọn model/effort của chat có thể ưu tiên hơn mặc định repo. Main không được khẳng định model chat đã đổi nếu chưa có evidence runtime.
