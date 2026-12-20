# R3.2b.3a · CLI offline và điểm dừng

Kết quả hiện hành: **BLOCKED_MISSING_MANDATORY_GUARD cả ba runtime**. Chưa có 3b controller/worker, không có CLI prepare hoặc execute pilot trong checkpoint này. Không dùng báo cáo pin MATCH để xin/đặt READY. Đọc REPORT.md và SUMMARY.json.

```powershell
$python = "<repo-venv>/Scripts/python.exe"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_runtime_compat --repo "<compat-checkout>" --metadata-root "<metadata-repo>" --audit "<metadata-repo>/pipeline_v2/reviews/cm4_r32b2_ag_verification_20261220/CODE_PIN_AUDIT.json" --output "<new-offline-output>/matrix.json"
```

Output phải là file mới ngoài artifact nguồn, không ghi vào campaign/PLAN/ledger cũ. CLI exit 2 là kết quả gate BLOCKED đã dự kiến, không phải test harness lỗi; đọc runtime_results/probe/behavioral_probes. Test harness vẫn phải PASS khi assertion phát hiện guard thiếu. Không truyền guard-requirements tùy ý để làm PASS: binding/string/hash tự khai không chứng minh hành vi. Bản công cụ này không cấp compatibility PASS khi còn guard thiếu/chưa kiểm.

Runtime cố định trong tool: 638ebda3692a0a97057db63a38004526883d7a71; a250c887cd636630c6b33bcf67c2e17d1c06d528; fcd2e0ffeab91742978bb5a20b3db72934b0a77c. Bảng query case theo đúng kế hoạch main e60e81a. Chỉ đọc metadata code/settings/options của năm plan do audit chỉ định; không đọc raw ledger, corpus hoặc B2 scores. Không copy credential sang subprocess.

Tool đọc blob nguyên byte, materialize source/config tạm và import trong process `-I` mới cho từng runtime. Snapshot tạm không phải worktree vận hành; output ghi actual path+hash lúc kiểm và Git revision/relative paths để dựng lại. Import helper ngoài code pins được ghi rõ expected commit source hash; đây không phải quyền tự thêm pin hoặc sửa manifest.

Để kiểm checkout đã có, API `core.validate_root(root, plan_code_mapping)` trả từng path/hash và matched/missing/mismatched; caller phải chặn nếu không khớp đủ, kiểm riêng assets root và executing root. Đây là fast-check trước dựng pool; nếu sau này phát triển runner phải lặp lại ở preflight/execute. Không có tùy chọn bỏ verify_runtime_code. Không tạo checkout/worktree mới từ tool này; không trỏ assets về code cũ nhưng import từ process đã tải code khác.

Lệnh test độc lập (metadata integration test skip khi không cung cấp metadata; không tính skip thành PASS):

```powershell
$env:CM4_R32_METADATA_ROOT = "<metadata-repo>"
& $python -X utf8 -B -m unittest pipeline_v2.experiments.cm4_r32_runtime_compat.tests.test_exact_pins pipeline_v2.experiments.cm4_r32_runtime_compat.tests.test_historical_matrix -v
```

Nguyên nhân cụ thể: 4 canonical excerpts, 0 wire excerpts, receipt success rồi 4 ref mới trong delivered trên cả ba runtime. Chỉ là synthetic fault injection, không kết luận lỗi đã xảy ra trên run thật. Không tự vá frozen Engine/action_contract, không đổi runtime hoặc prepare một phần. Chờ quyết định kỹ thuật tiếp theo dựa evidence; không mở rộng scope/inference. R3.2b.3b chưa triển khai vì điều kiện "cả ba đạt" không thỏa.
