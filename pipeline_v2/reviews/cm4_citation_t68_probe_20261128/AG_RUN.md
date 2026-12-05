# AG — probe riêng request68, một call, 28/11/2026

> **Đã thực thi đúng1call: received_stop/230output, raw/schema hợp lệ; không tái hiện length. Không chạy lại lệnh run bên dưới.** [Kết quả actual và audit](../cm4_citation_t68_probe_actual_20261128/REPORT.md). Giữ admission/results, không tự gửi thêm probe hoặc resume native run.

Chỉ chạy một probe trên payload lưu từ request68 của `cache/p3c3`, candidate047054. Giữ model/prompt/cap1.024; input dự kiến6.717. Không survey, embedding, Qdrant, reranker hoặc dispatch action. Raw provider result/text phải được lưu trước khi transport từ chối finishlength. Không sửa production, snapshot hoặc run cũ.

Namespace mới ngắn: **cache/t68p1**, đã chuẩn bị local; không prepare lại namespace có sẵn. Một request này dùng1trong64controller requests còn lại của trần gốc, không tự tăng budget hoặc retry. Codex không gọi inference/deploy; AG/user thực thi lệnh run dưới đây.

## Trước khi gọi model

Tại G:\Git\coliee-case-retrieval, kiểm profile là **aitestvip1**. Script run hydrate read-only và kiểm frozen controller function `fu-sCh7xIUzGXV26SRHi0gRBi` trước admission. Không deploy hoặc thay model/pin nếu không khớp.

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -X utf8 pipeline_v2/reviews/cm4_citation_t68_probe_20261128/probe.py inspect --run-dir cache/t68p1
```

Inspect trước run phải cho thấy prepared/0admission, input6717/cap1024, source/binding khớp. Nếu mismatch hoặc đã có admission/result: dừng, báo lại; không xóa file hay gửi thêm call.

## Gửi đúng một probe

```powershell
.venv/Scripts/python.exe -X utf8 pipeline_v2/reviews/cm4_citation_t68_probe_20261128/probe.py run --run-dir cache/t68p1
.venv/Scripts/python.exe -X utf8 pipeline_v2/reviews/cm4_citation_t68_probe_20261128/probe.py inspect --run-dir cache/t68p1
```

Chờ cùng process/call, không host GPU deadline và không kill/rerun. Có admission thì không submit lại trên namespace này, kể cả pending/unknown/failure hoặc raw/result chưa đủ. Không tự thêm probe thứ2 hoặc tăng outputcap. Nếu bị ngắt giữa chừng, giữ admission/callID và gửi báo cáo để quyết định cách kiểm cùng call, không gọi run lần nữa.

## Cần báo lại

- Status, request/callID, finish_reason, input/output tokens, provider latency và transport elapsed; unknown nào giữ riêng, không coi bằng0.
- Raw result/text đã ghi chưa, file path/hash; nếu length: phần đầu/cuối output và vị trí trường/array đang viết nếu nhận diện được. Không sửa hoặc thi hành JSON thiếu.
- Nếu stop: kiểm JSON/schema chỉ để chẩn đoán; không commit candidate decision hoặc cập nhật prediction từ probe này.
- Chi phí cộng dồn trước probe:136controller+2embedding+1reranker,759.277input/27.355output; componentlatency3.769.881,443040ms (controllerprovider+embeddingRPC+rerankerelapsed). Cộng usage probe, kể cả lần lỗi; không dedup theo historical requestID.

Fidelity: literal payload và rendered prompt khớp frozen hashes; schema là object/canonicalhash từ saved manifest. RawRPC schema serialization/key order cũ không lưu, nên không khẳng định byte-for-byte decoder replay hay output mới chắc giống lượt68. Một lần stop không chứng minh truncation đã được khắc phục; một lần length sẽ cung cấp raw diagnostic còn thiếu.
