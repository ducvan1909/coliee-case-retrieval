# Bàn giao bootstrap deploy tài khoản mới — chưa phải inference package

Chạy từ `G:/Git/coliee-case-retrieval`. Codex chưa chạy các lệnh deploy bên dưới. Đã xác thực chỉ đọc profile/workspace `ducvan122006/main`; chưa có controller3.8/reranker/CPU/input/state/owners ở lúc kiểm. Embedding hiện đã có, không deploy đè hoặc re-embed theo lệnh này.

## 1. Kiểm local và in đúng lệnh

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.configuration check --env-file pipeline_v2/.env
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_qwen38_controller_20261204.deploy_ag --preparation pipeline_v2/reviews/cm4_qwen38_controller_20261204/PREPARATION-0def8e20a8fceff3b66cb4d6.json
```

Wrapper kiểm210 source/config/tokenizer pins và frozen deployment snapshot, chỉ in3 lệnh controller/reranker/CPU. Env được bootstrap theo SDK profile đã chọn, bỏ stale token pair; không activate profile toàn máy. Nếu hash/source/config đổi, dừng và chuẩn bị successor, không sửa seal.

## 2. AG thực hiện deploy, không gọi model

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_qwen38_controller_20261204.deploy_ag --preparation pipeline_v2/reviews/cm4_qwen38_controller_20261204/PREPARATION-0def8e20a8fceff3b66cb4d6.json --execute
```

Lệnh chỉ deploy controller `coliee-qwen38-27b-fp8-l40s`, reranker hiện hành và CPU `coliee-cm4-configured-qwen38-v1` bằng snapshot đã freeze. Không submit case, smoke, tạo grant hoặc sửa old owner; deployment có thể tạo app/cache/volume/dict cần thiết trên tài khoản mới. Không dùng `run_ag` của historical replay để chạy code mới.

## 3. Gate tiếp theo cần evidence thật

- AG chạy GPU load/VRAM/schema smoke hữu hạn theo kế hoạch G1 khi packet/cap smoke được freeze. Remote `Qwen.inspect_runtime` có thể cung cấp model/revision/image/tokenizer assets/context/output/non-thinking/VRAM; gọi method này là GPU load có chi phí, **không phải kiểm local hoặc read-only miễn model load**.
- Thu actual controller/embedding/reranker/CPU IDs và deployment source receipts. Profile hiện có IDs `null`; không điền ID suy đoán, không copy tài khoản cũ hoặc sửa frozen snapshot in-place.
- Pin runtime/tokenizer/decoder source của reply phải khớp model profile. OOM/incompatibility thì giữ receipts và trả Codex chuẩn bị successor; không fallback3.6 hoặc đổi GPU/caps theo ý AG.
- Input/state mới chưa có corpus/index/snapshot. Không reuse volume path/archive ID ở vanmmm400. Cần upload/verify dataset/index/base archive trên ducvan122006 trước case admission; overlay nhỏ không thay thế full base archive.
- Seal execution successor riêng sau binding. E1 cần frozen paired packet manifest mọi nhóm; E2 cần case list/caps cố định và bắt đầu trước survey. **Các artifact/caps execution này chưa được phát hành trong bootstrap này.** Không tự gọi inference/full pilot hoặc nâng allowance từ tài liệu deploy.

Recipe/import/local tests PASS không phải GPU_READY, không chứng minh F1 hoặc chi phí3.8 tốt hơn. Lưu đủ deployment logs và mọi failure/retry, không xóa trạng thái để chạy lại cho đẹp.
