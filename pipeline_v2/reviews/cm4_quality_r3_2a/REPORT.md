# R3.2a · Locked B2 pool adapter offline

Đã nghiệm thu phần nền bằng fixture/mock, kiểm 19/12/2026 12:01 giờ Việt Nam. Base `69b83f7cb06e0fc14b712b84f2d13e60edf68c59`, kế hoạch main `3f54b9f7abb6695480970693d40a172d8ba3344e`. Chỉ Prompt Codex Retrieval; không merge main/Review Quality, không sửa runtime hoặc tiếp tục Q3/pilot.

Module mới `pipeline_v2/experiments/cm4_r32_pool/` cung cấp adapter `cm4-b2-pool-scored-v1`, dựng observation BASELINE/CONTEXT từ pool metadata gốc và score B2 đã khóa. Host classification `SYNTHESIZED_FROM_LOCKED_B2_POOL`, tách hẳn strict replay R3.1.2. Không bịa raw branch hits, prepared hoặc backend ID. Giữ original manifest bất biến, kiểm riêng hai root/inventory trước khi đọc file, full mapping/ref/hash/span/index và R31 winner/alias/signature/result lock. Preview và Top10/ties/dedup dùng baseline hiện hành.

BASELINE luôn kiểm trước CONTEXT từng scope. So nguyên observation; raw diff không bị che. Whitelist định trước chỉ numeric score tại hits và scored_passages, đồng thời bounded compile consumer phải bằng nhau. Mọi metadata/order/rank/preview/need drift khác đều chặn scope; CONTEXT chỉ dựng khi gate đạt và ordered refs khớp evaluation B2 có seal độc lập. Shape đúng producer pool8/hits10/origins5 và known M3ref keys chặn field quyền/receipt/session được chèn nhất quán. Open_ref/origins tĩnh không được coi là current grants.

State probe replay full prefix qua RunState, kiểm source gate approved + original successful source decision, trước search đầu; giữ Survey và evidence/received refs/receipt Survey hợp lệ. Hai bản sao riêng nhận ToolResult và chạy actual Engine._transition_result, tiêu thụ permit riêng rồi passage_review.execute mới tạo session. Không reset toàn bộ, không dùng hậu-Review BASELINE làm CONTEXT, không tạo Review receipt để qua visibility guard. Chỉ xuất readiness; profile host probe dùng legacy visibility compatibility và luôn báo SIMULATED/UNKNOWN, không phải quyền chạy.

## Kiểm đã thực thi

| Kiểm | Kết quả |
|---|---|
| Tester độc lập bản cuối | **17/17 PASS**, 8.123s |
| Implementer chạy độc lập cùng bản cuối | **17/17 PASS**, 8.386s |
| Regression DualSearch/policy/evidence/evaluator + R3.1.1 BOM + R3.1.2 | **52/52 PASS**, 15.783s |
| Main rehearsal và tester rehearsal riêng | **PASS**: ba schema/instance, hai CLI, ordered refs, host Survey consume/session, guard receipt và source bất biến |

Fixture tích hợp có **một scope**, ba arm, hai receipt rerank mock và một alias; tạo đúng hai observation. Không phải51nhóm. Guard matrix kiểm NaN/Infinity trong score/metadata trước diff để không ghi JSON dở dang, metadata giả quyền/receipt/session, hash nguồn và manifest, membership trước đọc file ngoài inventory, BASELINE drift, scope/branch relabel, ref B2 sai thứ tự, score-only diff+consumer, stale/after-search prefix, missing/corrupt source, need/history phân kỳ, foreign session ref, state leak và modern proof thiếu receipt. Nguồn/manifest giữ nguyên. Request/usage mới ở provider bằng0 vì không gọi, không phải kết luận tiết kiệm live.

```powershell
& "<repo-venv>/Scripts/python.exe" -X utf8 -B -m unittest discover -s pipeline_v2/experiments/cm4_r32_pool/tests -t . -v
& "<repo-venv>/Scripts/python.exe" -X utf8 -B -m pipeline_v2.reviews.cm4_quality_r3_2a.rehearsal
```

Sau test chỉ chuẩn hóa CRLF→LF ở hai entrypoint mới với AST không đổi; core/CLI/state và legacy sources giữ nguyên hash. Logs, hashes và lệnh/coverage tại [VALIDATION](VALIDATION.json); [CLI cho AG](AG_HANDOFF.md), [contract/schema/readiness](CONTRACT.md), [audit producer/consumer/state](SOURCE_AND_STATE_AUDIT.md).

## Giới hạn và điểm dừng

Chưa kiểm artifact B2 thật hoặc toàn51nhóm/năm prefix thật. Các số51observation gốc/3.847passage/510hit là bằng chứng AG đã báo và là mục tiêu đối soát tiếp theo, không phải kết quả đo lại của Codex. AG dùng CLI trên export read-only đã khóa riêng. Thiếu nguồn, sai binding hoặc baseline không tương đương thì dừng nhóm đó; không chạy Retrieval để lấp dữ liệu, không nới whitelist sau khi xem kết quả.

Readiness `actual_read_permissions`, `actual_consumer_bytes`/post-fit, modern visibility receipt và khả năng khởi tạo chuỗi state51thật còn UNKNOWN. Compile fixture kiểm được việc score không vào bounded view của profile đã khai báo; không xác nhận byte model thật sau tokenizer/fit/profile/admission. State session probe không có modern receipt vẫn chỉ mô phỏng compatibility path; validator thật từ chối khi proof đòi receipt mà chưa có. Metadata IDs/hash/offset không chứng minh liên kết viện dẫn đúng ngữ nghĩa hoặc F1.

Chỉ năm query_order1 có thể được AG kiểm prefix ban đầu; 46 nhóm sau static-only, không sao chép state BASELINE hoặc xóa lịch sử để ép tiếp tục. Không chọn query case/campaign, prepare, đổi pins/model/chunk/caps, retrieval/rerank/inference/deploy hoặc sửa production. Không reuse verdict/usage lịch sử. **Dừng R3.2a; chưa cấp quyền chạy pilot.**
