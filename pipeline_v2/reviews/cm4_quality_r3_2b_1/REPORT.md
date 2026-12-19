# R3.2b.1 · Runner cách ly, nghiệm thu mock

Base `95c9141`, kế hoạch main `56235d5`. Module mới `pipeline_v2/experiments/cm4_r32_pilot/`; không sửa Engine, worker, full_case_v1, LOCKED_TEN hoặc production. Đã đọc và audit native flow trước khi chọn seam; xem [NATIVE_FLOW_AUDIT.md](NATIVE_FLOW_AUDIT.md).

Setup kiểm adapter chính thức a2 và selector v2, import nguyên prefix trước admission vào hai ledger SQLite độc lập mỗi scope. Survey, nguồn và recovery giữ nguyên, observation/context/sources riêng, prefix accounting theo ID chung một lần. Registry/OS writer lock, reservation, request binding và durable mock receipt chống gửi lại. Scope/variant/need/model/action/caps/quota được kiểm trước mock egress; UNKNOWN khóa toàn pilot. Chặn đổi manifest/source/observation/prefix, output trong nguồn, copied root và gửi sau conclude/STOP. Không nạp verdict hoặc receipt Review cũ.

Tester độc lập trên code cuối: **15/15 PASS**, 9.990s. Gồm lỗi từng ranh giới admission/transport/receipt/commit, process `os._exit` thật sau receipt, resume lặp không gửi, timeout UNKNOWN chặn phía kia, hai process cùng request chỉ tạo một attempt, cô lập state/hash và tamper guards. Mười mock sends được kiểm bằng **5 fixture roots riêng × 2 variants**; không gọi đó là một bundle năm production scopes khác nhau. Token/key là khai báo mock, không phải input native đã fit. Source và log SHA tại [VALIDATION.json](VALIDATION.json).

Main chạy rehearsal subprocess CLI **PASS cả hai provenance formats**, mỗi format hai phiên, kiểm setup/status/simulate/idempotence/resume/stop. [rehearsal.py](rehearsal.py) tái lập bằng `python -X utf8 -B -m pipeline_v2.reviews.cm4_quality_r3_2b_1.rehearsal`; dùng `.venv/Scripts/python.exe` của repo. Lệnh test và policy/action contract ở [AG_HANDOFF.md](AG_HANDOFF.md).

Không có native admission, actual read grant, post-fit visibility hay receipt provider thật trong checkpoint này. Custom mock publication chỉ được materialize vào host RAM, không giả native search queue. `runtime_ready=false`, `review_ready=false`, permission_grants rỗng. Không dùng runner mock vận hành pilot. Bảng [NATIVE_DIFF.md](NATIVE_DIFF.md) và [STATE_MACHINE.md](STATE_MACHINE.md) ghi rõ giới hạn, kể cả UNKNOWN chi phí prefix thiếu trường, reservation chưa giải quyết và phạm vi registry chỉ root đã khóa.

Codex không prepare/inference/retrieval/rerank hoặc sửa run thật. Bàn giao checkpoint riêng rồi tiếp tục ngay R3.2b.2 để nối native Review, fitting/permissions/receipt/accounting và CLI vận hành cho AG. Không cần chờ AG đối với phần code độc lập.
