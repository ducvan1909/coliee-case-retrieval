# Synthetic mock receipts

Tất cả file ở đây là fixture CPU, mode mock, function ID MOCK_ONLY_NO_REMOTE_FUNCTION; không có request GPU/provider hoặc dữ liệu án thật.

- Bốn thư mục attempt chứa intent, submission và raw receipt lấy nguyên từ smoke measurement. Mỗi receipt bind logical ID/attempt/call ID riêng; mock scores/token counts chỉ để kiểm cơ chế.
- evaluation.json và ag_oracle.json: cùng ordered passages/query case/gold fixture; evaluator mới so với bốn hàm thuần trích từ AG script. Script AG không là dependency của harness.
- timeout_unknown.json: timeout sau mock submission, một attempt, một in-flight reservation; lần execute kế tiếp bị UNKNOWN barrier, không tạo attempt thứ hai.
- tests.txt: full26 test outcomes, gồm actual two-process lock và os._exit crash faults. Danh mục tại ../FAULT_TESTS.csv.
- ../VALIDATION.json: source code/measurement bindings và SHA-256 script oracle AG. Manifest thuộc HEAD base tại lúc kiểm; commit mới làm resume measurement cũ bị từ chối đúng thiết kế.

SQLite, inputs bổ sung và working state ở RESULTS/ bị Git ignore. Không dùng archive này làm checkpoint vận hành hoặc sửa manifest để resume. Tạo measurement fixture mới bằng ../make_fixture.py và ../validate_mock.py khi muốn lặp, luôn dùng directory mới.
