# Independent review — R2.7e.1

Tester_advanced kiểm source cuối độc lập, không sửa production code hoặc mở measurement thật. Full suite và hashes ghi tại INDEPENDENT_TESTS.txt / VALIDATION.json.

Canonical approved parent key được đặt trước cả proof và B; serialize inventory khác không tạo claim mới. Fixed registry root, child/config/source binding và fence chặn cấp lại quyền. Old proof verifier giữ nguyên. B không là proof chưa gửi.

Probe riêng đã PASS:

1. B fixture initialized; patch forecast chỉ trong bộ nhớ để remaining_reservations.requests=0, cấm MockTransport.submit. Execute ném Remaining-only budget exceeded, không intent hay submit. Pure validate_real_forecast chấp nhận exact plan và từ chối tăng riêng từng sáu counter.
2. MockTransport lưu receipt rồi TimeoutError, replacement giữ UNKNOWN. Archive original receipt synthetic có call riêng và score khác. Sửa input_tokens của archive tăng1 khiến status từ chối Late original archive lost, orphaned or changed. Đúng một mock replacement; RealTransport bị cấm. Late receipt không che lỗi replacement.
3. Review validate_adapter.py: chỉ bốn SHA và exact inventory identity synthetic được patch; legacy audit/source, SQLite/WAL, receipt/alias lineage không bị mock. 726 files/457MB được tính hash/size; parent giữ nguyên và extra file bị chặn. Không là kiểm capture B2 thật hoặc provider readiness.

Lệnh suite độc lập: E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -X utf8 -B -m unittest discover -s pipeline_v2/experiments/cm4_controlled_rerank/tests -v

Tái hiện allowance: create_fixture(f); config=configure(f); c.initialize(config,child); _,state,resolution=c.load_context(config); plan=c.forecast(state,resolution); plan.remaining_reservations.requests=0; patch c.forecast trả plan và MockTransport.submit ném AssertionError; c.execute phải từ chối trước fence/network. Các helper lấy từ report fixture.py và package continuation/transport; chỉ dùng thư mục temporary synthetic.
