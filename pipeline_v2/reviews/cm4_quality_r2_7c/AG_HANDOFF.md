# R2.7c — bàn giao AG

R2.7c chỉ xây nền và kiểm local bằng fixture/mock. Chưa có authorization chạy GPU, Modal, provider, reranker thật, retrieval mới, prepare campaign, deploy hoặc resume run thật. B0 và production giữ nguyên. Dừng sau R2.7c.

Đọc [REPORT](REPORT.md), [CLI/schema](CLI_CONTRACT.md), [state machine](STATE_MACHINE.md), [accounting](COST_ACCOUNTING.md) và [reuse audit](REUSE_MAP.md). Công cụ ở `pipeline_v2.experiments.cm4_controlled_rerank`; BASELINE + PROPOSITION, CONTEXT tùy chọn tắt mặc định, ATTRIBUTION không là arm độc lập.

## Kiểm local có thể lặp

```powershell
& '<REPO>/.venv/Scripts/python.exe' -B -m unittest discover -s pipeline_v2/experiments/cm4_controlled_rerank/tests -v
& '<REPO>/.venv/Scripts/python.exe' -B pipeline_v2/reviews/cm4_quality_r2_7c/make_fixture.py --output-dir '<FRESH_SYNTHETIC_FIXTURE_DIR>'
& '<REPO>/.venv/Scripts/python.exe' -B -m pipeline_v2.experiments.cm4_controlled_rerank dry-run --bundle '<FRESH_SYNTHETIC_FIXTURE_DIR>/bundle.json'
```

Execute/collect/evaluate/resume mock theo CLI_CONTRACT; luôn dùng thư mục measurement riêng. Giá trị token256 và budget trong fixture là số giả để kiểm mechanics; không dùng làm allowance hoặc bằng chứng token thật.

## Điều kiện còn thiếu trước một đợt đo được giao riêng

AG cần authorization vận hành riêng và tự chọn query case/cohort/budget. Không kế thừa ngân sách STOP_RULES hoặc function ID/model4B/8B từ helper cũ. Xác minh original preparation + admission và nguồn trước rerank; giữ ordered mapping, 13 historical helper mappings UNKNOWN không được tự nâng thành VERIFIED. Import có thể chứng minh mapping mới riêng nếu đủ artifact gốc; thiếu proof chặn toàn import.

Cần exact local tokenizer snapshot0.6B revision e61197ed45024b0ed8a2d74b80b4d909f1255473; không có asset thì không execute thật. Xác minh function ID và khả năng worker thực tế; adapter giữ model/revision/batch8/cap8192, không sửa worker. Dtype/padding/protocol là pin host; receipt hiện hành không attestate đầy đủ môi trường backend. Finite hard cost/time bound không hỗ trợ bị từ chối; null+ack không là giới hạn chi phí.

Không dùng lại historical score tự động. Muốn cache trong phép đo phải bật reuse_identical rõ, chỉ cùng input/mapping/scorer/token và receipt thành công. IDENTICAL không phải cải thiện độc lập.

## Dừng và đối soát

UNKNOWN giữ reservation/in-flight và chặn mọi gửi tiếp. Giữ nguyên journal, intent, submission/call ID, raw receipt/server receipt và collection journals. Collect từ call ID đã lưu, tuyệt đối không submit lại để tìm kết quả. Thiếu proof hoặc orphan/corruption/drift thì dừng, bàn giao evidence cho Codex; không xóa DB/manifest hay chỉnh pins để chạy lại.

Không có exactly-once từ backend. Khóa chỉ bảo vệ cùng measurement directory trên local filesystem; copy sang directory khác hoặc rollback toàn bộ journal cần đối soát ngoài công cụ. Crash trước lưu call ID có thể không collect được; giữ UNKNOWN. Mất tokenizer không ngăn đọc status/collect receipt, nhưng resume execute thật vẫn phải xác minh lại token. Các nhánh adapter thật chưa được kiểm live.

Chỉ evaluator đọc gold sau result snapshot; giữ Production/E1/partial riêng và partial censored. Báo mất gold từng query case kể cả tổng tăng; không dùng F1 hoặc savings live từ fixture.


Real bundle phải giữ original_preparation_binding/admission_sha256 hợp lệ và new_mapping_status=VERIFIED_PRE_SEND từ importer; thiếu linkage bị chặn trước tokenizer/client. Đây là provenance trên artifact operator tin cậy, không là chữ ký chống giả mạo.
