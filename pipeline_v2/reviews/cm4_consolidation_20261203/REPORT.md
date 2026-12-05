> Trạng thái sau triển khai03/12/2026: xem [IMPLEMENTATION.md](IMPLEMENTATION.md), [package](prepared.json) và [actual package preflight](actual-fresh-preflight.json). Nội dung dưới đây ghi giai đoạn audit/kế hoạch trước khi user yêu cầu triển khai; không dùng các câu “chưa tích hợp” bên dưới làm trạng thái code hiện nay.

# Đối chiếu quyết định CM4 và cleanup — 03/12/2026

Đã kiểm tài liệu quyết định, code runtime hiện tại, artifact dual021095 và actual053591; reviewer độc lập đã kiểm decision matrix và kế hoạch. Không sửa solver, model, schema/controller fields, top-k hoặc paid checkpoint; không deploy/submit/inference.

## Kết quả đối chiếu

1. Reason+source dual đã có trong experiment25/11, chưa nối vào fresh cloud wave/cache. User tái xác nhận hướng này trong chat hiện tại; kế hoạch ưu tiên đưa vào shared runtime, không gọi model viết query mới.
2. Top5cases/maxpassage/allselectedpassages là policy đã dùng trong no-review/replay experiment, khác generic top10passages. Không có căn cứ coi đó đã là globaldefault. User đã chốt giữ hiện tại: top 10 passages rồi gom theo án; P4 đổi thành kiểm parity, không tích hợp top 5 án hoặc all passages.
3. Survey priority/multi-span/sentence đã có và Arm B dùng. User đã chốt dùng bộ này làm cấu hình mới duy nhất, bỏ preset/options cũ khỏi active fresh pipeline. P5 cập nhật builder/defaults/CLI/validators/worker đồng bộ; compatibility frozen checkpoint tách riêng. Đây là cập nhật kế hoạch, chưa thay runtime.
4. Native finalmodel decision/unioncites_B, citation_v2, evidence readiness/fit, samecallwait, unknown/resume/accounting và model-controlled survey đã tích hợp. Những hạn chế ngữ nghĩa đã thấy không chứng minh prompt/feature bị bỏ quên.
5. Host exactcitation autoselect và queryclose còn unreadpending là các hành vi cũ đã bị thay thế; không đưa lại. Những field authority/reasoning mới vừa đề xuất cũng không được đưa vào scope đã chốt.

Kế hoạch chi tiết: [CM4_CONSOLIDATION_20261203](../../docs/plan/CM4_CONSOLIDATION_20261203.md), gồm17quyếtđịnh,8phầnP0–P7, files/ownership, branch/provenance/cacheversion/accounting, localgates, AGqualitygates và dependencycleanup.

## Navigation

Tạo [CM4_CURRENT](../../docs/CM4_CURRENT.md) và đưa link ở đầu CODEX_HANDOFF, pipelineREADME, PROGRESS và planREADME. Các mục theo ngày cũ giữ là historicalevidence, không còn được hiểu như nhiều entrypoint đồng thời đang hiện hành. Paid/SDKrepair entrypoint cũ vẫn giữ exactspec/baseline và receiptguards; không hotpatch profile mới vào run đó.

## Cleanup đã thực thi

- Xóa đúng227files,4.262.729byte:226bytecodefiles và một orphanfixture DB. Không xóa sourcepackage còn import hoặc archivalreport/checkpoint/receipt.
- Exactpath/hash/size/selectedfiles/reparse checks trước mọi deletion; PowerShellLiteralPath, khôngrecursivedelete. [Allowlist đã duyệt](cleanup/allowlist-approved.json), [deletionresults](cleanup/deletion-results.json).
- Sau xóa kiểm lại46.461protectedpaths tồn tại/size khôngđổi và537source/config hashes nguyên. [Protectedproof](cleanup/protected-after-execution.json).
- Runtime còn importcm4_gpu_schedule/cm4_citation_p3; no_review chứa dual implementation cầnreuse; draftcachecòncaller. Phần xóa version source cũ phải chờ extraction/importclosure/preflight trongP6, chưa hoàn tất. Chi tiết [cleanupreport](cleanup/REPORT.md).

## Kiểm đã chạy

- Kiểm16local links của hai tài liệu mới:PASS.
- Quan sát227approvedtargetsđãvắng; approvedmanifestSHA khớpdeletionreceipt:PASS.
- Protected paths/sourceconfigproof chạy lại bởiMain:PASS.
- Importsmoke5modules với bytecodewrites disabled:Engine/cache_bridge/cloud_wave/worker/no_review.core PASS; không khởi tạo provider.
- Independentplanreview:siết durableprovenance cho reason khi thiếu requestedargs, P4policyadoptiongate và dynamicimports/workerpreflight ngoàiASTclosure.
- `git diff --check` không chạy được:Git trả `this operation must be run in a work tree` dù rev-parse xác nhận repo và core.bare=false. Không chỉnh cấu hình repo để bỏ qua; không tuyên bố check nàyPASS. Các proof source/config độc lập vẫnPASS.
- [validation.json](validation.json) giữ số liệu. Chưa chạy integration tests cho dual mới vì task này chỉ lập kế hoạch, chưa sửa production.

Trạng thái cuối: audit/plan/navigation/cleanup antoàn đã làm; implementation/profile/package/AGrun mới và xóa các module source còn dependency chưa làm. Không coi localchecks hay cleanupPASS là nghiệm thu ngữ nghĩa.
