# R3.1.1 — evaluation UTF-8 BOM compatibility

Base `b52f366faf98f9da71712e12339766d13f087d60`, nhánh codex/retrieval-quality. Prompt và quality mục6.6 đọc từ main `7dc9bd9f5ed72d18d7c4a7d4c1b125b0fa38cc58`. Chỉ fixture/mock; không mở DB thật, inference, B2 runtime, campaign, pins hoặc production.

## Thay đổi

Reader cục bộ read_evaluation trong cm4_r31_shortlist/core.py đọc raw bytes, tính SHA256 trước decode và kiểm expected digest khi có; dùng utf-8-sig để chấp nhận đúng một BOM đầu file. JSON duplicate keys vẫn đi qua no_duplicate_keys hiện hành. reconstruct và audit_refs dùng reader này, giữ provenance evaluation_sha256 từ cùng bytes đã decode và kiểm lại source sau xử lý.

Không sửa parser contracts.read dùng chung. Không đổi format manifest/output, selector, Top10 hoặc pool. Không chuẩn hóa/copy lại source để làm checksum khớp. JSON có và không BOM có thể tương đương dữ liệu nhưng bắt buộc có raw SHA khác; vì vậy provenance/manifest inventory fingerprint có thể khác, còn HITS/PAIR_DELTA giữ cùng bytes.

## Kiểm nghiệm

Kết quả cuối được ghi trong VALIDATION.json và các log. Regression liên quan34ca PASS. Test hai đường đọc gồm plain/singleBOM, doubleBOM, UTF8 lỗi, duplicate key, sai digest trước decode, sai binding và ordered-ref mismatch; source bất biến. Không sử dụng báo cáo thật để thay fixture.

Đợt này không xác minh measurement thật. Kết quả Phần B/102shortlist từ main là bối cảnh đã có, không phải số đo lại của Codex. AG dùng manifest/evaluation nguyên bản và output mới theo AG_HANDOFF.md. R3.1.2 chỉ bắt đầu sau nghiệm thu, commit và push R3.1.1.

Nghiệm thu cuối: implementer19test cũ +5test BOM mới PASS; tester độc lập full24/24 PASS; regression34/34 PASS. MAIN_EXTRA xác nhận3payload lỗi cũng bị từ chối qua reconstruct khi raw digest đã reseal đúng trên fixture. Source runtime không đổi sau freeze; chỉ chuẩn hóa newline test mới với AST giữ nguyên.
