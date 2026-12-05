# Runtime CM4 hoàn toàn trên Modal — chuẩn bị code ngày 29/11/2026

**Đã viết hạ tầng để chuyển host CPU, Qdrant, retrieval, đọc nguồn và native solver lên Modal. Chưa upload, deploy hoặc chạy Linux/Modal.** Đợt AG đầu chỉ dựng dữ liệu và replay bốn query với embedding đã có, không gọi model. Lệnh cụ thể: [AG_RUN.md](AG_RUN.md).

## Thay đổi

- `experiments/cm4_modal_runtime/bundle.py`: chọn dependency roots, inventory/hash, archive và giải nén có containment; giữ nguyên dữ liệu/JSON/seal Windows. Thêm dependency pilot manifest còn được V2 compatibility guard đọc; không bỏ guard để chuyển máy.
- `runtime.py`: preflight và replay trên Qdrant cùng container; project duy nhất đường dẫn attestation được khai báo trong memory. Native dùng child process cô lập, IPC chờ checkpoint trước provider effect.
- `effects.py`: attempt trước call, call ID sau spawn, raw trước trả kết quả; commit thất bại không spawn, unknown không resend, query của embedding parent đang dở bị chặn.
- `native.py`, `worker.py`: fresh Linux spec, finite budget và campaign lineage, function/model/source/code pins, raw capture và engine hiện hành. Import từ bundle bằng `python -I -B`, không sửa frozen worker cũ. Spec mặc định không cho provider execution.
- `cli.py`: prepare/pack local; explicit upload, submit CPU rehearsal và collect cùng call ID. Không tự gọi API remote khi import.
- `deployments/modal_cm4_runtime/app.py`: CPU app mới `coliee-cm4-full-runtime-v1`; 4 core, RAM 16 GiB, scratch 100 GiB, một container, không GPU/warm floor. Atomic global owner và persistent native grant bảo vệ khỏi hai deployment cùng chạy/reset allowance.
- `qdrant_service.py`: Qdrant 1.20.0 sidecar trên loopback; restore từ checked vector cache, full ID/payload/vector/count verification; snapshot cloud đã hash để dùng lại. Không re-embed corpus.
- `checkpoints.py`: SQLite online backup từ scratch, exclude lock DB/WAL/journal, manifest generation + content-addressed blobs trên State Volume. Restore không dựa stale LATEST pointer hoặc tự rewind khi checkpoint cuối hỏng.

Ba model GPU vẫn là các dịch vụ Modal hiện có, giữ nguyên pin/prompt/schema và câu hỏi viện dẫn. Dữ liệu retrieval chạy cùng CPU worker, không gọi về Qdrant hoặc ổ đĩa máy local. Việc đưa host lên cloud chưa chứng minh giảm chờ cấp GPU, wall time hoặc billing.

## Kiểm tra đã chạy

**26 test local PASS**: 14 test migration mới, 9 test local vector adapter và 3 regression attestation/recorded search. Kiểm unsafe Windows/POSIX paths, archive link, inventory/hash, SQLite backup hai DB, exclude lock, checkpoint cuối incomplete, commit failure trước spawn, spawn gap không resend, same-call result/raw, blocked parent embedding, default provider disabled, pin/budget/lineage không được đổi.

Syntax parse **13 file Python**, import CPU app với SDK **Modal 1.5.3**, CLI help và isolated worker help đều PASS; đã kiểm cú pháp `modal deploy -m` bằng help SDK hiện hành. Không gọi deployment/hydration/provider từ các kiểm tra này.

Audit chọn **46.419 file / khoảng 12,35 tỷ byte (~11,50 GiB)**, đủ **42 đường dẫn dependency** được kiểm riêng (V2 upstream/pilot/receipt/tokenizer). Không chọn evaluator metadata, label/gold data hoặc `.env`. Đây là audit danh sách dependency, **chưa phải full bundle hash/packed archive**. Chi tiết [validation.json](validation.json).

Đã hash lại **112 file gw3 và 5 source gốc** theo checkpoint trước tối ưu local; tất cả giữ nguyên. Không sửa full corpus vector/index proof, source offsets, old request receipts, c3full events hoặc unknown accounting.

Một lượt tạo preview full-hash local đã được ngắt trước khi ghi manifest để bổ sung dependency pilot còn thiếu. Chưa có archive hoặc namespace seal mới từ lượt đó, không coi nó là PASS. Chuẩn bị lại bằng lệnh AG sau khi code đã chốt; output hiện có sẽ không bị overwrite. Hash/pack CLI có progress theo file/byte và kiểm dung lượng đĩa.

Implementer/tester độc lập đã hỗ trợ kiến trúc, portability và checkpoint review ban đầu; phát hiện lỗi chưa close SQLite backup đã được sửa và kiểm lại. Hai agent hết quota trước khi hoàn tất native code; Main hoàn tất code và chạy bộ test cuối. Không gọi đó là independent review end-to-end của bản native mới.

## Những điều chưa được chứng minh hoặc chưa bật

- **Chưa actual image build, upload, cloud Qdrant restore hoặc replay trên Linux.** Package/system dependencies, RAM/disk và CPU timing cần kết quả AG thật; test local không thay thế các bước này.
- **Chưa chạy GPU/native job trên cloud**, chưa P/R/F1 hoặc đánh giá suy luận. Bước đầu model calls/tokens phải bằng 0.
- **Không resume c3full**: embedding đang unknown vẫn là unknown; copy sang Linux không giải quyết receipt/call ID thiếu. Cjson1 cũng giữ unknown/campaign floor.
- Bốn gw3 item mới được dùng làm oracle/replay; **chưa import vào live HiddenCache** vì binding cũ chứa đường dẫn/code key Windows. Không gửi lại bốn query chỉ để thử migration.
- Native entrypoint hiện chạy engine tuần tự, chưa nối publish consumer của `cm4_gpu_schedule` vào engine cloud. Code scheduler/cache vẫn giữ trong bundle, không bị xóa hoặc thay nghĩa evidence delivered/assessed.
- Native fresh-case execution là API được chuẩn bị, không phải tự cho chạy lại án đang dở. Spec/config yêu cầu chọn rõ fresh restart; chưa tạo launch config này, AG_RUN không có lệnh gọi native. Trước run model cần kết quả rehearsal và quyết định protocol unknown/cache reuse cụ thể.
- Function Modal có giới hạn execution 24 giờ, dù host poll cùng call không đặt deadline. Preemption/timeout/OOM vẫn có thể tạo unknown; global lease/checkpoint giữ để đối soát, không tự retry/resend hoặc giải phóng owner khi lỗi.

## Bàn giao

AG thực hiện [AG_RUN.md](AG_RUN.md): test → pack mới → deploy CPU app → upload bundle → submit đúng một CPU rehearsal → collect cùng call → gửi báo cáo rồi dừng. Không redeploy ba GPU model hoặc đổi scaler. Lỗi image/dependency/restore/parity là blocker để sửa, không nới proof/model/prompt cho qua.

Kế hoạch, nguồn kỹ thuật và các gate: [CM4_ALL_MODAL_RUNTIME_20261129.md](../../docs/plan/CM4_ALL_MODAL_RUNTIME_20261129.md). Tài liệu Modal/Qdrant hỗ trợ thiết kế, không chứng minh triển khai thành công.

Lệnh local đã chạy:

```powershell
.venv/Scripts/python.exe -B -X utf8 -m unittest pipeline_v2.experiments.cm4_modal_runtime.tests.test_runtime pipeline_v2.experiments.cm4_gpu_schedule.tests.test_local_fast pipeline_v2.experiments.cm4_gpu_schedule.tests.test_compute_adapters -v
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_all_modal_20261129.validate
```
