# R3.2b.5 · Delivery guard trên native OpenRouter

**Gate kỹ thuật offline: OFFLINE_MATRIX_VERIFIED. R3.2b.3b: BLOCKED_WAITING_AG.** Đã kiểm đúng durable_api_transport → DurableLocalAPI → OpenRouterQwenTransport của native pilot; chưa có báo cáo AG trên commit bàn giao này nên không mở ba worker.

Theo main `290e81e`, mục 6.13; nhánh `codex/r32b-runtime-compat` từ `b7305b0`. Đọc native_factory.py/native.py tại `2e852b4`, không merge retrieval-quality. Implementer sở hữu ba module openrouter mới, tester độc lập sở hữu test mới, Main kiểm code, artifact cuối và metadata thật. Chỉ thêm guard ngoài instance; oracle Modal, runtime, snapshot, PLAN, pins và báo cáo cũ giữ nguyên.

| Runtime | Python source trước/sau | Ca kiểm offline | Profile lịch sử |
|---|---:|---:|---|
| `638ebda3692a0a97057db63a38004526883d7a71` | 1.002/1.002 | 30/30 PASS | 024310.txt, 053591.txt |
| `a250c887cd636630c6b33bcf67c2e17d1c06d528` | 1.008/1.008 | 30/30 PASS | 016438.txt |
| `fcd2e0ffeab91742978bb5a20b3db72934b0a77c` | 1.038/1.038 | 30/30 PASS | 038947.txt, 028250.txt |

Tổng 3.048 đối chiếu source mỗi lượt, cả trước/sau đều khớp; 90 ca gồm ba đối chứng native **không có guard**, không gọi cả 90 là guard đã chặn lỗi. 54 lần HTTP giả, **0 HTTP/provider thật**. Mỗi runtime chạy process Python `-I` riêng; code helper và metadata PLAN/audit trước/sau không đổi. [MATRIX.json](MATRIX.json) là bản gọn; [VALIDATION.json](VALIDATION.json) chỉ đường và SHA của raw matrix local.

Tester độc lập kiểm bản code cuối: **20/20 tests PASS, 0 skip** qua hai lệnh: OpenRouter/native 5 tests trong 97,529 giây; regression cũ 15 tests trong 41,994 giây. Oracle cũ và guard Modal vẫn được thực thi; raw source helper đã được đối chiếu bằng SHA với bản đóng băng. Main review diff, metadata/profile thực và ma trận cuối; diff whitespace sạch.

## Kết quả quyết định

- **False delivery được tái hiện trên đúng native transport:** fitter thử nghiệm bỏ excerpts và tạo lại frozen spec/token count hợp lệ, native admission nhất quán. Không guard: một HTTP giả, wire có 0 excerpt nhưng native receipt ghi thêm 4 delivered refs. Có guard: 0 HTTP, 0 delivered refs mới. Không sửa oracle cũ hoặc native fitter gốc.
- **Không chặn nhầm positive control:** full InputPolicy, profile pilot compact/phase instructions, native đoạn gộp và method send_frozen đã lưu trước khi cài guard đều đi qua đúng gateway. Mỗi ca hợp lệ gửi một HTTP giả và nhận đúng canonical refs. Method đã lưu gọi ngoài gateway/thiếu proof bị chặn.
- **Binding cuối:** kiểm literal structured records, case/source/UTF-8 spans/text, alias, role scope, schema/spec, full admission, session identity + ledger path và revision. Hash canonical body của attempt khác hash exact PreparedRequest bytes; giữ raw bytes trong proof riêng, không serialize lại manifest để ép thứ tự khóa. Body đổi sau kiểm, stale receipt, metadata/call ID đổi sau authorization bị chặn trước HTTP hoặc trước native delivery tương ứng.
- **UNKNOWN và accounting:** 502 có native ERROR; timeout và malformed HTTP JSON có native UNKNOWN, không biến TransportError thành ModelReply(None) hoặc SUCCESS proof. Ca cố tình làm chuyển đổi sai này bị API guard chặn. Giữ native transport receipts, target request receipt, usage/cost/reservation và prefix usage trong ma trận; không lấy last_receipt của bước setup. Usage provider đã biết vẫn nằm nguyên trong native receipt/cost_summary; nhãn accounting tổng quát của probe không thay các trường đó. Không coi dừng sớm là tiết kiệm.
- **Malformed model action khác malformed HTTP:** trên đường Engine.reply trực tiếp, response đã nhận với body có đủ evidence vẫn có receipt `malformed` và delivery, dù action bị từ chối. Đây là hành vi native được giữ. Lớp _validate_receipt của pilot có thể từ chối action sớm hơn; toàn bộ caller/registry tích hợp thuộc 3b, không suy hai đường là tương đương.
- **Crash/resume:** sau response hoặc trước ledger commit, Engine/transport/guard mới dùng native recover_reply với INTENT + wire proof + native attempt/response + response proof gốc; không POST lại. Recovery lặp trước commit cho cùng kết quả. Mất mọi proof/attempt nhưng còn admission, thiếu proof, hoặc copy sang session khác đều không được fresh-send. Không sửa SQLite/receipt để khớp.

## Asset và phạm vi chứng minh

Dùng tokenizer/chat template Qwen3.8 đúng asset hash và genuine PinnedTokenizer của embedding, không dùng bộ đếm giả. Resolver embedding chỉ chuyển tới asset root local đã kiểm; không thay thuật toán/tokenizer. Native formatter, requests serialization, attempt/response files, transport parser và ledger chạy thật trên dữ liệu/prefix synthetic. Mock tại biên HTTP; không chạy retrieval, reranker hoặc model thật. Engine helper dùng execution_mode=offline và prefix synthetic; chưa chạy native_factory.build với campaign thật hoặc chứng nhận toàn bộ caller LIVE/registry, phần tích hợp đó thuộc 3b.

CLI đọc effective_controller từ đúng năm PLAN, không dùng profile Git mặc định thay thế: các PLAN có max_cost_usd=null nên HTTP không có provider.max_price; profile Git có trần khác. Cả ba body pilot đã được parse đối chiếu việc bỏ trường này. Input/output caps vẫn 8500/1024. Không có thay đổi cấu hình vận hành. Thiếu metadata/asset không được tính PASS bằng fallback.

Không kiểm lại 1.733 request/1.735 attempt lịch sử trong fixture Codex, không khẳng định model sử dụng evidence hoặc chất lượng ngữ nghĩa/F1. AG phải phân biệt audit body đã lưu, refit với tokenizer đã pin và mô phỏng HTTP. Không được tạo proof hay receipt hồi tố từ artifact thiếu binding. Wrapper chỉ bao phủ instance thuộc owner đã cài trước khi công bố; không chứng nhận ghi ledger hay gọi adapter ngoài owner tùy ý.

Sau commit/push, chờ báo cáo AG trên **cùng commit**, đủ ba runtime và mọi điều kiện mục 6.13. Khi đạt được tiếp tục 3b theo authorization đã có: ba worker process, một registry, accounting/chống trùng, không cần xin lại quyền. Hiện chưa triển khai 3b, không campaign/prepare/inference/provider, migration, Advisory hoặc tối ưu khác. [CLI và hướng dẫn AG](AG_HANDOFF.md), [trace](TRACE.md).
