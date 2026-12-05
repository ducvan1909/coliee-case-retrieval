# Kết quả actual probe request68 — 28/11/2026

**Probe thành công về transport/raw capture, không tái hiện lỗi output length.** Một call mới trên cache/t68p1 trả finish_reason=stop,6.717input/230output dưới cap1.024; JSON/schema PASS. Không dispatch action, không sửa prediction hoặc resume cache/p3c3. Codex chỉ audit local/readonly,0newprovider/productionedits.

## Quan sát trực tiếp

Request `c887843967a9cb4346eaf172befc56eca89dac79609bd6f57924bcfed37644e2`, call `fc-01M8G55ZGV2KNMB5BHVAW7622W`, model/revision/vLLM/function pins khớp. Provider36.744,567450ms, observedtransport207.219,455200ms; startup164,461290053s, pendingpolls6/connectionerrors0. Giữ hai latency riêng, không cộng transport chồng lên provider.

Raw text556UTF-8bytes, SHA256 `4854f5e4126e4fdfc2f5dab55f86da0bc2675068379b1d79717d91989f073cf2`; captured provider envelope877bytes/SHA256 `292fabc907a026958a65a92f3d3571579e2eca9ecd1f755d78021eac2d5768f4`. Envelope.text bằng nguyên bytes raw_text.txt. Sáu artifact seals/hash và current source/plan bindings PASS; literalpayload/frozenprompt/schemaobject khớp request đã lưu.

Model trả conclude_candidate/cites_other với refs đúng enum schema. Đây chỉ là diagnostic action, **không được commit**; không adjudicate đúng/sai viện dẫn hoặc P2 semantic. Reason dài đúng240ký tự=maxLength, kết thúc giữa ref `(r95`; JSON đóng đầy đủ và finishstop. Đây là giới hạn trường khiến lời giải thích chưa trọn câu, khác lỗi toànoutput chạm1.024token. Không suy ra lý do request68 cũ sinh dài từ đoạn reason này.

Một lần stop không chứng minh truncation đã được sửa, cũng không chứng minh cap1.024 luôn đủ. Raw output cũ không lưu; schemaRPC serialization/keyorder cũ không lưu dù canonical object/hash và exact prompt giống. Không khẳng định replay decoder byte-for-byte hoặc model mới phải sinh cùng output. Chưa cần thêm paid probe tự động hay nângcap dựa trên kết quả này.

## Usage và toàn vẹn

Probe thêm1controller/6.717input/230output/provider36.744,567450ms. Cộng toàn bộ ba native attempts và probe: **137controller+2embedding+1reranker=140requests**, **765.994input/27.585output**; componentlatency3.806.626,010490ms (controllerprovider+embeddingclientRPC+rerankerelapsed). Controllertransportcộngdồn4.480.475,057400ms riêng. Còn63/200controller trong trần gốc. Mọi token/latency probe đều known, không biến unknown thành0.

Toàn bộ434file hashes của cache/p3c3 giữ nguyên. Probe namespace cũng chỉ đọc; [audit.json](audit.json) và [run_hashes.json](run_hashes.json) giữ kiểm tra/cost/inventory, không sửa historical receipts/preflight. Reviewer độc lập kiểm4,58s:bindings/seals/actualraw/schema/cost/historicalhashPASS,0providers.

## Chốt và bước sau

Đã chứng minh probe gửi riêng, nhận model thật và giữ được raw của một complete response. Nhánh rawcapture-before-length-validation vẫn mới chỉ kiểm bằng fake-provider tests; actual probe này không vào nhánh length.

Không chạy lại cache/t68p1 hoặc cache/p3c3. Nếu triển khai tiếp, ưu tiên mang cơ chế diagnostic raw capture đã kiểm vào runtime chính để lần truncation sau có dữ liệu; vẫn giữ fail-closed cho output không hoàn chỉnh. Đây là đề xuất, chưa sửa production hoặc bật retry/continuation. Không dùng lỗi suy luận đã chấp nhận để mở lại vòng sửa P2; P3 whole-case vẫn chưa complete.
