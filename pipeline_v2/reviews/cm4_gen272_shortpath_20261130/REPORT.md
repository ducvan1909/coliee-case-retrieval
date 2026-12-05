# Sửa lỗi MAX_PATH của bản backup local gen272 — 30/11/2026

AG dừng prefill sau28,293s tại target dài267 ký tự, chưa export hoặc gọi model/deploy. Inventory thực tế có880/7.046 paths vượt MAX_PATH tại prefix cũ, dài nhất282. Lỗi này thuộc copy local; không phải hỏng sourcecheckpoint hoặc model response.

Main kiểm đọc đủ1.123files/247.052.822byte trong bản partial cũ: SHA/size đều khớp inventory,5,275s; không sửa file. Bản sửa dùng `cache/g272` trực tiếp, kiểm toàn inventory trước copy/export: maxfile247 UTF16 units, maxdirectory214. Không thay registry, schema, relativekeys hoặc sourceSHA. Partial cũ được dùng làm nguồn hash-verified reuse đầu tiên cùng gen88/gen300; vẫn giữ originals, exclusive copy và corrupt-refusal của seed/exporter.

Implementer sửa duy nhất collector. Tester bổ sung kiểm inventory thật, từ chối root dài trước ghi, copy/read/hash ở longest relativekey trên filesystem Windows, và fakeVolume export reuse+download đúng gen272. Main chạy prefill local thực tế thành công tại `cache/g272`: 5.767files/1.391.795.430byte được copy/kiểm hash, còn1.279files/618.235.908byte thiếu; `prefill-result.json` ghi đúng sourceSHA. Không báo thời gian copy vì chưa có bộ đo elapsed riêng. Kết quả và số test cuối ghi trong validation.json. Codex không gọi Modal/deploy/inference/upload/submit.

Đây là kiểm copy/export protocol offline, chưa remote seal/full backup hoặc DB/replay/semantic PASS. Sau AG export thành công sẽ audit trực tiếp ở root ngắn; không copy lồng sang prefix dài chưa kiểm path budget. Source gen272/c80a9a, owner/grants/unknown/reserves/budgets giữ. [AG_RUN mới](AG_RUN.md) thay prefix dài, không chạy lại delta từgen88 hoặc resubmit call đã hủy.

Nghiệm thu cuối: tester23testsPASS1,374s; Main chạy lại bản cuối23testsPASS1,454s. Fixture ban đầu tự dùng temp root quá dài rồi đã rút ngắn; một lượt Main gặp fresh-root refusal trong lúc tester sửa fixture, không phải lỗi trên backup thật. Prefill thật exit0, không gặp MAX_PATH; AG bước tiếp chỉ kiểm receipt rồi export.
