# G1 Qwen3.8: lỗi schema probe và successor — 05/12/2026

G1 đầu tiên **chưa hoàn thành**. GPU load đúng model/revision/image/tokenizer/runtime trên L40S; runtime inspect và 8 generation đã trả output hợp lệ, generation thứ 9 `identity-cites-other` không hợp lệ. Ba probe cuối chưa gửi. Không có G1_ACCEPTED, chưa cho phép E1/E2.

## Nguyên nhân đã kiểm chứng

Helper `only()` trong gói G1 cũ chỉ ép `args.properties.citation_relation.enum`; các nhánh `args.anyOf` vẫn cho phép nhãn khác. JSON Schema host giao các điều kiện, nhưng XGrammar0.1.33 thực tế không giao restriction sibling với union này. Vì vậy probe ép `cites_other` vẫn sinh `cites_B` và bị host bác. Không quy lỗi này thành lỗi suy luận pháp lý của Qwen.

Production `citation_contract.native_parameters()` đã lặp đủ properties/required/additionalProperties trong từng nhánh, gồm nhãn, refs và minimum identity. Kiểm độc lập bằng XGrammar thật chưa tìm thấy lỗi tương tự trong schema production. **Không sửa production hoặc giảm mức kiểm host.** Thay đổi code là helper mới `experiments/cm4_modal_runtime/schema_probe.py`, ép relation vào cả sibling và từng nhánh, bỏ nhánh không tương thích. Giữ schema đầu vào nguyên vẹn và giữ constraints của refs/required/optional controls.

Các file G1 cũ đã seal, journal/raw/receipt/call IDs và remote fences được giữ nguyên; không sửa `prepare.py` cũ để biến kết quả đã chạy thành PASS.

## Phạm vi successor

Run mới `g1-qwen38-ducvan122006-20261205-02`, cùng target controller/function/source đã deploy. Giữ nguyên prompt, nguồn và input token count. Chỉ schema của năm probe quan hệ được sửa:

1. identity-cites-B
2. identity-cites-other
3. identity-unresolved
4. direct-cites-other
5. direct-unresolved

Kiểm lại cả `identity-cites-B`: nhãn cũ đúng nhưng helper cũ cũng chưa ép nhãn ở decoder; PASS đó không chứng minh restriction mới. Giữ kết quả bảy probe đầu, kiểm lại raw/schema/runtime và hai host postchecks (query nhiều từ/budget448, chuỗi Unicode/quotes/newline).

Successor cap **1 runtime inspect + 5 generate**, tối đa **18,119 input / 5,120 output tokens**, không retry tự động. Gộp cả hai run tối đa 2 runtime inspect + 14 generation. Không deploy, không embedding/reranker, không upload data, không submit case hay chạy E1/E2. Runtime inspect mới có thể gây cold start; startup/VRAM mới phải báo riêng.

## Giữ prefix và quota

`PREDECESSOR.json` pin toàn bộ file review/journal cũ và summary thực tính lại. Trước chạy, wrapper kiểm hash/tập file journal, request/call/raw/receipt binding, distinct call IDs, tái hiện đúng invalid cũ và validate lại prefix thành công. Unknown hoặc artifact thay đổi chặn chạy.

AG kiểm remote grant và cả 13 effect fence cũ (10 đã admit phải khớp; 3 chưa bắt đầu phải absent), cùng global CPU owner trước run và ngay trước lần spawn đầu sau grant mới. Sau PASS kiểm lại prefix/fences. Không xóa, reset hoặc tái tạo grant cũ. Run mới dùng chính cơ chế atomic per-effect fence của runner đã nghiệm thu; saved call chỉ collect lại, admission thiếu call ID chặn resend. `--dry-run` không RPC.

`G1_ACCEPTED.json` mới chỉ ghi khi cả năm probe mới PASS và prefix/postchecks còn nguyên. Báo rõ 7 reused + 5 new = 12 probe covered, giữ historical invalid=1. Không ghi acceptance vào journal cũ và không tuyên bố original run PASS.

## Chi phí và nghiệm thu

Lượt cũ: 9 generation đã admit, 8 success, 1 invalid, 0 unknown; **21,960 input + 647 output**, provider generation **79.6394s**. Runtime startup **316.6097s**, client inspect khoảng322.98s, không cộng startup lặp từ từng reply. L40S peak reserved38.69GiB, free5.22GiB lúc inspect. Tiền/GPU billed seconds/allocated idle vẫn unknown. Acceptance mới cộng historical cost floor với successor delta, không trừ lượt lỗi hoặc lượt `cites_B` kiểm lại.

Local unit/fake-provider tests: xem `VALIDATION.json`. `audit_decoder.py` chạy XGrammar0.1.33 CPU thật để kiểm accept/reject JSON, tái hiện lỗi cũ và đo schema mới; compile PASS đơn thuần không đủ. Decoder còn hạn chế thứ tự key trong nested `release_requests` object: host có thể nhận serialization khác nhưng grammar chỉ nhận thứ tự schema. Hạn chế này không phải nới nhãn; không tuyên bố mọi serialization JSON hợp lệ đều được chấp nhận.

Lượt Codex này không deploy, gọi GPU hoặc inference. Local READY không đồng nghĩa GPU/quality PASS. Lệnh hữu hạn cho AG ở [AG_RUN.md](AG_RUN.md).
