# Tối ưu retrieval local — 29/11/2026

**Bản thử cuối chạy 4 query trong 9,101 giây khi dữ liệu đã vào cache.** Phép so với baseline cũng đã ấm cho thấy mức cải thiện quan sát được khoảng **12,3%**. Chưa có căn cứ cần chuyển retrieval lên Modal ở bước này.

Đã dùng đúng bốn query và query embedding thật từ `cache/gw3`, đọc Qdrant local. Không gọi model/provider/deploy/scaler; token mới bằng 0. Không đọc gold hoặc đánh giá chất lượng toàn án. Bản tối ưu là adapter tùy chọn, chưa bật trong native worker hoặc sửa namespace đã seal.

## Kết quả đo

| Lượt | Khởi tạo session, tách riêng | Retrieval + chuẩn bị passage cho 4 query |
|---|---:|---:|
| Lịch sử gw3 | Không dùng để suy ra | 100,058 giây |
| Baseline đầu lượt kiểm này | Chưa ghi được | 48,962 giây; chỉ chấp nhận profiling/hybrid parity |
| v1b, optimized đầu | 33,243 giây cho cả phiên | 18,729 giây |
| v1b, baseline sau đó | Dùng chung phiên | **10,892 giây** |
| v1b, optimized tiếp | Dùng chung phiên | **9,556 giây** |
| Bản cuối, baseline đầu | 49,970 giây cho cả phiên | 22,652 giây |
| Bản cuối, optimized tiếp | Dùng chung phiên | **9,101 giây** |

Mỗi variant bắt đầu bằng vector cache riêng, dùng chung session đã kiểm index. Không flush OS/Qdrant page cache. Những con số giữa các phiên bị ảnh hưởng rõ bởi trạng thái cache đĩa và SQLite; không gọi 100 → 9 giây là tăng tốc do code. So sánh đã ấm v1b là một quan sát nhỏ, chưa phải kết quả thống kê hay bảo đảm cho query mới. Bản v1b và bản cuối chỉ khác việc giải phóng tham chiếu Future/array để giữ giới hạn buffer chính xác hơn.

Trong phép so đã ấm, thời gian kiểm kết quả dense giảm **3,691 → 2,739 giây**; gọi Qdrant là **2,036 → 1,944 giây**. Bản cuối optimized ghi Qdrant **1,855 giây**, kiểm dense **2,553 giây**, query vector **2,558 giây**. Các bước còn lại gồm guard, fusion, đọc passage, fallback theo case và đối chiếu oracle của harness.

Khởi tạo/kiểm index vẫn mất **33–50 giây mỗi tiến trình mới**, ngoài thời gian pha retrieval. Lượt query đầu khi dữ liệu chưa vào cache có thể chậm hơn nữa. Chưa tối ưu phần khởi tạo này và chưa đo toàn bộ 16 need còn lại. Vì vậy 9,1 giây không phải thời gian từ lúc khởi động một job mới.

## Thay đổi đã thử

File mới [local_fast.py](../../full_search/local_fast.py) cung cấp `FastScheduleVectors` và `FastAttestedSparseHybridSession`:

- Nạp, hash và đọc archive NPZ bằng hai worker; SQLite và kiểm metadata vẫn ở thread chính.
- Thay LRU 32 shard bằng cache giới hạn theo byte; mặc định 128 MiB cho các array/buffer được quản lý. Có reservation cho các lượt nạp đang chạy và bản sao vector trả ra. Đây không phải giới hạn RSS toàn tiến trình.
- Mỗi lần dùng lại shard vẫn đọc và kiểm hash raw/meta; thay đồng thời raw và metadata sau khi cache cũng bị phát hiện. Array cache chỉ đọc, output là bản copy.
- Giữ nguyên tìm exact, cap, loại query case, chuẩn hóa vector, kiểm điểm, fusion, thứ tự candidate, model và source/hash/byte offsets.
- Ghi telemetry cho cache, đọc file, thời gian metadata và buffer. Bản cuối đọc 274.354.794 byte raw/meta, 394 shard load và 5 cache hit; peak buffer được quản lý 133.650.400 byte dưới cap 134.217.728 byte. Thời gian worker cộng dồn có chồng lấp, không phải wall time.

Profile ban đầu ghi 399/399 shard miss. Trong 14,301 giây kiểm dense, `get_many` metadata chiếm 10,532 giây; `get_batch` chiếm 3,241 giây, trong đó hash NPZ 1,892 giây. Đã dừng trước việc mở rộng sang cache metadata/tokenizer vì local đã ấm khoảng 9–10 giây cho bốn query; tránh tăng độ phức tạp khi chưa cần.

Adapter SHA256: `5c1354519d66b1998cb64ee54fd534308b0a022e7ea970aacb61d6bc43c6e085`.

## Đối chiếu và kiểm thử

Final benchmark: **4 baseline + 4 optimized PASS**. Candidate/order/score của các channel và hybrid, coverage, query vector provenance, nguồn/hash/offsets và thứ tự/nguyên văn document đưa reranker khớp. Giữa các variant trong cùng phiên, toàn bộ phần chuẩn bị ổn định khớp chính xác.

Đối chiếu lịch sử phát hiện sai số khoảng 1,8e-15–3,6e-15 ở một số `origins.score` của fallback `case_local`/`passage_bm25`. BM25 hiện cộng theo `set(analyze(query))`, nên thứ tự cộng float có thể khác giữa tiến trình. Harness lưu từng giá trị và chỉ cho sai số tối đa 1e-12 tại đúng trường fallback này; không nới kiểm score của dense, candidate, passage, source hoặc provenance. Documents và thứ tự passage vẫn khớp. Không sửa BM25 hoặc oracle để che sai biệt.

Main chạy **12 test PASS**: 9 test adapter mới và 3 test attestation/recorded search hiện có. Tester độc lập kiểm lại bản cuối, gồm cache hit, bản sao output, thay raw/meta, missing/duplicate ID, norm/shape lỗi, budget nhỏ và ép eviction. Không còn lỗi chức năng được xác nhận.

Đã hash lại **112 file gw3 và 5 source gốc**, tất cả không đổi. `hybrid.py`, query attestation, runtime/index proof và scheduler CLI cũ giữ nguyên. Hai provider unknown cũ không bị resend, recovery hay reset budget.

## Những lượt kiểm bị dừng

Giữ cả hai lỗi harness trong artifacts:

1. Baseline profiling đầu thiếu fallback theo case, nên chuẩn bị passage của query đầu không khớp; hybrid vẫn khớp cho cả bốn. Đã bổ sung cùng `SourceToolsSession.search_case(..., limit=2)` như runner thật. Không dùng lượt này để nghiệm thu full preparation.
2. `benchmark_v1.json` dừng sau query đầu do so chính xác sai số float của origin BM25 lịch sử. Đã thêm chẩn đoán từng path và dung sai hẹp nêu trên; `benchmark_v1b.json` và `benchmark_final.json` đạt. Không thay oracle.

Tổng **25 query local** gồm cả các lượt bị dừng: 4 profiling + 1 v1 + 12 v1b + 8 final. Tất cả dùng embedding có sẵn; **0 provider call, 0 token mới**. Lượt v1 có số đo init 33,562 giây nhưng chưa lưu tổng pha bị dừng; không coi thời gian thiếu này bằng 0.

## Cách dùng và bước tiếp

Giữ local ở bước tiếp theo; chưa có bằng chứng cần trả thêm chi phí hoặc nạp lại index trên Modal để giải quyết pha đã ấm khoảng 9–10 giây. Nếu workload mới vẫn chậm, đo khởi tạo, query chưa ấm và metadata trước khi so worker CPU trên cloud.

Để dùng adapter trong một run mới, caller chọn `FastAttestedSparseHybridSession`. Trước khi bật scheduler/native phải thêm hash `local_fast.py` vào code binding của namespace mới. Descriptor implementation kế thừa vẫn mô tả thuật toán gốc; không được coi nó đã bao cả adapter mới. **Chưa tích hợp mặc định, chưa chuẩn bị run GPU mới hoặc resume c3full.** Không chạy lại bốn query đã có cache chỉ để bật adapter.

Benchmark có thể chạy lại bằng một output mới, chỉ đọc Qdrant local:

```powershell
$benchStamp = Get-Date -Format 'yyyyMMdd-HHmmss'
.venv/Scripts/python.exe -B -X utf8 -u -m pipeline_v2.reviews.cm4_local_retrieval_20261129.benchmark --variants baseline optimized baseline optimized --workers 2 --output "pipeline_v2/reviews/cm4_local_retrieval_20261129/benchmark-$benchStamp.json"
```

Kiểm thử đã thực thi:

```powershell
.venv/Scripts/python.exe -B -X utf8 -m unittest pipeline_v2.experiments.cm4_gpu_schedule.tests.test_local_fast pipeline_v2.experiments.cm4_gpu_schedule.tests.test_compute_adapters -v
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_local_retrieval_20261129.validate
```

Evidence: [validation.json](validation.json), [benchmark_final.json](benchmark_final.json), [benchmark_v1b.json](benchmark_v1b.json), [baseline_first_observed.json](baseline_first_observed.json), [baseline_binding.json](baseline_binding.json). Benchmark gắn hash adapter riêng; validation đối chiếu byte với artifacts trước sửa. Kiểm protocol/parity này không đánh giá suy luận viện dẫn hoặc chất lượng COLIEE.
