# Shared query source context — 05/12/2026

Trạng thái: triển khai local hoàn tất; 124 tests PASS. Chưa deploy, provider inference hoặc semantic/F1 evaluation. Đây chưa phải immutable execution package/AG READY.

User duyệt [kế hoạch](../../docs/plan/CM4_SHARED_QUERY_SOURCE_CONTEXT_20261205.md): giữ cùng context nguồn writer thực nhận ở hai bước reviewer, kèm search query, tách context hiển thị khỏi selected citation target.

## Activation

- Engine default legacy; new configured spec v2 bật `writer_source_v1`.
- Configured v1 reconstruct theo profile cũ; fresh v6 và sealed historical artifacts không được nâng tại chỗ.
- Runtime/native/worker/restart routing nhận đúng version mới. Không đổi model, corpus, retrieval hoặc allowances.

## Kiểm local

- [Final test log](final-tests.log): **124 tests PASS, 59,946 giây**, không failure/error/skip. Lệnh dùng `.venv/Scripts/python.exe -B -m unittest` cho 12 modules: `context_manager_v2.tests.{test_shared_query_source_context,test_shared_context_mutations,test_shared_context_token_fit,test_passage_review,test_evidence_packet,test_citation_contract,test_retrieval_query_contract}`, `pipeline_v2.tests.{test_shared_context_configured,test_configuration_integration,test_configuration_deployment}`, `cm4_modal_runtime.tests.{test_runtime_profile,test_query_replay_generation}` (các namespace experiment có prefix `pipeline_v2.experiments`).
- Actual accepted writer receipt → assessment → frozen identity → restored Engine giữ cùng payload → kết luận dùng context ref ngoài selected draft: PASS. Không auto-union context vào source hypothesis.
- Domain probes batch cùng search query nhưng khác need; group sinh context mới và ungroup phục hồi context cũ; query revision thay origin; navigation không thay origin; hidden canonical row không có trong wire bị loại: PASS. Đây là domain probes; chưa có full fresh model trajectory chứng minh model dùng grouping đúng.
- Source/need/target span/support transplant và literal/hash tampering reject. Final allowed context refs không làm tăng giới hạn chọn8 source refs; decoder và host đều kiểm.
- Qwen3.8 pinned tokenizer thực: final projected wire/schema verify frozen count; cap đúng bằng số tokens accepted; cap thấp hơn1 token reject và context/draft giữ nguyên. Không gọi provider. Xem [test](../../experiments/context_manager_v2/tests/test_shared_context_token_fit.py).
- Replay optional writer policy: dùng exact21need historical source với fake provider (được đánh dấu telemetry synthetic), validate receipts/metadata và context từng need; legacy default không thêm policy. Không inference và không nâng lịch sử tại chỗ.
- Actual configured worker preflight chạy hai profiles (current Qwen3.8 và alternate caps/target local), Modal lookup bị chặn bằng mock. Kiểm constructor Engine nhận `writer_source_v1`. Chỉ chuẩn bị survey request đầu tiên; không gọi controller/embedding/reranker và không coi đó là semantic/full-run test. [Script](validate_worker_local.py); latest sealed local manifest/result được kiểm hash code trước khi chốt báo cáo.
- Bản code cuối: [actual worker result](actual-worker-786aef31a70c-results.json), Qwen3.8 input5462tokens, alternate5460tokens, cả hai provider0/PASS. Đã đối chiếu toàn bộ source code hashes trong result với checkout cuối. [VALIDATION](VALIDATION.json) ghi kết quả máy đọc được.
- Independent tester advanced đã review capture/source-target separation, config activation, replay receipts và chạy12tests mới +55regression PASS trước hai bổ sung cuối (giới hạn selected refs và real-token boundary). Agent hết usage trước final sign-off; Main kiểm hai bổ sung và chạy bộ124 trên code cuối, không tuyên bố independent sign-off toàn bộ bản cuối.
- Trong phát triển có fixture ref/support và import lỗi ở tests mới; đã sửa rồi chạy lại. Không có failed/retry provider calls, tổng provider calls0.

## Đường code

- `context_manager_v2/shared_query_source_context.py`: immutable literal rows, exact wire capture, source/need/search/target binding, shared display/metadata.
- `engine.py`: opt-in policy persisted vào config, successful action capture trước revision refresh, source_need transport và canonical search reuse binding.
- `source_gate.py`: giữ/phục hồi context khi group/ungroup. `live.py`: forward opt-in policy.
- `passage_review.py`: cùng context và search query ở assessment/identity, bind frozen packet context ID, giữ draft khi unfit. `citation_contract.py`: offered context refs dùng được nhưng không auto-expand hypothesis, giữ selected-ref cap.
- `cm4_modal_runtime/{query_replay,query_replay_generation}.py`: explicit optional capture từ verified generation request và import metadata.
- `cm4_modal_runtime/{runtime_profile,configured,native,worker,runtime,worker_restart}.py`: configured v2 activation/routing, legacy reconstruction và portable resume.

Event/runtime projections hiện có giữ source_need/context đầy đủ nên không cần thay `query_review.py` hay `runtime_snapshot.py` để truyền field mới. Integration reload kiểm cả durable context và payload parity.

## Giới hạn và bước chạy sau

- Bộ chung bảo toàn nguyên văn writer thực nhận; không bảo đảm writer đã thấy đủ attribution. Không tự thêm ngày/identity query case nếu writer chưa thấy.
- Hiện chỉ deduplicate cùng ref. Đoạn chồng lấn hoặc cùng text nhưng ref khác vẫn có thể lặp; chưa có measured whole-run token/latency/cost benefit. Metadata/hash PASS không chứng minh semantic citation đúng.
- Source context nằm trong durable need payload; nhiều needs có thể chứa cùng text. Chưa có tối ưu storage/cache theo context ID. Không thêm model call để tạo context.
- New configured v2 mặc định bật; Engine và old freshv6 giữ legacy. Old sealed code pins vẫn bắt buộc runtime riêng, không cho phép chạy bằng code mới chỉ vì version v1 còn đọc được.
- Historical replay service giữ legacy. API opt-in đã nối và test, chưa có new replay execution spec/allowance/package bật nó.
- Không tạo gói/lệnh AG thực thi trong lượt này. Bước sau cần manifest/code pins và execution scope mới; không dùng lệnh deploy/replay lịch sử để áp code mới.
