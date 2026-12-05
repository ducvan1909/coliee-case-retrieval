# CM4 compact input — 04/12/2026

Code/local hoàn tất. Không deploy, inference, RPC hay cấp quyền run mới. Không triển khai P8 attribution hoặc thay query field trong thay đổi này.

## Thay đổi

| Bước | Input mới | Phần giữ |
|---|---|---|
| Survey/source | Ref ngắn; mô tả tool dùng definitions chung; bỏ metadata trống hoặc lặp | Nguồn, cấu trúc, attribution cues, coverage, pending, repair feedback; model chọn nhu cầu như cũ |
| Candidate list | Bỏ global candidate count không thuộc lượt review; bỏ preview chỉ với final/review-complete/accepted conclusion; pending không hiển thị placeholder âm tính | Candidate chưa xong vẫn có preview; final label/reason và uncertainty còn |
| Candidate review | Ref ngắn và metadata theo phase; schema tool lặp dùng spec_ref tra bảng | Raw excerpts, offsets, identity/rule refs và decoder constraints |
| Identity final | Giữ đầy đủ instructions frozen một lần; tool description ngắn, bỏ feedback guidance lặp | Quy tắc viện dẫn, source refs và quyền model quyết định |
| Query summary | Tóm tắt nhãn đã final theo đúng query bằng host | Không suy luận pháp lý mới; reason model gốc còn trong history; unresolved vẫn thiếu bằng chứng |

model_view.project/restore_action opt-in v2. Alias tránh collision với literal/schema property; restore refs cả nested batch/support/read controls, không sửa free text. InputPolicy fingerprint chứa projection version. Engine fit và admission dùng cùng projection; frozen token count được xác minh với pinned tokenizer. Sửa _defer_unfit_source: sau khi sửa literal feedback, giữ alias/structure thay vì project wire lần nữa. Descriptor render idempotent; recovery đọc được shared definitions.

Fresh factory/service/spec/native worker dùng runtime cm4-consolidated-runtime-v3, spec cm4-independent-fresh-case-v3, launch v3 và compact_catalog_v2. Legacy descriptor/apply/validate v2 được giữ để xác minh historical matched proofs, không làm đường fresh mặc định. Old fresh v1/v2 bị chặn ở validator hiện tại; old sealed runtime/artifacts không sửa. RUN/once grant không đổi hoặc reset. Không có package execution mới.

Các file chính: context_manager_v2/{model_view,input_compaction,catalog_descriptor,prompt_profiles,engine,passage_review}.py; cm4_modal_runtime/{runtime_profile,fresh_case,native,worker,runtime,handoff_prepare}.py; deployment fresh_case_service.py; các test liên quan. Kế hoạch P9, CURRENT, PROGRESS, AG_RUNBOOK và CODEX_HANDOFF đã cập nhật.

## Token: đo offline bằng code production

| Phase | Mẫu | Trước trung bình | Sau trung bình | Giảm |
|---|---:|---:|---:|---:|
| Candidate review | 5 | 7.113,6 | 5.220,2 | 26,6% |
| Candidate list | 6 | 1.856,5 | 1.342,7 | 27,7% |
| Permit selection | 1 | 3.122 | 2.342 | 25,0% |
| Tổng 12 input | 12 | 49.829 tổng | 36.499 tổng | 26,8% |

[tokens.json](tokens.json), [benchmark.py](benchmark.py). Input lấy từ immutable controller attempts của run trước, kiểm blob/prompt hashes và token baseline 12/12. Dùng đúng production V2 transform, catalog và pinned tokenizer; giữ nguyên instructions để tách tác động projection. Vì input đã là wire v1, dùng _project_v2, không gọi lại canonical source projection. Raw text/span/ref, số structure entries, decoder alias roundtrip, descriptor expand/idempotence và input immutability đều kiểm. Network bị chặn.

Mẫu không có source survey hoặc identity final thực của run cũ. Actual Engine integration riêng bao phủ survey, review, identity và defer-for-fit. Những số trên không chứng minh canonical dispatch tự thân, không đại diện tổng token/cost/latency cả run và không chứng minh semantic/F1 improvement. Output schema không thêm field; chưa kiểm input mới với deployed provider/xgrammar.

## Kiểm local

- [tests.log](tests.log): 80 tests, **78 PASS / 2 skip**, 78,805 giây, 0 failure/error. Skip: thiếu historical survey pilot ledger; Windows volume không hỗ trợ symlink ở test fixture.
- Thêm module test_relocated_bindings: **4/4 PASS**; cùng invocation với fresh worker/profile tổng 10/10 PASS trong 115,106 giây. Dùng copied root thật, canonical source closure, local index/tokenizer; provider bị chặn. Bộ chính chạy lại fresh worker sau khi thêm assert profile v2/frozen token parity và đã PASS.
- 6 integration tests mới: positive canonical refs/final prediction, unbound positive reject/unresolved preserved, nested survey ref restore, double projection prevention/exact token count, legacy identity representation và summary final labels.
- Reviewer độc lập kiểm interim legacy projection digests 13/13 và descriptor expand/idempotence 12/12, tìm ra double projection đã sửa. Reviewer hết quota trước vòng chốt; không ghi đó là final independent sign-off. Main chốt bằng các kiểm local phía trên.
- Các lần test ban đầu lỗi fixture cũ đọc inline descriptor, chọn segment negative-only và tuple/list offsets; đã sửa fixture, không nới schema production. Final log phía trên là bản cuối.

[integrity.json](integrity.json): 17 protected old execution receipts hash không đổi; hai sealed packages inspect cho collect PASS; worktree hiện tại không được execute hai gói cũ. Active AST source closure 166 files có helper mới và hashes. Không gọi collect RPC, submit/upload/deploy hoặc reset grants.

## Chạy lại local

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_input_compaction_20261204.benchmark
.\.venv\Scripts\python.exe -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_compact_input_v2 pipeline_v2.experiments.context_manager_v2.tests.test_compact_input_integration
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_input_compaction_20261204.check_integrity
```

Inference/deploy và semantic comparison thuộc bước sau do user/AG chạy sau khi chốt package/phạm vi mới. Không tái dùng campaign f888… để áp code này. Các kế hoạch query/attribution vẫn riêng, chưa triển khai trong P9.
