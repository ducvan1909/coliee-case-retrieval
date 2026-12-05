# Runner chuyển sang vanmmm400/main đã chuẩn bị — 30/11/2026

Đã nhận target record và4 deployed IDs thật từ AG. Đã triển khai source contract1583, target pin separation, service/worker/CLI/upload chain để chạy tiếp trên account mới. **Codex chưa gọi Modal RPC/deploy/inference hoặc upload; chưa có target pipeline admission.** [AG_CUTOVER.md](AG_CUTOVER.md) là bộ lệnh tiếp theo.

## Dữ liệu đích được xác nhận

Profile/workspace `vanmmm400`, environment `main`. Target record SHA `6c76280c64772c284cf369c920f341b474db36b494019aa468b51a1be9b49ac5`:

| Endpoint | Function ID |
|---|---|
| Controller | fu-1QPlhn7RNgezFIPcsmp2Mh |
| Embedding | fu-5YJMAIEtHPiXsplVULkwWM |
| Reranker | fu-BX3QmPnUofV0hu90kKKeNh |
| CPU | fu-jFvyrwfnzo3v2gMypEmJzj |

AG deploy4 apps mất368,135s;0 model request/CPU function spawn. Build billing chưa biết. Old source nhận cancellation ACK và giữ owner/grants, nhưng record ghi `terminal_receipt_observed:false`; runner mới thêm bước đọc exact input graph trước khi cho target inference. Không chuyển ACK thành terminal hoặc coi unknown billing bằng0.

## Thay đổi code

- `account_migration.py`: kiểm sealed gen300/source bundle9f6/history manifestda655,98 captured receipts/schemas/model-policy/token/source refs, target record/model sources và cumulative budget. Không import review scripts trong production.
- Native/worker: nhập original semantic events2–1583 với header mới và lineage. Giữ receipt1583 success/exposure/cost, không tạo receipt hoặc request mới. Normal local action `cites_other`043919 chạy trước model call mới. Source1583 và snapshots giữ bất biến.
- Current execution target được tách khỏi history: controller/embedding/reranker và future wave dùngIDs mới. Legacygw3/wave cache giữ old IDs/bindings/seals và chỉ được registry chấp nhận từ manifests đã pin; không rewrite toàn repo hoặc đổi embedding profile/fingerprint.
- Service `migrate-account`: xác nhận workspace/CPU endpoint, extract tar nguồn an toàn, copy helper/cache/raw/history, grant source campaign một lần, snapshot reuse, checkpoint trước mọi effect và run worker. Source-envelope được mang vào checkpoint đích để phục hồi tiếp, không chỉ nằm trong scratch.
- CLI review-local: stage nguồn, prepare proof/config template, transfer11 files có receipts từng file, bind terminal proof, submit một lần và collect cùng call. Submit yêu cầu đủ11 descriptor-matching upload receipts, không chỉ nhìn marker `upload-complete`.

## Kế toán và hành vi

Source baseline398requests/392actions,141decisions/125unresolved/prediction004268.txt. Test normal dispatch action cuối giữrequests398, tăngactions393 vàdecisions142; prediction/unresolved không đổi. Không model inference trong test, không claim nhãn model đúng semantic.

Campaign known floor giữ2.726.808input/56.375output; invocation mới chưa inference có known cost0/0. Không cộng lại98 call trước, raw call300 hoặc32 helper đã trả tiền. Cumulative caps gốc giữ, còn931 controller requests/7embedding/8reranker; helper journal giữ23/24caps và16/16admissions. Unknown cjson1/dee22 giữ riêng.

## Artifact đã chuẩn bị

- Bundle `cache/cm4-modal-overlay-20261130-account`, SHA `f1288b9994cdaf82415c1bd7fa005ad3659e3c09ab763f6efdc96844b963c68a`,197 code pins, overlay512.000byte.
- Run plan `cache/cm4-account-cutover-20261130`, target `cpu-account-vanmmm400-20261130-01`;0 admission/upload/remote execute.
- Source tar558.274.560byte, SHA `b824ff7c111d53041a79de8a1ffaec0bfd4a0ab2bf696e21c3d80db80f832438`,2875 regular files gồm generation/seal,2 historical manifests,target record và2870 checkpoint files.
- Source proof SHA `b7f1825a9b9e7e38c1ff8dc4900bebb0d59b7ed639e93a62c121bf292be31b5a`; launch-template SHA `7f402ae87700cc6d255bb179278271f54450bfe0af8063e816d797036b5c67cf`. Launch enabled config chưa bind vì cần terminal proof từ account cũ.

Overlay kế thừa đúng data descriptors từ bundle nguồn, thay7 production modules so với9f6, gồm2 module mới. Không pack lại hoặc quét hash toàn tar12GB local; cloud vẫn kiểm toàn bộ extracted inventory trước provider. Source tar mới và source files đã kiểm hash; snapshot5GB đã được kiểm ở bước backup. Không thay gold/labels/prompt/model/chunk/reranker/phases.

## Kiểm đã thực thi

- 5 actual-source tests PASS379,004s: toàn2870 files/907seals,98 captured schemas/receipts, tokenizer6959 cuối; source/campaign/pending classifier; exact-prefix seed idempotent; old cache read không network và new future-wave IDs; real worker normal pending dispatch với network forbidden và cost0 mới.
- 3 cache/recovery regressions PASS82,383s do implementer chạy.
- Independent acceptance tests kiểm terminal graph/ACK phân biệt, no wrong-owner terminal proof, unsafe tar/path/duplicate/missing metadata, source-bound archive path, one-shot campaign grant trong empty Dict và transfer/submit receipt gates. Main cũng chạy bản6 test trước khi mở rộng, PASS0,358s.
- 12 scoped regression tests PASS1,237s gồm prep tools và clean resume service.

Acceptance cuối được mở rộng thành10 test, tester độc lập chạyPASS; Main chạy lại10 PASS1,016s trên code cuối. Bốn test thêm kiểm chain11file transfer và receipt-matching trước submit, skip completed upload/không resend outcome uncertain, target identity, owner/grant gates. Tester còn chạy archive/snapshot suites12PASS/2SKIP do Windows không cho tạo symlink. Không fake các lượtskip thànhPASStrênLinux.

Worker integration dùng frozen local sparse plan để tránh quét corpus nhiều GB lại; full source proof vẫn chạy trên artifact thật. Không dùng test này thay actual cloud execution hoặc COLIEE F1. Review/test cuối và transfer receipt guards được ghi tại [CUTOVER_VALIDATION.json](CUTOVER_VALIDATION.json).

## Gate còn lại trên AG

Chỉ deploy lại CPU app, upload18.081.167.625byte qua11 file sang account mới (tar gốc12GB+snapshot5GB+source tar+metadata/code), không reingest hoặc embed lại. Tài khoản mới có HF caches riêng; lần inference đầu có thể cần download/load model, chưa có số đo thời gian/billing.

Trước target inference: old terminal graph phải xác nhận đúng CPU input/descendants đã terminal, latest300 chưa đổi và không worker cạnh tranh. Sau đó bind proof, submit một lần, collect cùng call không fixed host deadline. Nếu terminal chưa xác nhận, giữ data đã upload và dừng trước submit. Nếu migration lỗi, owner/grant giữ để tránh duplicate; không tự nhả hoặc đổi run để reset budget.

Đây là continuation cụ thể của sourcegen300/account đã pin, không phải automatic migration/resume tổng quát. Actual transfer/service execution và chất lượng COLIEE còn chờ AG chạy.
