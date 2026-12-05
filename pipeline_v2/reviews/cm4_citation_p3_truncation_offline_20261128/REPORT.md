# Tái tạo offline riêng request68 — 28/11/2026

Phạm vi: exact failed payload/schema và cơ chế host nhận output bị cắt. Không sửa production, không gọi model/provider, không resume run `cache/p3c3`. Không dựng lại nội dung model đã sinh bằng suy đoán.

## Những điều xác minh được từ dữ liệu thật

Request `19a853372f2f7627e34469b876cf0ef7fbea66b06e2d281fcc171e84e15b5cee`, B `047054.txt`, profile candidate_review. Input6.717/output1.024, finish_reason=length, modal_incomplete_generation. Admission output cap, payload cap và frozen prompt spec đều1.024. Receipt giữ usage nhưng raw_model_reply/action/schema_validation null; không action_started.

Exact fixture: [failed_request.json](../cm4_citation_p3_actual_20261128/failed_request.json), SHA256 `7fe6bddff9051e49fe7f4ef3603e8f4f7c92d65826b6cb9184af25945a967413`. Payload SHA256 `d9975e98976c4ceff7d5eb5be12381601c76d4bb3413c6304fcbb8d523342bb7`, schema fingerprint `caf26ac1751e923b8c6d9ba0fc3c76d149cfd161562ffc466219c53e544a6ee5`.

Frozen provider context12.288/output1.024; input+output reserve7.741, còn4.547 context tokens. Không có bằng chứng input context overflow. Current transport source bằng frozen source; nhánh `_model_reply` kiểm finish_reason trước khi đọc text và raise nếu khác stop. [source_checks.json](source_checks.json) giữ hash, context limits và local log scan.

67 output JSON nhận hoàn chỉnh hợp schema dùng45–440 tokens, gồm64success và3malformed về nội dung surveybatch. Riêng5candidate_review hoàn chỉnh dùng154/159/122/179/197 tokens. Schema không bắt output phải dài1.024 tokens.

Schema vẫn cho phép output dài không giới hạn: `release_requests[].request_key`, chuỗi trong `retain_evidence.*[]`, và integer paragraph_number/occurrence không có maximum. Đây là khả năng của schema, **không phải bằng chứng lượt68 đã dùng các trường đó**. Một mẫu JSON hợp schema cũng chưa chắc host chấp nhận refs hoặc action tương ứng.

Reviewer kiểm riêng một phản ví dụ cơ học: read_case_passages với paragraph_number bằng10**4000 hợp exact schema, tokenizer đếm4.015tokens; đây là số thử nghiệm, không có đoạn án giả, không phải paragraph thực hay action host đã chấp nhận. Control return_to_candidates ngắn trong reproduce chỉ26tokens. Hai đối chứng cho thấy schema không ép dài nhưng cũng không bảo đảm nằm trong cap1.024.

## Giới hạn tái tạo

Không có raw text lượt68 trong receipt hoặc các dòng worker/trace liên quan request/call được scan. Local .venv không có vLLM/xgrammar/torch/transformers; frozen snapshot không chứa model weights. Vì vậy bài offline không chạy decoder Qwen, không tái tạo chính xác chuỗi1.024tokens, không xác định model lặp/reasoning/schema branch nào gây dài. Synthetic response bodies chỉ dùng kiểm cơ chế host, không dùng làm evidence án hay thay quyết định thật.

## Kết quả thực thi

Script [reproduce.py](reproduce.py), kết quả [reproduction.json](reproduction.json): **8 tình huống transport/parse/schema PASS** trên implementation import từ frozen snapshot, exact prompt/tokenizer count6.717. Socket/provider factory bị chặn;0provider calls.

| Đối chứng tổng hợp | Kết quả |
|---|---|
| length +3 mẫu text chưa hoàn chỉnh với độ dài khác nhau | modal_incomplete_generation, không trả action |
| length +JSON đầy đủ và hợp schema | Vẫn modal_incomplete_generation; không parse/dispatch |
| stop +JSON đầy đủ/hợp schema | Transport trả reply, parse/schema PASS; probe không dispatch |
| stop +JSON bị cắt | Transport trả reply, parse báo lỗi |
| stop +JSON dùng action ngoài schema | Transport trả reply, schema báo lỗi |
| Usage báo1.025 trong khi cap1.024 | modal_invalid_output_usage trước kiểm finish_reason |

Text thử nghiệm là synthetic và được đếm token riêng. Với các ca length, số1.024 output/6.717input/providerlatency được dùng lại từ metadata thật để đi đúng nhánh; **không có khẳng định text synthetic đó đã sinh1.024tokens**. Usage vẫn nằm trong exception/receipt transport, không bị coi là0 chỉ vì lỗi.

Probe gọi transport/parser/validator, không phải full Engine dispatch integration. `dispatch_performed=false` là thiết kế probe; bằng chứng lượt68 thật không dispatch đến từ actual sealed ledger và audit trước. Không retry/resume historical run. Main đối chiếu434file hashes trongcache/p3c3 giữ nguyên; reviewer độc lập chạy child dưới-I/-B và xác nhận8caPASS.

Đã thử mở rộng bằng bootstrap Engine.__new__ trên copied ledger prefix, nhưng fixture thiếu thuộc tính transport/has_baseline và gặp cleanup SQLite; phần này **không PASS**, không phải lỗi production. Các tiến trình thử đã kết thúc. Lệnh mặc định chỉ chạy8ca transport/schema và ghi native_prefix_replay=not_run_scope_limited; không dùng cờ thử nghiệm --native-prefix để suy ra integration acceptance. Logs kết quả mặc định cuối là reproduction.stdout.log/reproduction.stderr.log, khác logs reproduce.* của các thử bootstrap trước.

Chạy lại một lệnh, không cần Modal/Qdrant:

```powershell
.venv/Scripts/python.exe -X utf8 pipeline_v2/reviews/cm4_citation_p3_truncation_offline_20261128/reproduce.py
```

**Chốt:** tái tạo được chính xác cơ chế host từ chối finishlength và phân biệt với parse/schema error; chưa tái tạo được nguyên nhân decoder/model tạo output dài. Không dùng kiểm offline này làm semantic/model-generation acceptance. Chưa có production fix hoặc thay cap/model/prompt.
