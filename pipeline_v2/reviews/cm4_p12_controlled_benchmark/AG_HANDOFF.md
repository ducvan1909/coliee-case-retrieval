# Bàn giao AG — P1.2a Controlled Benchmark Tools

Kế hoạch hiệu lực: main `c0192668368a8f899c35a1af0424e387fe65e983`, `pipeline_v2/docs/plan/CM4_P12_CONTROLLED_BENCHMARK.md`. Triển khai tiếp nhánh `codex/p11-context-profiling` từ `06a79f0486c89540e814033f70d81ae7e0aeca34`. P1.1 đóng ở audit; chưa làm historical bundle builder/native adapter. AG chịu benchmark đầy đủ, Codex chỉ kiểm fixture và smoke nhẹ.

## Điều kiện chạy

Dùng checkout tooling đúng full SHA bàn giao và root output riêng, mới. Không ghi vào nguồn lịch sử, corpus, campaign hoặc worktree B2/B3. Khi B2/B3 đang tạo tải nặng trên cùng máy, chỉ lập kế hoạch và chờ tài nguyên rảnh; không can thiệp tiến trình khác. Không inference, retrieval thật, provider, deploy hoặc sửa production.

Review steady là phép đo chính. Khóa seed, cấu hình chuẩn, điểm chọn, thứ tự và repeats trước khi chạy. Tối thiểu 5 baseline repetitions mỗi điểm khả thi là đề xuất cho AG; smoke 1 repetition không phải benchmark đầy đủ. Giữ cả điểm UNSUPPORTED, unfit, lỗi và sai parity; không thay bằng điểm khác để có đường đẹp hơn.

## Chuỗi CLI Windows

Các lệnh dưới đây dùng placeholder; chọn point ID từ ma trận thay vì tự viết script. Tạo ma trận chỉ lập kế hoạch OFAT, không dựng tất cả fixture hoặc chạy tích mọi tổ hợp.

```powershell
$python = '<PRIMARY_REPO>/.venv/Scripts/python.exe'
Set-Location '<P12_TOOLING_CHECKOUT>'
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling matrix --help
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling matrix --output '<FRESH_MATRIX_ROOT>' --seed <LOCKED_SEED> --repeats 5
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling build-matrix --matrix '<FRESH_MATRIX_ROOT>/MATRIX.json' --output '<FRESH_FIXTURE_ROOT>' --points reference-review
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling validate-matrix --fixtures '<FRESH_FIXTURE_ROOT>/FIXTURES.json'
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling run-matrix --fixtures '<FRESH_FIXTURE_ROOT>/FIXTURES.json' --output '<FRESH_RUN_ROOT>' --points reference-review --repeats 1 --allocation
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling summarize-matrix --inputs '<FRESH_RUN_ROOT>/RUNS.json' --output '<FRESH_SUMMARY_ROOT>'
```

Lệnh run ở trên cố ý dùng 1 repetition và allocation riêng cho smoke. Sau smoke đạt, AG dùng --repeats 5 hoặc số đã khóa và chọn các group/point của ma trận đã khóa để build/run. Không chạy full default matrix chỉ để kiểm cài đặt. Ghi actual commands và đường manifest/report do CLI trả về; xem package docs/--help cho tên output và tùy chọn runtime cuối cùng.

## Cách đọc phép đo

Tách tạo fixture, tokenizer/Engine initialization, rebuild/sync, warmup và root prepare. Lấy wall/CPU không profiler làm baseline. Profiler/allocation là các bản sao độc lập; giữ overhead và signed unallocated residual. Exclusive attribution vẫn chịu callback overhead, không phải tỷ trọng production không sai lệch.

Phải đối chiếu mức dự kiến với event/candidate/evidence/span/token/fullness thực tế và phase/mode/outcome. Long history với active projection ổn định vẫn có request/receipt/usage tăng; đó là covariate cần báo. Long history và growing evidence/decisions/state là nhóm khác, không gộp đường tăng chi phí.

Context fullness là tỷ lệ token thực trên input cap cố định, không phải nhãn mục tiêu tự chứng minh thành công. Mức không đạt do policy/byte cap/menu/fit cần giữ UNSUPPORTED hoặc giới hạn suy luận. Không đổi model/policy/cap ngầm giữa các điểm.

CompileFrame cache được tạo lại mỗi prepare. Controlled steady warmup không chứng minh trạng thái process/OS cache lịch sử. Cold Review có thể không hợp lệ vì phải có lịch sử trước Review; không đổi tên resume thành cold. Kết luận chỉ áp dụng cho lớp/hook/backend/tokenizer fixture đã ghi, không ngoại suy savings live hoặc chất lượng COLIEE.

Khi có lỗi/parity failure, giữ artifacts và báo point ID, controls, actual metrics, seed, revision, command và exception. Không tự vá code/fixture, reset state hoặc bỏ điểm lỗi; trả evidence cho Codex. Dừng sau benchmark report theo P1.2b; chưa mở P1.3 telemetry hoặc tối ưu production.


## Ước lượng số lượt và dữ liệu thực

Ma trận mặc định có 31 điểm, không phải Cartesian product. Với 5 repetitions: tối đa 310 root prepares đo baseline+profiler; thêm allocation thành tối đa 465 root prepares đo. Steady warmups là thêm một prepare cho mỗi pass, báo riêng (upper bound bảo thủ 310 hoặc 465); validation là thêm một prepare mỗi điểm supported trong mỗi lần kiểm. Số thực giảm khi điểm UNSUPPORTED hoặc chỉ chọn subset.

Fixture construction và fullness tuning nằm ngoài các con số root đo ở trên; `fixture_setup_prepare_calls`, tuning attempts và partial failed setup ghi số thực. Smoke reference của Codex có 21 setup prepares, một điểm đo/1 repetition; đây không phải dự báo chi phí các mức 1.000–2.000 event. Provider/helper requests và cost bằng zero; chi phí CPU/RAM/wall của full benchmark chưa được xác định trước khi AG đo.

Giữ nguyên dữ liệu từng mẫu trong các report P1.1a được reuse và RUNS/SUMMARY của P1.2. Token trước fit là UNKNOWN nếu không có một điểm định nghĩa duy nhất; các lần count thực có input hash/byte count/return value được quan sát và giữ riêng. Không tạo thêm tokenize để điền con số còn thiếu, và không dùng token giả lập làm provider usage.


## Full SHA, kiểm local và checksum

Implementation SHA: `a5c202886db60c268a8b9b79ef285719dc1eafa8`. Delivery HEAD được ghi trong phản hồi bàn giao và gồm commit báo cáo sau implementation; các toolkit bytes giữ nguyên. Ghi `git rev-parse HEAD`, môi trường, seed và commands cùng kết quả AG.

Bản final có 11 controlled tests. Đã có vòng kiểm độc lập46 tests package trước gatefix cuối, rồi kiểm subprocess checksum/schemaINVALID trảexit2 saufix. Main chỉ đo một reference point/1pair+allocation, parity và nguồn bất biến PASS; chưa chạy fullmatrix. Xem REPORT.md/FIXTURE_VALIDATION.json để phân biệt các vòng kiểm với benchmark AG.

```powershell
& $python -B -m unittest pipeline_v2.experiments.cm4_p11_context_profiling.tests.test_controlled -v
& $python -B -c "import hashlib,pathlib; p=pathlib.Path('pipeline_v2/reviews/cm4_p12_controlled_benchmark/CHECKSUMS.sha256'); rows=[s.split('  ',1) for s in p.read_text().splitlines() if s]; bad=[n for h,n in rows if hashlib.sha256(pathlib.Path(n).read_bytes()).hexdigest()!=h]; print({'files':len(rows),'mismatches':bad}); raise SystemExit(bool(bad))"
```

Dùng checksum gói mới này, không manifest P1.1 cũ để kiểm các file CLI/measurement đã thay đổi hợp lệ. Chi tiết input/output nằm tại `pipeline_v2/experiments/cm4_p11_context_profiling/CONTROLLED_BENCHMARK.md` và `controlled.schema.json`. Nếu validate-matrix trả INVALID thì exitcode2; giữ JSON reason, không tiếp tục run. Lỗi/parity/unfit/UNSUPPORTED được giữ, summary không đưa chúng vào tốc độ hợp lệ.

Kết quả full benchmark thuộc AG; Codex chưa xếp hạng nguyên nhân hay đề xuất tối ưu từ một smoke. Dừng sau P1.2b report theo kế hoạch và chờ quyết định tiếp; không tự triển khai thuật toán hoặc telemetry production.
