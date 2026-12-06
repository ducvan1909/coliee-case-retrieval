# Replay Qwen3-Reranker-4B trên retrieval run mới

## Sửa handoff deploy module — 06/12/2026

AG dừng trước deploy/model vì lệnh cũ dùng file mode đăng ký bare `modal_app`, không có trong image layout `/root/pipeline_v2/...` với `include_source=False`. Đây là lỗi lệnh Codex bàn giao. Đã sửa `deploy -m pipeline_v2.experiments.cm4_reranker_compare.modal_app`; kiểm bằng metadata importer SDK và subprocess isolated chỉ có hai file đóng gói. Hai regression mới cùng20testscũ PASS (22tests). Sửa ghi stdout/stderr qua Tee trên PowerShell5.1. Seal/tài liệu cũ giữ nguyên byte tại `pre-module-fix/68d5c45c953b94e1/`; READY mới chỉ supersede khi chưa có campaign/execution local. Worker/input hashes và allowance giữ nguyên. AG phải recheck live state; báo cáo appstasks0 trước đó là snapshot, không phải xác minh hiện tại. Codex không deploy/inference; cloudstartup vẫn chờ AG.

Ngày 06/12/2026. Codex chuẩn bị local; AG deploy và inference. Không đổi deployment/pipeline hiện hành. Kết quả chất lượng 4B: **chưa chạy**.

Nguồn: `cpu-qwen38-053591-paired-20261205-01`, bundle `7f705375360e7e5683b6ff7cba1748832bb260c4f0df9826281cef2349dcc8ae`. Audit nguồn: `../cm4_paired_fresh_audit_20261206/REPORT.md`. Có 22 search query, 1.643 scored passages, pool50/top10passages. Baseline union shortlist giữ2/4 file gold. Đúng search query paragraph[20] không có hai candidate case thiếu trong pool: thay reranker không khôi phục candidate case vắng mặt ở query đó.

Thiết kế giữ nguyên prepared query/documents/order, source hashes/UTF-8 spans/refs, instruction và cap8192, tie-break `(-score, case_rank, hit_ref)`. Gold chỉ dùng evaluator. Baseline lịch sử0.6B BF16 batch8; treatment4B BF16 batch1 trên L4, revision4B `22e683669bc0f0bd69640a1354a6d0aebcfeede5` xác minh từ Hugging Face API. Khác batch có thể gây sai số số học; hai request parity phải tái tạo baseline top10 trước treatment. Không thay batch sau khi nhìn kết quả.

Allowance AG: 1 tokenizer inspector (không model forward), 2 scoring parity0.6B, 22 scoring4B; tổng tối đa25 remote method calls. Hai request4B đầu là smoke, chọn bằng token lengths thực4B, tính luôn vào22. Không retry, tuning hay repeated timing trong allowance này. Chi phí startup/weights/download/idle và call lỗi vẫn phải đối soát; latency pilot không phải benchmark lặp độc lập.

Local checkpoint có đầy đủ descriptors nhưng thiếu22 prepared blobs. `recover_inputs.py` chỉ đọc exact sealed blobs từ source state volume, kiểm size/SHA trước khi bổ sung cache. Không dựng lại thứ tự request từ scored passages đã sort, không sửa descriptor/seal. Đường fetch này không deploy/inference hoặc ghi remote.

Đầu ra: exact input package; source/baseline verification; app isolated; campaign receipts; per-query rank/top10 deltas; gold coverage; blinded passage union để review. Protocol/hash PASS không chứng minh authority đúng ngữ nghĩa hoặc COLIEE F1 tăng. Một query case chỉ cho kết luận pilot.

Xem `VALIDATION.json` và `READY.json` cho kết quả local cuối cùng và source pins; `AG_RUN.md` cho lệnh. Không diễn giải report chuẩn bị này là remote GPU pass.

## Nghiệm thu local

20unittest PASS (14contract/transport +6actualfrozeninput). Actualextract sau kiểm query/source/support giữ binding `96efbe26e200cadcea6ba06e75fb0d2d359ec6523d1079b100e1016d76fd3e46`,22requests/1643pairs; baseline shortlist tái tạo đúng. Reviewer độc lập kiểm literal candidate case sources/openrefs/spans và actual query strings; kiểm mô phỏng25calls trên actualpayload khôngprovider, paritymismatch0fourB, timeoutcollectsamecall, canonicalcampaignchặnnewoutputresend, partialkhôngqualityclaim. Không có blockerlocal còn biết.

Giới hạn: chưa xác minh deployment/GPUfit/scoreparity4B thực tế. Gói chỉbatch1, chưabatchtuning hoặc benchmark timing lặp. Telemetry có peakVRAM và whole scoreseconds, chưa CUDA-event/NVMLutilization. Local campaign marker không phải remote multi-machine fence; AG chỉ một operator/check-out, khôngcopy/xóamarkerđểrerun. Không tự migrateproduction. Chưa có nhãn semantic hay số đo4B để kết luận tốt hơn0.6B.
