# Đối chiếu kế hoạch CM4 với triển khai —03/12/2026

**Chưa hoàn tất toàn bộ kế hoạch.** Fresh entrypoint chuẩn đã tích hợp dual/profile/allowance và qua local gates. P5 mới đóng ở đường chuẩn, P6 chưa hoàn tất; T1/T3 và bằng chứng cloud còn thiếu. Lượt này chỉ đọc production/artifact và chạy local probes không cho provider; không sửa production, không inference/deploy hoặc RPC remote.

## Kết quả kiểm hiện tại

- Checkout: G:/Git/coliee-case-retrieval; đã đọc CODEX_HANDOFF và kế hoạch.
- Gói hiện tại188531034f82aeabdb3a4ec9-97637f2e8053, bundle6a02714926cf58b78c4f0bcf: **231production source pins và12sealed artifacts đều khớp hash/size**, không drift.
- Receipt actual-worker preflight khớp manifest gói:4526/8500inputtokens,0provider; đây là receipt đã có, không chạy lại inference.
- Profile v2: reason+locked source, survey mechanical_need_observe/multi_span/sentence, group3/windows2, top10passages; embedding46/522720, reranker24/149684224, controller1109 và per-request caps giữ.
- Chưa có thư mục execution/receipt operator local trong gói này. Không query remote, nên không kết luận trạng thái remote ngoài bằng chứng local.
- [Verification JSON](verification.json), [script tái hiện](audit_status.py), [allowance READY](../cm4_allowance_20261203/READY.json).

## P0–P7

| Mục | Trạng thái thực tế | Bằng chứng / phần còn thiếu |
|---|---|---|
|P0 — baseline|Có baseline lịch sử; chưa có matched measurement mới|053591 đã có audit kênh/pool/shortlist/final. 021095 dual cũ dùng top5cases và so reason-only, nên không thay thế đối chứng source-only/dual/top10 hiện tại.|
|P1 — shared branch builder|Cơ chế chính đã triển khai|retrieval_policy được GPU/native/no_review dùng; exact reason/source, durable-origin join, equal-text dedup. Nhánh compatibility khi thiếu requested_args vẫn chưa hỗ trợ như dự kiến; xem ghi chú dưới.|
|P2 — waves/cache/accounting|Đã có code và kiểm local|Per-branch stages/seals, capacity trước burst, unknown không resend, reuse không charge lại. Có tests lỗi đại diện; chưa chứng nhận đầy đủ mọi điểm crash/resume trong kế hoạch bằng một run tích hợp/cloud.|
|P3 — native runtime|Đã tích hợp local|Worker → manager → materialized cache/native registration đã có tests; actual worker prepare nhận đúng profile. Chưa có fresh model review end-to-end với bản này.|
|P4 — shortlist giữ nguyên|Đạt kiểm policy local|Source rerank; sort passages → lấy10 → gom theo case; không top5cases/allpassages. Chưa đo số gold qua từng tầng trên dual mới.|
|P4a — file/authority trùng|Đã xong phạm vi nhẹ|5cặp đã kiểm, source hashes còn khớp; không đổi gold/ID/runtime. Không file thuộc các cặp này được chọn cuối trong run đã audit.|
|P5 — một fresh config, retire mọi đường cũ|**Mới một phần**|Canonical handoff/fresh service dùng một profile và chặn A/B. Nhưng old builders/direct native validator vẫn tạo/chấp nhận spec mới không có profile; tái hiện bên dưới.|
|P6 — extract dependencies/xóa source cũ|**Chưa hoàn tất**|Runtime vẫn import cm4_gpu_schedule và cm4_citation_p3. bundle.selected_files vẫn rglob Python rộng. Chưa có canonical extraction, dependency-root closure, archived-source resolver và deletion gate cho các packages này.|
|P7 — AG gates/package|Đã chuẩn bị local; chưa đủ bằng chứng execution|Gói/argv/runbook và exact-package local preflight đã có. Chưa có local receipts remote preflight/deploy/upload/submit/collect/evaluation cho gói mới; remote chưa được xác minh.|

## Phát hiện cần điều chỉnh đánh giá P5 trước đây

Câu “P5 đã xong, compatibility chỉ đọc sealed historical run” là quá rộng. Hai probes local đều thành công trên current manifest, namespace tạm mới, không cung cấp checkpoint lịch sử:

1. `native.prepare_native_spec` tạo cm4-cloud-native-v1 cho065831, không runtime_profile; các survey/retrieval keys trở về defaults ngầm.
2. `historical_fresh_case.make_spec` tạo cm4-independent-fresh-case-v1 cho053591, không runtime_profile. `native.validate_native_spec` vẫn chấp nhận spec này.

Cả hai probes dùng authorized=False và chặn network. Đây là bằng chứng producer/validator chưa bị giới hạn vào sealed-history reconstruction; **không phải bằng chứng remote admission hoặc inference đã diễn ra**. Fresh service chuẩn vẫn từ chối old launch/profile. Cần retire old creation path hoặc bắt buộc lineage/seal hợp lệ cho compatibility, rồi kiểm paid/collect không bị ảnh hưởng.

Code: native.py:38,72; historical_fresh_case.py:74,78. [Probe results](verification.json).

## Các phần chưa đủ so với tiêu chí chi tiết

- **P1 compatibility:** mục3.1.2 dự kiến dùng durable accepted action khi phiên bản cũ thiếu requested_args. Hiện reason_provenance vẫn bắt requested_args.reason, và verify_accepted_reasons gọi nó trước durable join. Vì vậy row thiếu trường này bị block dù có durable origin. Fresh decisions hiện hành có requested_args; chưa thấy tác động lên đường fresh chuẩn. Không sửa/nới guard trong audit này.
- **Local fault coverage:** tests đã kiểm dense failure/branch reuse/unknown/cache transplant/quota và worker prepare. Không từ đó suy ra đã kiểm hết admission/spawn/raw/fusion/publish/rerank/final/restart tại mọi điểm theo danh sách kế hoạch.
- **Quality:** T0 baseline đã có; T2 top10 contract được kiểm offline. T1 matched retrieval-only trên saved survey và T3 fresh final-review chưa có kết quả mới. Chưa có gói/lệnh T1 matched được xác minh trong handoff hiện tại; package hiện tại là fresh full workflow, thay cả survey nên không tự là retrieval ablation.
- **P6:** cleanup227files/4.262.729byte là bytecode và orphanfixture, không phải đã xóa old source packages. Hash proof537source/config là tại giai đoạn cleanup trước triển khai, không phải assertion code hiện tại chưa đổi.
- **Tài liệu:** đầu plan có status mới nhưng D01/D10 và đoạn cuối vẫn ghi “chưa triển khai P1–P7/fresh package”. Có chú thích baseline, nhưng dễ đọc nhầm. Cần gom trạng thái hiện hành thành một bảng và ghi rõ phần lịch sử. Audit này không viết lại tài liệu/kết quả lịch sử.

## Việc nên làm tiếp

1. Đóng phần còn thiếu P5: phân biệt factory mới với reader/adapter sealed-history, thêm tests không tạo được fresh old-profile và giữ old collect/resume. Đồng thời chốt disposition của missing-requested_args compatibility trong P1.
2. Thực hiện P6 theo dependency gate: canonical primitives → migrate imports → bỏ broad packaging glob → old archive/paid restore gate → exact deletion allowlist. Không xóa thư viện đang import.
3. Chuẩn bị T1 matched trên cùng saved survey, corpus, caps, source rerank, top10; AG chạy theo phân công. Đo gold ở từng channel/union/pool/rerank/shortlist/final và cost/latency cả failures/reuse. Sau đó mới T3 full fresh review và nhóm chưa dùng điều chỉnh.

Không tính phần trăm hoàn thành bằng số test hoặc số file đã xóa. Bằng chứng hiện có chứng minh phần lớn cơ chế mới chạy được local; chưa đủ kết luận toàn kế hoạch hoặc chất lượng retrieval đã đạt.
