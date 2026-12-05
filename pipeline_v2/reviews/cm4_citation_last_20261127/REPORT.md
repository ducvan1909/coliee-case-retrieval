# Bản thử cuối — đã chuẩn bị local, chưa inference

> **Checkpoint model run mới:** AG đã hoàn tất18requests/6pairs; [audit actual](../cm4_citation_last_results_20261127/REPORT.md) xác nhận stop_rule xảy ra, vòng sửa P2 này đã đóng. Protocol/hostsummary đạt cho paths thực chạy, source reasoning chưa nghiệm thu. Phần dưới giữ báo cáo local trước inference.

Đã triển khai packet tự động và summary host theo lệnh người dùng. **97/97 local checks PASS**, tokenizer thật fit, namespace mới có0providerrequests. Model thật chưa chạy; không claim semantic/F1 hoặc mở P3/full290. [Kế hoạch](../../docs/plan/CM4_CITATION_LAST_TRIAL_20261127.md), [AG run](AG_RUN.md), [local validation](local_validation.json), [token preflight](token_preflight.json), [namespace preflight](preflight_validation.json).

## Thay đổi thực tế

- Collector generic trong package mới lấy nguồn thật theo A anchor/support và B hits đã approved, không hardcode kết luận/đoạn theo case ID. Mở context cấu trúc và B literal pointer từ original A. Giữ refs gốc; giao supplement bằng UTF-8 gaps, có hash/offset/provenance và omissions rõ ràng.
- Q49 nhận phần sau reporter có Dubé para.9; Q56 nhận B[17]; Q39 nhận phần cuối B tới source extent. Đây là checks literal delivery, không gold identity adjudication.
- Auto context giữ trong cả review và **frozen final**. Model vẫn chọn role refs và label; context không tự rebind scope, refs final vẫn theo selected packet. Không thêm judge, schema vẫn5fields.
- Host query summary chỉ phản chiếu accepted counts/selected/unresolved/pending. `model_reason` và raw response/action vẫn giữ nguyên; không sửa lịch sử hoặc nói model prose đã được chữa.
- Một hook opt-in trong `passage_review.py`; các caller không có adapter mới giữ hành vi cũ. Host guard/runtime/evidence-manager modules khác giữ nguyên. Source binding đổi nên không dùng code mới resume run cũ; P3 baseline snapshot vẫn giữ bytes cũ.

## Vì sao fixed packet

Packet cùng toàn bộ navigation catalog vượt cap trong preflight đầu. [Log đầu](path_initial_unfit.log) và [log sau gap-only](path_navigation_unfit.log) được giữ, không có provider calls. Bản đầu còn có lỗi đọc kết quả của script khi thiếu query_conclusions ở early-stop; script đã sửa để giữ đúng incomplete status.

Bản chốt bỏ optional reads trong review của riêng trial này, giữ conclude/request-final/leave-pending. Evidence được giao tự động trước quyết định. Model có thể unresolved nếu thiếu căn cứ. Đây là controlled-packet native diagnostic, **không phải trial autonomous navigation**; evidence và catalog cùng đổi nên không tách causal effect.

## Kiểm đã chạy

94unit/regression+3nativeintegration=**97distinctchecks**,0errors/failures/skips. Native3test mất209,396s; regression94 mất22,104s. Kiểm nguồn thật/frozen retrieval, preview không làm received, receipt mới giao refs, sáu pairs/full58closure/outscope52/284, actual final payload có auto context, model reason giữ riêng, canonical pending/unresolved, completed/unknown không resend. Scripted labels chỉ để kiểm protocol.

Token/template thật kiểm **24 payload**:12candidate-list,6review,6identity-only; input **1.105–6.820**,6finals có51source rows kiểm bytes, outputreason240 mẫu tối đa99token. [Path captures](path_preflight.json) là local scripted payloads, không phải provider outputs. Không bảo đảm mọi model path/output hoặc remote decoder từ local PASS.

Tester hết usage limit sau khi tạo test; Main sửa các assertion phù hợp gap-union/compact wire view và chạy bản chốt. Không âm thầm đổi model tester, **chưa có independent final acceptance**. Implementer có compile/source smoke, không thay thế semantic review.

## Bàn giao

`cache/cm4-citation-last-auto-20261127`:6pairs/0providerrequests/0rawdelivery, first1134token, budget60/input8500/output1024, samecontrollerpin. Năm namespaces lịch sử khớp toàn bộ hash; P3 draft/snapshot hợp lệ,20jobsplanned. Không commit/push/deploy/inference bởi Codex.

[Criteria evaluation](evaluation_criteria.json) đã ghi trước actual inference, hash trong preflight receipt. Không đưa criteria/gold vào model. Disputed labels vẫn null. AG chạy một pass, báo mọi cost/error/repair/unknown và source use. Nếu vẫn lặp lỗi nguồn/fact, dừng vòng P2 này; không tự sửa prompt/thêm judge/đọc thêm một vòng nữa hoặc mở P3. Nếu đạt diagnostic cũng chưa là F1/unseen-query acceptance; P3 còn adapter/baseline/cohort/budget/config gates.
