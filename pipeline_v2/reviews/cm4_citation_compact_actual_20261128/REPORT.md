# Actual compact JSON canary đạt — 28/11/2026

**cache/cjson2 PASS cho đúng một call thật.** Module-mode deploymentv3 đã vào container, effectivepolicy xgrammar/disable_any_whitespaceTrue được xác minh, JSON đóng đủ và dừng ở166outputtokens. Chưa chứng minh mọi request tương lai hoặc chất lượng COLIEE; chưa hoàn tất P3.

## Bằng chứng đã kiểm

Request `46c3b8176627178fb56e541fa0768a4507b9e03f46fd61dab81f22759b7d93d7`, call `fc-01M8H683YDAANVV7GZ81K1BEWY`. Input6.717/cap1.024, output166/finishstop, JSON/schemaPASS/noactiondispatch. Provider25.663,589168ms, startup143,960581884s, observedtransport295.301,6224ms; không cộng transport chồng provider.

Response effectivepolicy: backendxgrammar/disable_any_whitespaceTrue, installedxgrammar**0.1.33**, deployment sourcehash**f75ce64a5c39a58660b0bcb8c64fc59f405a6a40207120a78efe09d9c22b887e**, model/revision/vLLM/GPU giữ pins. Sourcehash khớp app.py, không chỉ suy từ việc functionID giữ nguyên qua deploy.

Raw450UTF-8bytes/SHA256 `192ad31e9eec4d28684b88ce3cebd0744ff1d48691b77ba15e7f311c264c6897`; JSON bằng json.dumps(parsed,ensure_asciiFalse),0newline/0trailingwhitespace, có dấu đóngroot. Khoảng trắng trong reason vẫn giữ. Reason240characters vẫn là maxLength riêng, không kết luận ngữ nghĩa đúng từ việc schemaPASS. Diagnostic cites_other cho047054 **không được import hoặc commit** vào pipelinecheckpoint.

[audit.py](audit.py) kiểm6seals/correlation/rawenvelope.text/hash/planpins/canonicalschema/parentrecoveryack và historicalhashes; [audit.json](audit.json),[run_hashes.json](run_hashes.json) lưu kết quả riêng. Codex chỉlocalreadonly,0cancel/get/deploy/inference. Reviewer advanced vẫn hếtquota; Main đối chiếu trực tiếp, không claim independentfinalreview.

## Call cũ vẫn usageunknown

AG đã cancel đúng cjson1call, APIacktrue/errornull và xác nhận client cũ dừng trước deployv3. Receipt riêng ghi terminal_cancellation_confirmedFalse/costnull/reservation1retained. Không coi APIack hoặc khôngcontainer sống là modelusage0; không gửi lại cjson1.

Knownfloor toàn chiến dịch sau cjson2: **139controller có usage +1controller submission usageunknown +2embedding +1reranker**, **779428input/28775output**, componentlatency**3921391.614698ms**. Tổngcompletecost vẫn unknown vì cjson1. Chargedcontroller slots140/200, còn **60controller/14embedding/7reranker**. Unknowncall vẫn giữ reservationmax6717input/1024output; không release chỉ vì startupimportfailure.

## Bước tiếp theo

Đủ bằng chứng cho phép **chuẩn bị** pipeline continuation với policy/pin mới; chưa phát thêm providercall. Cần fork từ terminal c3c1 (69requests/64actions, receipt69knownlength), giữ nguyên raw/error/cost/candidatepending; không chạy lại survey/đọc lại retrieval đã hoàn thành hoặc dùng canarydecision thay modeldecision.

Namespace tiếp dự kiếncache/c3c2,60newcontroller/14embed/7rank; guardruntime phải verify effectivepolicy/appsha/xgrammarversion từ canary trước khi nhận modelresponse. Baseline giữ, parentfrozen/historykhôngsửa. Oldunknown cost tách ngoài native ledger nhưng reservation phải tính trong campaigncaps. Rawcapture+noresend/failclosed giữ cho các lỗi tương lai; canaryPASS không tạo quyền retry vô hạn.

Local runtime policyguard đã bổ sung11testsPASS (oldraw8+3policycases): đúngpolicy chấp nhậnstop, sai/thiếupolicy giữraw/knownusage rồibác, đúngpolicy nhưnglength vẫn bác. Đây là kiểm cơ chế host, không phải thêm actual generation. [raw_policy_tests.log](raw_policy_tests.log).
