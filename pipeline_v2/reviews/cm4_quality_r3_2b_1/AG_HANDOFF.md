# R3.2b.1 · CLI mô phỏng cho AG

Chỉ MOCK_ONLY; không prepare hoặc execute inference thật bằng CLI này. Không dùng mock status hay custom publication làm READY. Native runner và CLI vận hành được bàn giao riêng R3.2b.2. Đọc [flow audit](NATIVE_FLOW_AUDIT.md), [state machine](STATE_MACHINE.md) và [chênh lệch native](NATIVE_DIFF.md).

```powershell
$python = "<repo-venv>/Scripts/python.exe"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pilot setup-mock --manifest "<verified-adapter.json>" --state-manifest "<selector-v2.json>" --policy "<mock-policy.json>" --root "<new-mock-root>"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pilot status --root "<mock-root>"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pilot simulate --root "<mock-root>" --session-id "<manifest-session-id>" --action "<mock-action.json>"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pilot resume --root "<mock-root>"
& $python -X utf8 -B -m pipeline_v2.experiments.cm4_r32_pilot stop --root "<mock-root>"
```

Policy exact fields: profile='MOCK_ONLY', model string, max_requests positive integer, input_token_cap/output_token_cap positive integers. Action exact fields: scope (run_id/query_case_id/search_query_id/need_id), variant BASELINE hoặc CONTEXT, need_id, model, action, args object, input_tokens/output_tokens nonnegative integers within caps, request_key nonempty string. Đọc sessions trong MANIFEST để lấy ID; không suy ID từ tên query case.

`--fault` chỉ fixture: before_admission, after_admission, before_transport, after_transport, after_receipt, before_commit, after_commit. Không dùng fault trên artifact vận hành. Status liệt kê attempt/reservation/receipt và shared prefix accounting; không chỉ nhìn exit0. Khi UNKNOWN, giữ nguyên root/DB/receipt/log; không xóa registry, đổi request_key hoặc tạo root mới để gửi lại. Stop không được xóa để resume trái phép.

Mock setup cho phép một đến năm scope synthetic để kiểm từng phần; hằng allowlist production trong code chưa được dùng làm quyền vận hành của profile mock. Chỉ R3.2b.2 mới được xét đúng đủ năm tuple đã duyệt và native model/rights/fit. Không được chuyển profile bằng sửa MANIFEST/registry.

```powershell
& $python -X utf8 -B -m unittest discover -s pipeline_v2/experiments/cm4_r32_pilot/tests -t . -v
```

Toàn bộ kiểm Codex là fixture/mock. AG giữ riêng các kết quả 51 nhóm/5 prefix thật ở checkpoint a2; không dùng output bypass. Không đổi production/full_case_v1/LOCKED_TEN hoặc tích hợp advisory.
