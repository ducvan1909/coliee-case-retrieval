# R3.2b.4 · Guard delivery ngoài runtime

**Prototype đạt fixture trên cả ba runtime; pilot vẫn `BLOCKED_NOT_CERTIFIED`.** Guard ngoài source khả thi trên các Engine/transport instance được sở hữu và cài fence trước khi dùng. Chưa đủ bằng chứng mở lại R3.2b.3b hoặc chứng nhận mọi đường vận hành của worker thật.

Thực hiện từ base `21be012`, theo kế hoạch main `2534edf` và mục 6.11. Implementer sửa ba file `delivery_*.py`; tester độc lập sở hữu hai test mới; Main review kiến trúc và chạy CLI với metadata PLAN lịch sử. Không sửa oracle, runtime, PLAN, pins, ledger, báo cáo cũ hoặc artifact AG. Không đọc audit kết quả lịch sử mới của AG để điều chỉnh fixture.

| Runtime | Pin hợp nhất Git/filesystem trước/sau | Guard probes | Native regressions |
|---|---|---|---|
| `638ebda3692a0a97057db63a38004526883d7a71` | 206/206 | 22/22 PASS | 3/3 PASS, 0 skip |
| `a250c887cd636630c6b33bcf67c2e17d1c06d528` | 209/209 | 22/22 PASS | 3/3 PASS, 0 skip |
| `fcd2e0ffeab91742978bb5a20b3db72934b0a77c` | 213/213 | 22/22 PASS | 3/3 PASS, 0 skip |

CLI cuối đối chiếu 628 pin hợp nhất theo runtime từ năm PLAN; pin trùng giữa query case được kiểm xung đột trước khi hợp nhất. Đây không phải 628 request. Oracle cũ giữ đối chiếu 1.047 pin theo từng PLAN và vẫn tái hiện false delivery khi không có guard ngoài. [MATRIX.json](MATRIX.json) giữ từng ca, số mock send, delivery/cite coverage, context hash và trạng thái restore; [VALIDATION.json](VALIDATION.json) giữ hash code, oracle và raw output local.

Tester độc lập chạy bộ module cuối: **15/15 tests PASS, 0 skip**, 42,889 giây, có `CM4_R32_METADATA_ROOT` trỏ checkout metadata. Oracle cũ và hai test mới đều được thực thi. Main chạy riêng CLI cuối với metadata: exit 0, `PROTOTYPE_GUARD_VERIFIED`; `git diff --check` sạch.

## Hành vi đã kiểm

Bốn positive control mỗi runtime: fitter gốc không InputPolicy; InputPolicy full + frozen prompt gốc; structured transport gốc; terminal proof restore. Mỗi ca gửi một lần tới mock, thêm đúng bốn delivered refs, native `passage_review.delivered` bao phủ từng span canonical; context tiến triển và khớp sau mở lại Engine. Native `send_structured`, `send_frozen(spec=...)`, `verify_frozen_request` và `_send` chạy thật trong snapshot, chỉ tokenizer/counter và remote spawn/get là fixture.

Bỏ hết/bỏ một excerpt, sai nguồn dù text giống, alias sai, span cắt, payload/schema đổi sau kiểm, direct transport/fallback hoặc direct reply/reconcile chưa có proof đều không tạo delivery. Sai lệch có thể biết trước gửi bị chặn trước mock spawn. Stale receipt, receipt action/usage đổi, lỗi provider, timeout và crash sau gửi có thể đã tốn một mock call; không cấp thêm cite coverage, không tiến triển context. INTENT bền vững giữ outcome chưa rõ và chặn resume gửi lại. Các lỗi sau gửi không được báo là tiết kiệm. Usage không có receipt hợp lệ ghi UNKNOWN; token/latency synthetic không phải chi phí model thật.

Guard kiểm literal structured records, alias, case, source hash, UTF-8 byte span/text và revision; native projection được phép lược hash nhưng nguồn độc lập vẫn phải khớp. Proof bind exact bytes, schema/spec, canonical, alias, full admission, source revision và receipt; fence kiểm lại trước native ledger write. Có ca riêng chống chuyển frozen request sang structured để mất instruction binding. JSON duplicate key/NaN/exponent overflow bị chặn.

Ba regression native riêng kiểm schema từ chối permit không được cấp/đổi anchor; yêu cầu identity và từ chối role refs sai nguồn; alias khôi phục canonical evidence. Chúng kiểm contract fixture của source cũ, không chứng minh recovery/profile tương đương toàn history. Lần kiểm đầu phát hiện test cần corpus bị skip; đã thay bằng test source-permit dùng fixture, thêm accounting để skip không thể tính PASS. Không mount corpus hoặc bỏ guard để đạt kết quả.

## Quyết định và giới hạn

Không có bằng chứng phải kết luận guard ngoài hoàn toàn bất khả thi: các điểm chặn native đã hoạt động trên instance cách ly, positive control không kẹt. Đồng thời chưa đo fitter trên workload/cap/tokenizer thật nên không kết luận tỷ lệ mất excerpt của run lịch sử. Wrapper không bảo vệ method đã giữ trước khi cài, instance khác hoặc ghi ledger ngoài owner. Prefix cũ chưa có trusted audit không được tự cấp lại quyền cite. Coverage nguồn và protocol PASS không chứng minh citation đúng ngữ nghĩa, model dùng evidence hay F1 tăng.

Để xem xét ba worker cần kiểm tích hợp toàn bộ đường gửi/recovery thực của owner, registry/accounting, asset-backed tokenizer và trusted prefix của AG. Nếu các điều kiện đó không thể bảo đảm hoặc fitter thật làm kẹt workload, phương án trình duyệt riêng là runtime con có post-fit proof được version hóa; giữ provenance/usage/request UNKNOWN của cha, BASELINE và CONTEXT dùng cùng runtime, kiểm migration bằng oracle cách ly trước vận hành. Đợt này không triển khai migration, controller/registry/ba worker hoặc thay pins.

Không prepare, retrieval/rerank thật, inference, GPU, Modal/provider hoặc deploy; 0 request/token provider thật. Dừng sau R3.2b.4. Lệnh tái hiện và điều kiện không hỗ trợ nằm trong [AG_HANDOFF.md](AG_HANDOFF.md); đường thực thi chi tiết trong [TRACE.md](TRACE.md).
