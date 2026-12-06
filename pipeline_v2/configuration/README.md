# Cấu hình pipeline

Luồng fresh có cấu hình tập trung dùng `pipeline_v2.configuration`; new spec `cm4-configured-fresh-v3` giữ context hai phía và cảnh báo tiến triển riêng. Specv2 giữ shared writer context nhưng chưa bật thay đổi này; specv1 giữ policy cũ. Các gói lịch sử vẫn dùng exact source/config/receipts của chúng; không đổi chúng theo `.env` hiện tại.

## Chỗ cần sửa

| Muốn đổi | Nguồn cấu hình |
|---|---|
| SDK profile hoặc token auth trên máy | `pipeline_v2/.env` local |
| Chọn cả bộ cấu hình | `COLIEE_CONFIG` trong `.env`, trỏ tới entry JSON |
| Workspace/environment, app/class/method, volumes/owner store | `configs/runtime/current.json` hoặc entry JSON riêng cho target khác |
| Model/revision/tokenizer/runtime image/GPU/lifecycle | Entry `models.controller` tham chiếu `configs/models/controller-qwen38.json` (mặc định) hoặc profile3.6 đối chứng |
| Token caps, pool/review limit, survey và requested allowances | Entry `policy` tham chiếu `configs/policies/cm4-current.json` |
| Local Qdrant URL/ports, cache/workers | `resources` trong entry JSON; các override env bên dưới |
| Sidecar Qdrant trong container | `resources.sidecar_*` và `qdrant_binary`, tách khỏi URL của máy local |

`target.apps` là nguồn vận hành duy nhất của lookup. Các trường `app/modal_app` trong model profile giữ metadata tương thích artifact, không bắt buộc sửa chúng khi đổi tên app đích. Không sửa function ID trong Python: profile cho phép pin chưa bind (`null`); receipts của deployment thực sẽ bind pin cho execution mới. Pin đã có phải trùng receipt.

Ví dụ thêm vào `.env` local (không commit credential):

```dotenv
COLIEE_AUTH_MODE=sdk_profile
MODAL_PROFILE=ducvan122006
MODAL_ENVIRONMENT=main
COLIEE_CONFIG=pipeline_v2/configs/runtime/current.json
```

Với auth `token_pair`, khai báo cả `MODAL_TOKEN_ID` và `MODAL_TOKEN_SECRET` trong cùng một nguồn file hoặc process env. Không ghép hai nửa từ hai nguồn. `sdk_profile` loại stale token khỏi child env mà bootstrap quản lý; không thay shell hay SDK profile toàn máy.

Prepare mới chọn CLI → process env → file env → default. File env chỉ định tường minh mà thiếu sẽ lỗi. `MODAL_ENVIRONMENT` nếu có phải trùng entry target; không âm thầm ghi đè. Tất cả unknown key/type/range và profile/tokenizer paths không portable bị chặn.

Override env hỗ trợ: `COLIEE_QDRANT_URL`, `COLIEE_QDRANT_HTTP_PORT`, `COLIEE_QDRANT_GRPC_PORT`, `COLIEE_VECTOR_CACHE_MIB`, `COLIEE_VECTOR_WORKERS`. HTTP port sinh local URL đồng bộ; URL+port khai báo khác nhau bị từ chối. Docker Compose đọc hai biến host-port khi operator chủ động dùng cùng env-file; loader không tự chạy Docker. Host ports và sidecar ports là hai ngữ cảnh khác nhau.

## Các lệnh chỉ kiểm local

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.configuration check --env-file pipeline_v2/.env
.\.venv\Scripts\python.exe -B -m pipeline_v2.configuration freeze --env-file pipeline_v2/.env --output cache/my-resolved-configuration.json
```

`check` không import deployment/SDK, không xác thực online, không tải model. `freeze` ghi nội dung đã resolve, không auth secret, bằng write-once. Fingerprints model/policy/deployment tách biệt; đổi SDK profile local hoặc cache path không đổi model identity. Config fingerprint tổng vẫn phản ánh toàn snapshot.

API fresh: `configured.prepare_spec(...)` / CLI `python -m pipeline_v2.experiments.cm4_modal_runtime.configured prepare ...`. Đòi manifest/corpus/code đã kiểm, query ID, workdir và spec output tường minh. Luôn chuẩn bị với `allow_provider_execution=False`; không có implicit run/deploy. `configuration run -- ...configured prepare ...` truyền nguyên resolved snapshot vào child, không đọc lại alias `.env`/`current.json` khác. CLI `inspect` kiểm sealed spec mà không đọc `.env` mới.

API `finalize` trả record đã bind nhưng vẫn `allow_provider_execution=False`. Cấp quyền execution là bước riêng, cần receipts đủ bốn role, workspace/environment/function/source pins đúng manifest và grant một run cụ thể. Thư mục `deployments/configured_controller` / `configured_reranker` và CPU configured branch chỉ đọc explicit frozen deployment snapshot; import tạo recipe local, không deploy.

## Tương thích và giới hạn

- Run đã seal đọc snapshot của chính nó. Không đổi model/account, quota hoặc namespace của nó bằng env mới. Bind/launch khác phải là run/gói mới; run ID đã có config fence không được cấp grant thứ hai.
- Historical CLI M3/probe/retry vẫn giữ source và frozen JSON/validators của artifact cũ. Bootstrap `configuration run -- <M3 module> ...` là cầu nối **auth** cho các CLI đó, không sửa encoding/index hay settings đã seal theo profile CM4. Không dùng override model/Qdrant của profile CM4 để kỳ vọng thay một historical corpus plan.
- Embedding phải khớp encoding của vectors/index hiện có. Reranker phải khớp helper cache contract hiện có. Cấu hình đổi hai semantics này bị chặn trước provider; cần corpus/cache contract và evaluation riêng. Không re-embed hoặc rebuild index trong refactor này.
- Model mặc định cho configured run mới là Qwen3.8-27B-FP8, workspace `ducvan122006/main`; commit/tokenizer/template được pin thật. Tất cả function IDs trong entry hiện để `null`, bắt buộc bind receipt deployment mới trước execution. `runtime/qwen36-control.json` dành cho run đối chứng/rollback riêng; lịch sử3.6 không bị retarget. Kiểm local không chứng minh GPU load hoặc chất lượng COLIEE của3.8.
- Đổi state/owners volumes là đổi nơi lưu dữ liệu và fences; không có implicit migration/reset/adoption. Phải giữ hoặc chuyển state có kiểm chứng trước khi đổi storage của một run đang có.
- Không chuyển regex luật, source hashes, offsets, schema enums, historical IDs/receipts/grants sang default env động. `.codex` là cấu hình coding agent riêng.

Lượt tập trung cấu hình ban đầu chỉ sửa code/local; xem [báo cáo lịch sử](../reviews/config_env_implementation_20261204/REPORT.md). Lượt chuyển tài khoản/model tiếp theo đã có [báo cáo và bootstrap deploy](../reviews/cm4_qwen38_controller_20261204/REPORT.md), chưa deploy/inference hoặc phát hành inference execution.

## Chuyển tài khoản/model ngày04/12/2026

Đã cập nhật `current.json`, profile `controller-qwen38.json` và `.env` local theo yêu cầu. Shared loader không tự activate profile toàn máy; child do bootstrap quản lý dùng `ducvan122006` và bỏ stale token-pair. Controller app/cache có namespace3.8 riêng; CPU configured app riêng. Không copy owner/grant hoặc paid state từ workspace cũ sang workspace mới. Embedding/reranker semantics và corpus/index giữ nguyên, nhưng function IDs phải được lấy lại trên tài khoản mới.

Bundle overlayv2 có thể thêm đúng hai renderer assets `tokenizer.json`/`chat_template.jinja` được model profile khai báo và khớp hash; không gói cả tokenizer cache hoặc weights. Recipe generic `deployments/configured_controller/app.py` phục vụ3.8 bằng frozen snapshot, không nhân bản app.py hardcode cho từng model. GPU load/VRAM/schema smoke và các phép E1/E2 trong kế hoạch vẫn phải chạy qua AG trước khi kết luận chất lượng hoặc adoption.
