# P3 — hạ tầng chuẩn bị nhiều query, chưa chạy model

> AG đã chạy lại57tests/12native-scriptedscenarios và chốt local; Codex đối chiếu currentbinding và scratchreceipts byte-identical. [Acceptance](../../reviews/cm4_citation_p3_budgetfix_20261127/ag_acceptance.json). Code/localpreparation đã chốt; paid/e2eprovider/quality chưa chốt, không tự chạy20jobs.

> AG phát hiện và Codex đã sửa bypass controller budget sau checkpoint runtime. [Budget repair report](../../reviews/cm4_citation_p3_budgetfix_20261127/REPORT.md), [AG_RUN hiện hành](../../reviews/cm4_citation_p3_budgetfix_20261127/AG_RUN.md):57unit+12native-scripted scenarios PASS,2freshlocalpreflights, independentacceptance. Không mở paid/full20jobs; rút lại suy diễn hard caps từ49tests/20previews. Solver snapshots và P2 stop disposition giữ nguyên.

> Cập nhật 27/11 theo lệnh “hoàn thành nốt P3/làm đi”: đã nối native adapter riêng cho hai arm và triển khai runtime staging, global reservations, recovery cùng evaluator diagnostic. [Report runtime](../../reviews/cm4_citation_p3_runtime_20261127/REPORT.md), [lệnh bàn giao](../../reviews/cm4_citation_p3_runtime_20261127/AG_RUN.md). P2 giữ `NOT_PASSED_CLOSED`; phần bên dưới là checkpoint hạ tầng ban đầu, không còn mô tả adapter hiện hành. Namespace preflight mới không cho provider execution; cohort/baseline/ngân sách/config phải chốt và prepare namespace mới trước inference. Không mở lại vòng sửa P2.

Người dùng giao chuẩn bị song song trong khi chờ kết quả P2 phase/context. Phạm vi này là manifest/cohort proposal, baseline snapshot, lifecycle offline và evaluator. Không sửa code hay namespace P2 đang chạy; không inference/deploy P3 và không mở full290.

## Đã có

- Package riêng `experiments/cm4_citation_p3/`: draft/inspect CLI, sealed manifest và source/code snapshot; runner local có executor injection, admission/result theo job, không resend uncertain work.
- Chọn cohort bằng hash-priority của seed+query ID, một query mỗi exact source hash; loại denylist và aliases cùng hash. Dùng inventory train có sẵn, không mở nhãn đáp án train để chọn. Metadata exposure giữ nguồn lịch sử và giới hạn mới/linked cases chưa kiểm đủ.
- Hai arm đề xuất trên cùng query IDs/candidate universe: `legacy_current_snapshot` và `citation_native_v2`. Baseline là nhánh legacy của code hiện tại đã sao chép, **chưa được chốt là baseline chính thức và không giả là toàn bộ hệ thống trước refactor**.
- Baseline origin có seal/hashes; draft mới dùng `--baseline-manifest` để giữ bytes cũ dù workspace treatment đã sửa. Import origin kiểm integrity snapshot mà không yêu cầu nó có infrastructure binding mới. Draft mới vẫn pin binding hiện tại. Không fallback workspace nếu baseline lỗi.
- Evaluator riêng: offline gold chỉ vào command evaluate; micro P/R/F1 dùng toàn cohort, gồm gold chưa retrieval/partial/unstarted. Output thiếu giữ null, không biến thành model negative; final_micro chỉ có khi đủ complete. Observed F1 là provisional, không là lower bound; recall lower chỉ dùng complete hoặc edges được ghi rõ đã khóa. Chi phí known/unknown/not-submitted tách riêng.
- Không cho claim superiority từ local fixtures, một arm hoặc incomplete/unconfirmed paired runs. Cần đủ sáu gates, execution-ready và paired confirmation; chênh lệch chỉ thuộc cohort đã khóa, không chứng minh general superiority.

## Proposal thực trên máy

Draft hiện hành `cache/cm4-citation-p3-infrastructure-draft-v2-20261127`: **10 query đề xuất/20 job planned**, 7.708 candidates, snapshot 145 solver Python files; seed `20261127`. Đây là số lượng đề xuất, chưa phê duyệt ngân sách/cohort.

Draft đầu `cache/cm4-citation-p3-infrastructure-draft-20261127` giữ nguyên làm lịch sử. Sau kiểm exposure, phát hiện `028933` đã được đọc như candidate case trong P1; đã bổ sung source IDs từ các packet P1/P2 vào denylist rồi tạo draft-v2 mới, không sửa cohort đã seal. Draft-v2 nhập lại baseline từ draft đầu. Các source IDs được dùng kiểm exposure; không dùng relation/prediction/gold để chọn ca.

Không gọi cohort này là clean holdout. M0 ledger là lịch sử; các liên kết vụ án/đọc ngoài ledger vẫn chưa kiểm đủ. Candidates không bị loại theo exposure hay gold; cả hai arm dùng nguyên universe và loại self-query khi thực thi.

## Những việc cố ý chưa kích hoạt

1. Chờ P2 real-model diagnostic và quyết định phiên bản citation/evidence cuối.
2. Chốt baseline candidate, số query, ngân sách, sampling/retrieval/config với người dùng/AG trước inference.
3. Nối adapter chạy native v2 trong package riêng/snapshot đã pin. Shared `context_manager_v2.live.runtime` hiện chưa nhận prompt-v2 đầy đủ; không tái dùng rồi silently fallback v1. **Adapter thật chưa triển khai trong phạm vi chuẩn bị này; default `run` bị chặn trước admission.**
4. Prepare final namespaces theo arm/query và kiểm tokenizer/receipt parity trước pilot thực. Draft hiện tại không phải runtime preflight model.

Local executor chỉ kiểm protocol; cap local kiểm chi phí đã phát sinh trước admission tiếp, không bảo đảm kích thước call chưa biết hoặc global budget native. Adapter thật phải reserve/enforce budget controller/embedding/reranker, giữ all failures/retries/unknowns và cả hai arm. Không dùng marker local hoàn tất để mở gates.

[Report/checks](../../reviews/cm4_citation_p3_20261127/REPORT.md), [cách inspect/reuse](../../reviews/cm4_citation_p3_20261127/PREPARE.md).
