# Khôi phục vector shard local và tiếp tục selected10

Run `selected10-fresh-20261211` dừng tại dense_and_passages do thiếu vector shard local sau phục hồi ổ đĩa. Controller đã hoàn tất 13 requests/actions, 74.026 input / 2.772 output tokens, known cost $0.005981884. Tám embedding calls có receipts success, 561 input tokens, provider_seconds 1.281, billing Modal chưa xác định. Chưa gọi reranker.

Qdrant có đủ points nhưng code dense cần shard local để kiểm score. Plan preflight hiện chỉ kiểm inventory đã khai báo và Qdrant schema/count, bỏ sót shard chưa khai báo. Bản khôi phục dữ liệu dùng archive gốc từ Input Volume, xác thực base manifest SHA256 `7d14796aeb10e19f80c695306320a98da3693059d8fdd4aebdf77797a5590bea`, so từng file với inventory. Code và pins của run được giữ đúng bản đã chạy.

Nguồn là `coliee-cm4-runtime-input-v1`, environment main, `bundles/de64eae3bb02e06dac9b6b58/bundle.tar`, tham chiếu từ bundle `7f705375360e7e5683b6ff7c`. Inventory có 12.992 file cho 6.496 schedule batches / 415.693 passages. Local thiếu 9.022 file, 3.101.790.666 bytes. Script local `cache/restore_missing_vectors.py` chỉ ghi file thiếu sau kiểm hash, cuối cùng rehash toàn bộ inventory. `cache/verify_restored_dense.py` kiểm committed batch qua loader production và chạy lại 8 nhánh dense dùng attested query vector đã lưu, chặn controller/helper handles.

## Kết quả kiểm cuối

Đã khôi phục 9.022 file thiếu và thay một NPZ có sẵn bị hỏng, giữ bản hỏng trong cache/vector-corrupt-quarantine. Rehash 12.992 file PASS. Loader production kiểm 6.496 batch / 415.693 passages PASS, gồm metadata/fingerprint/ordered IDs/input hashes/NPZ hash/embedded identities/dimensions/finite/norm. Tám nhánh search dense thực tế đều status ok, model_requests 0. Docker Desktop trước kiểm dense bị tắt, đã khởi động lại, Qdrant container lên bình thường. Run drift trống, native giữ 13 requests/actions và không có in-flight/pending/active effect.

Bằng chứng tại cache/cm4-runs/selected10-fresh-20261211/VECTOR_RESTORE_VALIDATION.json, cache/vector_dense_validation_20261211.log và cache/dense_only_validation_20261211.log. Không provider inference/deploy hoặc mutation checkpoint trong lượt sửa. Các lượt kiểm bị ngắt/lỗi được giữ trong lịch sử công cụ, gồm import script sai mode, full-check gặp shard hỏng và kết nối Qdrant khi Docker tắt. Run hiện đủ điều kiện AG resume.

## Điều kiện trước khi AG tiếp tục

Codex cần xác nhận hoàn tất restore, đủ file/hash và loader validation, cả 8 nhánh dense PASS, drift trống, 8 receipts success và native không có in-flight/pending effect. Kết quả kiểm được ghi trong handoff. Chỉ dùng lệnh resume sau khi đủ các điều kiện này.

```powershell
Set-Location E:\Git\coliee-case-retrieval
.\.venv\Scripts\python.exe -B -m pipeline_v2.run status --run selected10-fresh-20261211
.\.venv\Scripts\python.exe -u -B -m pipeline_v2.run resume --run selected10-fresh-20261211
```

Wave giữ nguyên tám vector.json và tám lexical.json có seal. Code resume dùng lại các stage này và helper call IDs cũ. Báo cáo stopped wave ở runs/0001.json vẫn được giữ, wave tiếp theo có ordinal mới. Reranker và controller tiếp theo phát sinh usage mới theo cấu hình đã pin.

## Giám sát AG

Theo [hướng dẫn run](CM4_AG_SELECTED10_FRESH.md) và [quy trình giám sát](CM4_AG_MONITORING.md). Guard stop, cycle 3 / no-progress 6, controller cap 8500/1024 input/output mỗi request, tổng requests/tokens/cost unlimited. Dừng khi mismatch, unknown, nguy cơ gửi trùng hoặc lặp vô nghĩa đã xác nhận. Theo dõi full log/trace/checkpoints mỗi 30–60 giây, pause sau 3 transient physical attempts liên tiếp cùng request, kiểm phase/helper khi telemetry không đổi 120 giây. Pause đúng run bằng `python -B -m pipeline_v2.run pause --run selected10-fresh-20261211`, đối soát các call đã gửi, báo Codex trước resume sau lỗi.

Logs, ledger và receipts trong `cache/cm4-runs/selected10-fresh-20261211/`. Báo riêng chi phí lineage cũ cộng run mới, controller known total trước resume $0.011722314, giữ unknown Modal billing và bảy call cũ chưa collect. Partial, thiếu evidence và thiếu gold cần được báo rõ khi đánh giá chất lượng.
