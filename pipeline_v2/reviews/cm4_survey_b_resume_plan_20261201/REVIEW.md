# Kiểm lại và review plan

Main chạy lại 38 tests tập trung (`test_survey_streaming`, `test_survey_packet`, `test_model_controlled_survey`, `test_runtime_snapshot`): PASS, 17,419 giây. Source hashes khớp bản đã qua158tests/0failure-error/2skip lịch sử. Không thay production code trong lượt tạo plan; không RPC/deploy/inference hoặc sửa owner.

Reviewer `tester_advanced` đã kiểm độc lập code và đọc lại plan/runbook, read-only, không sửa file/RPC hoặc chạy test dài. Chưa thấy defect mới trong fix cộng dồn navigation deltas. Không coi review này là full B cloud replay.

Các rủi ro đã được đưa vào plan:

- Request13 success không dùng được `request_reconciled`/pre-provider abort; cần event repair đóng, kiểm producer và replay, không full `cm_context`.
- Fresh worker không nhận13request/12actionprefix; generic continuation có logic án cũ/legacy cache. Cần nhánh riêng seed→repair→execute pending→durable checkpoint trước provider.
- Giữ parent owner là hợp lý, nhưng cần service riêng; không dùng fresh finally/finish, cần one-source successor fence và release theo operational state thực, gồm pending action.
- Cumulative usage sau import đã gồm79.473input/2.222output; không cộng prefix lần hai hoặc cấp lại1109 new requests.
- Operator/evaluator cũ từ chối child có imported events; làm lineage validator/evaluation riêng, không nới guards hoặc overwrite artifacts cũ.
- Bổ sung sau review bản plan: boundary/cache scheduler hiện chỉ bật cho continuation/fresh; resume phải có predicate, helper accounting/export và test đóng survey→helper route0provider.

Kết luận: plan đã bao phủ các P1 đã xác định và bổ sung đường chuyển sang helper. Adapter, CLI, bundle continuation **chưa được triển khai**; AG phải làm và qua gate actual-source trước gọi model. Source tip/DB/prefix/raw request13 và owner hiện tại vẫn cần export thực, không suy từ báo cáo cũ.
