# Q2.3d — Incremental Telemetry

Bàn giao 18/12/2026, giờ Việt Nam; test và benchmark cuối hoàn tất đêm 17/12.

Nhánh `codex/review-quality`, base `a6679419f57ec9d9f68bb8e7808c1594e885f041`; tài liệu main `6ec7817`, kiểm local 17/12/2026. Không merge main, không phụ thuộc hoặc chặn AG B2. Chỉ `cm4_modal_runtime/compact_profile_telemetry.py` đổi production; Main sở hữu fixture/benchmark/tests mới và báo cáo. Implementer triển khai; tester_advanced review state/cache/resume độc lập, chạy lại trên code cuối.

## Thay đổi

Collector native giữ cursor và RunState riêng trong RAM, đọc suffix events và cập nhật request mới/dirty. Kiểm riêng các manifest/attempt/response có thể đổi ngoài ledger, kể cả sau success; index retry directory một lần mỗi collect. Full recompute vẫn là oracle/fallback, dựng mới state từ raw native ledger để không cùng mắc lỗi stale Engine.state. Nguồn không đáp ứng contract native append-only dùng full fallback.

Cache gắn run/source, mode/version và transport; schema/trigger/header/anchor, metadata file, tuple guards và row-generation checksum phát hiện ordinary stale/corrupt/rollback. Không tin số lượng events đơn lẻ. Row cache tách khỏi object trả caller; không đếm lại request/retry/attempt. Late receipt/reconciliation và physical response vẫn giữ logical/physical/UNKNOWN riêng. [Invariants và giới hạn](INVARIANTS.md).

Không persist cache/cursor: process restart hoặc bỏ RAM cache luôn cold rebuild. Snapshot JSON atomic và checkpoint gốc Q2.3c không đổi; crash trước persist có thể để telemetry file cũ, nhưng không cho phép cursor mới bỏ qua nguồn. Cancel giữa cập nhật state/cursor xóa cache và re-raise; không giữ SQLite handle sau collect trên Windows. Không đổi Engine, Case Profile, selector/eligibility, model payload/schema, prompt/tools, admission, Source Gate, cost hoặc pins. Không thêm tokenize hoặc request.

## Kiểm thử

[Tester độc lập](INDEPENDENT_TEST_RESULTS.json): **64/64 PASS**, 24,088 giây, start/end hashes khớp code cuối. Gồm 15 test incremental, 9 Q2.3c, 19 Q2.3b và 21 local config/status/span. Q2.3c đi qua actual factory bốn mode, mock provider body, checkpoint lặp và restore. Tester tự tái hiện rồi kiểm lại các lỗi request membership, receipt, row None, tráo tuple/cross-run, old-generation rollback và Windows retry folder viết hoa.

[DIFFERENTIAL_TESTS.json](DIFFERENTIAL_TESTS.json) lưu **548 checkpoints khớp toàn bộ object** với fresh full oracle, gồm 492 checkpoint từ 3 seed × 4 mode × 41 bước. Các ca còn lại kiểm no-op/new suffix, late attempt/response sau success, native UNKNOWN→success reconciliation, manifest đổi/mất/hỏng/khôi phục, same-count prefix rewrite, DB rollback/truncate/replace, source/run/mode/transport/version/cache corruption, repeated checkpoint, disk snapshot lỗi, crash và same-process cancellation. Oracle đọc nguồn mới, không dùng cùng cached state với đường incremental.

[Delivery audit](DELIVERY_AUDIT.json) đối chiếu scope/hash cuối với test/benchmark; so output bằng **collector Q2.3c nguyên từ Git** ở cả bốn mode và giữ nguyên byte của native DB/manifests/attempt/response cùng payload/schema/provenance. Formatter fixture cấm tokenize. Không sửa artifacts lịch sử để làm số mới đẹp hơn.

Các lỗi/asset thiếu của Q2.3c được giữ nguyên: corpus Aqua-Gem `KeyError: text`, một reviewed-host recovery fixture đã tái hiện trên base và 6 compact-input integration methods thiếu tokenizer chat đúng pin. Không lặp lại bộ recovery 183 giây hoặc tải/thay tokenizer vì collector mới không đổi phần đó. Không coi các hạn chế kế thừa là PASS; xem báo cáo Q2.3c. Các finding trong phát triển và benchmark sơ bộ bị loại có ở [INITIAL_FINDINGS.json](INITIAL_FINDINGS.json).

## Benchmark

`benchmark.py` chạy subprocess riêng cho mỗi variant/kích thước, **100/500/1.000/5.000 events native thật trong fixture SQLite**. Một run_created và N−1 admissions; 10% admissions có physical attempt, một nửa có response. Không chuẩn bị campaign hoặc dùng corpus. Baseline là nguyên module Q2.3c từ Git; dùng canonical state đã apply thay StateView nên **không tính thêm deepcopy overhead cũ**, không thổi phồng speedup. Full oracle Q2.3d đọc native events lại chỉ để kiểm đúng ngoài timer; không dùng chi phí oracle mới nặng hơn làm baseline.

Mỗi kích thước có 10 checkpoint theo prefix, 3 no-op, 3 persist riêng; CURRENT thêm 3 cold rebuild và 3 single-event updates. Mỗi checkpoint được so full oracle. `history_events` là mốc N; `actual_events_min/max` phân biệt prefix và N+1..N+3 cho incremental update. CPU process và wall đo riêng, p50/p95 nội suy; RAM working set/peak toàn worker riêng, gồm fixture và allocator sau oracle, không phải allocation profile thuần. Windows CPU tick thô; không suy 0 CPU từ sample nhỏ. I/O counters được bọc trong timer ở cả hai variant, có overhead đo; không phải SLA live.

Kết quả cuối được tổng hợp trong [PERFORMANCE.csv](PERFORMANCE.csv), raw samples/checkpoint/hashes ở `measurements/`. Tổng tích lũy là tổng collect và persist của 10 checkpoints theo prefix, **không gồm fixture setup, oracle/assertion, process startup hoặc native Engine work ngoài collector**. Đếm riêng native suffix/source/anchor event records, manifest/attempt/response reads, metadata stats, derived rows verified và bytes ghi. Response file đọc hai lần là hai reads thật. No-op còn đọc hai anchors và header 100 byte, không báo tổng reads bằng 0.

| Events | Collect base p50/p95 ms | Collect incremental no-op p50/p95 ms | Cold rebuild p50 ms | Single-event update p50 ms | Persist hiện tại p50 ms |
|---:|---:|---:|---:|---:|---:|
| 100 | 86,8 / 88,7 | 20,9 / 21,4 | 122,6 | 27,3 | 5,6 |
| 500 | 700,7 / 702,8 | 106,7 / 107,1 | 617,0 | 105,1 | 13,1 |
| 1.000 | 1.402,3 / 1.411,3 | 205,1 / 210,5 | 1.221,7 | 204,7 | 24,9 |
| 5.000 | 11.783,3 / 11.838,1 | 973,0 / 1.011,3 | 6.345,4 | 1.067,0 | 114,3 |

| Events cuối | Collect + persist tích lũy base, 10 checkpoints (s) | Hiện tại (s) |
|---:|---:|---:|
| 100 | 0,571 | 0,290 |
| 500 | 3,676 | 1,283 |
| 1.000 | 7,741 | 2,414 |
| 5.000 | 60,966 | 11,066 |

Ở 5.000 events, warm no-op collect nhanh hơn khoảng **12,1×**, CPU p50 **11.718,75 → 968,75 ms**. Cumulative collect + persist giảm khoảng **5,51×** trong fixture. Process peak RAM **129,7 → 170,2 MiB** (tăng khoảng 40,5 MiB, có ảnh hưởng allocator/oracle). Mỗi no-op base đọc 4.999 manifests + 500 attempt files + 500 response reads = **5.999 content reads**; incremental còn **2 native anchor records**, 0 manifest/attempt/response reads, nhưng vẫn khoảng 19.996 metadata stat calls và 4.999 derived rows. Một single-event update đọc 1 suffix event + 1 admission source row + 2 anchors + 1 manifest; không tokenize.

Persist p50 5.000 events: base **124,1 ms**, hiện tại **114,3 ms**; code writer không đổi, không nhận chênh lệch nhiễu này là tối ưu persist. Cả hai ghi **3.585.750 byte/snapshot**, **19.717.608 byte** cho 10 checkpoints prefix. Cold rebuild 100 events chậm hơn baseline warm full collect; không che chi phí cold/RAM để chỉ báo warm savings. Đủ cải thiện đo được ở history dài và không sai output trong phạm vi đã kiểm, nên dùng incremental mặc định khi native guard hợp lệ; fallback full giữ nguyên cho nguồn không hỗ trợ.

Persist giữ nguyên toàn snapshot và số bytes; không có cursor cache trên disk. Metadata/guard scan, checksum/materialization, summary và persist vẫn O(N), nên toàn đường checkpoint **không phải O(1)**. Cold rebuild đọc lại nguồn và có thêm kiểm soát cache; không coi mọi tình huống đều nhanh hơn. RAM tăng do native RunState và derived rows cần được đọc cùng thời gian giảm.

## Bàn giao

API caller giữ nguyên `collect(engine, transport)` và `write_snapshot(path, summary)`; không thêm CLI/cấu hình hoặc sửa alias. Engine native đáp ứng guard được dùng incremental; `collect_full(engine, transport)` luôn khả dụng, cache không có quyền resume/evidence. Nếu writer/restore có thể bảo toàn toàn bộ stat metadata của file trong live process, phải cold rebuild/restart/discard cache; hiện không chứng minh phát hiện mọi preserved-stat copy/restore. Không sửa pins hoặc áp code mới lên run đang được AG pin bằng tay.

Lệnh tái hiện trong worktree (venv repo, CPU/mock):

```powershell
$py = "E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe"
$audit = "pipeline_v2/reviews/cm4_quality_q2_3d"
& $py -B "$audit/differential_probe.py"
& $py -B "$audit/benchmark.py" --sizes 100 500 1000 5000 --checkpoints 10 --repeats 3
& $py -B "$audit/delivery_audit.py"
```

Nếu benchmark bị gián đoạn, thêm `--resume` để dùng lại các capture đã hoàn tất và khớp production SHA, size, số checkpoint/sample. `BENCHMARK_PROGRESS.json` ghi phần đã hoàn tất; chỉ dùng PERFORMANCE/BENCHMARK_SUMMARY khi đủ tám capture của cùng code cuối. Một lần ngắt vì quota đã phục hồi theo cách này; không chạy lại các phần đã xác minh.

Không inference/GPU/service/retrieval mới/deploy/campaign thật hoặc thay pins. Không mở Q3 hay mốc tiếp theo. **Dừng sau Q2.3d.**
