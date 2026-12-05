# AG — kiểm bản sửa budget P3, chưa gọi provider

> **Cập nhật theo người dùng:** [đã chấp nhận giới hạn suy luận P2](MODEL_RISK_ACCEPTED.md). Không chờ semantic PASS hoặc xin lại P2-risk approval. Các bước local dưới đã hoàn tất; còn cấu hình run budget và fresh execution namespace để giao AG chạy provider. Chưa kiểm provider là mục tiêu của lần chạy thật đầu, không phải điều kiện đòi PASS trước đó. Hướng dẫn giữ paid dưới đây là checkpoint trước authorization này; không dùng nó để tự lặp thêm tests/repair P2.

Phạm vi hiện tại là sửa và kiểm local. Không dùng AG_RUN cũ để duyệt chạy 20 jobs; không chuyển confirmation sang true hay deploy/đổi model. P2 semantic vẫn chưa đạt và vòng sửa đã đóng.

## 1. Kiểm local trên namespace mới

```powershell
.venv/Scripts/python.exe -m unittest discover -s pipeline_v2/experiments/cm4_citation_p3/tests -v
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p3.cli inspect --run-dir cache/cm4-citation-p3-budgetfix-local-v2-20261127
```

Mong đợi hai prepared jobs, zero submitted/provider, execution-ready=false. Namespace 20-job cũ có infrastructure binding cũ, chỉ đọc archival; không sửa manifest/spec/result để tiếp tục. Hai solver snapshots giữ nguyên bytes.

## 2. Tái hiện vòng worker thật, response giả và mạng bị chặn

Ví dụ citation arm; ghi file output mới, không ghi đè receipt nghiệm thu đã lưu:

```powershell
.venv/Scripts/python.exe -I -B pipeline_v2/experiments/cm4_citation_p3/tests/worker_budget_scenarios.py --spec cache/cm4-citation-p3-runtime-preflight-20261127/jobs/39d494f4c9ec2b298667b66c05d0cd7e741df3223561440fcb8889c7c512ca88/spec.json --output cache/p3-budget-citation-recheck-NEW.json > cache/p3-budget-citation-recheck-NEW.log 2>&1
```

Baseline thay spec bằng `jobs/62b8ef3817b578c8262af366c76430ac5e92f401ac0e22b50beb263dd7a89730/spec.json` và tên output/log mới. Script đọc spec cũ, copy vào temp và override flags chỉ trong fixture, không sửa namespace đã seal. Không hydrate/gọi Modal/Qdrant; network bị cấm. Log chứa trace lớn, đọc receipt JSON để xem kết luận.

Mỗi arm phải đủ6rows. Request/action/input/total caps: đúng1scriptedcall/1action; total quá nhỏ:0call/0action. Pending resume:1call tổng/1action, không gửi lại. Finalbudget là partial; số token scripted vẫn dưới cap, chạy lại terminal không tăng request. Local PASS không thay thế actual provider, decoder hay semantic validation.

## 3. Bước paid vẫn giữ

Chưa prepare config được phê duyệt hoặc gọi inference trong phạm vi này. Không mặc định ngân sách mẫu đủ full pipeline, nhất là rerank: pool50case có thể tạo hơn50pairs, tới150–300 theo code trước dedup; reservation theo actual documents ×8.192. Không tự nâng cap hoặc cắt candidate universe.

Sau khi người dùng chốt riêng một bounded smoke1–2query và budget đủ cho controller/embedding/reranker cùng global envelope, mới prepare namespace mới bằng code hiện hành. Không chạy 10query/20jobs mặc định, không claim F1 hoặc mở lại P2 repair. Provider calls thực hiện bởi người dùng/AG theo phân công repo.
