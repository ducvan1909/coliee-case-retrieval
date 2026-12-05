# Bàn giao A/B survey cho AG — 01/12/2026

Theo yêu cầu “cho ag chạy”, đã chuẩn bị campaign đóng gồm đúng A và B; [AG_RUN.md](AG_RUN.md) là hướng dẫn chạy hiện hành. Chưa deploy/upload/submit hoặc gọi inference bởi Codex.

Các thay đổi cho phép hai fresh arms dùng chung một bundle, giữ model/corpus/caps và chỉ khác survey options. Grant theo campaign + arm, không reset grant 053591 cũ. B cần A terminal sạch cùng bundle; operator còn yêu cầu evaluation A trước B. Unknown/failure giữ owner/grant và không cho resend. Chưa cấp quyền C/BM25-local hoặc án khác.

Đã mở rộng `fresh_case.py`/`fresh_case_service.py` bằng nhánh contract A/B riêng; legacy launch/spec vẫn được kiểm theo contract cũ. `survey_ab.py` định nghĩa đúng hai run/options/caps; `survey_audit.py` xuất số liệu tại terminal. `worker.py` chỉ thêm export audit cho A/B, không thêm model input hoặc stop policy. Operator `run.py` chuẩn bị/kiểm pin, upload, submit, collect cùng call, evaluate offline và tạo comparison.

Kết quả kiểm code cuối: **155 tests, 0 failure/error, 2 skip entries**, runner **78,31 giây**, không có thử kết nối mạng. [validation.json](validation.json) giữ code hashes và skip reasons, [validation.log](validation.log) giữ từng test. Có test actual B worker/Engine/tokenizer/preview/admission, budget/source/config tamper, chống duplicate/cross-arm, A→B dependency, unknown accounting và regressions cũ. Hai skip entries do thiếu pilot lịch sử; review độc lập cuối không khả dụng vì agents hết usage, Main chạy kiểm cuối. Đây chưa phải semantic/F1 hoặc performance PASS.

Plan chuẩn bị tại `cache/sab01/plan.json`, bundle tại `cache/sab01-bundle/`; plan pin cả operator hash và sáu upload items. Hai arm mỗi arm tối đa 1.109 controller / 23 embedding / 24 reranker requests, tổng tối đa 2.218 / 46 / 48. Không thay trần input 8.500/output 1.024/request hoặc reset allowance lịch sử.

Bundle `adb4c2465cf4a340f922b0b2`, SHA `adb4c2465cf4a340f922b0b21af3ecdd6e065617b90700c1cd5b3563fa0431b3`, 214 code pins; sáu upload items tổng 20.488.385 byte, overlay 1.167.360 byte. `run inspect` local đã đạt trên plan thực. [preflight.json](preflight.json) kiểm hai native specs với manifest thực, xác nhận cùng settings/model/snapshot/sources/budgets/code và chỉ khác `survey_read_order`, `survey_pack_mode`, `survey_boundary_policy`; provider authorization của spec kiểm local là false, không gọi model.

Audit terminal phân loại requests theo phase lúc admission, giữ retry/malformed/unreceipted admissions và known cost floor; không coi unreceived admission là đã đọc. Ghi riêng read order, needs và coverage/unresolved. Chưa tự đo tỷ lệ bỏ sót ngữ nghĩa; cần đối chiếu needs với nguyên văn sau model run, còn gold B chỉ chấm retrieval/selection. A/B đo toàn gói thay đổi trên một án hồi quy, không quy tác động cho từng thành phần.
