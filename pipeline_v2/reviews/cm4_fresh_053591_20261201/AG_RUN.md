# Chạy thật án mới 053591 — 01/12/2026

Chạy đúng một án mới từ đầu, không resume 065831 và không thêm smoke/canary/model judge. Compute trên Modal; không cần Docker local. Dùng corpus/index/Qdrant snapshot đã upload.

Án `053591.txt`: 13.312 byte, 29 đoạn đánh số, 7 dấu viện dẫn. Source SHA `3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989`. Chọn bằng metadata văn bản nguồn và query membership; không dùng đáp án gold để chọn. Run mới không nhập events, cache, unknown hoặc chi phí đã tiêu của án cũ.

Bundle đã prepare: `48db6ff83182ea36c05b844b`, manifest SHA `48db6ff83182ea36c05b844b112ed612c09998ca6ba32812b3c9654a48f8bce9`, 208 code pins. Plan `cache/f053591/plan.json`; upload **5 file / 20.329.377 byte**, overlay 1.013.760 byte. Không prepare lại hoặc sửa code/pin/caps khi chạy.

## 1. Preflight và inspect

Trong `G:\Git\coliee-case-retrieval`, chạy tuần tự:

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -m modal app list --json
.venv/Scripts/python.exe -m modal container list --json
.venv/Scripts/python.exe -B -X utf8 -m unittest pipeline_v2.experiments.cm4_modal_runtime.tests.test_fresh_case pipeline_v2.reviews.cm4_fresh_053591_20261201.test_run pipeline_v2.experiments.cm4_modal_runtime.tests.test_cloud_wave pipeline_v2.experiments.cm4_citation_p3.tests.test_controller_budget -q
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_fresh_053591_20261201.run inspect
```

Phải đúng `vanmmm400/main`, không env token override hoặc operator cạnh tranh, apps tasks0/containers rỗng, global CPU owner=None. Giữ các grants lịch sử. Không in credential, đổi profile ngầm hoặc sửa pin để ép inspect PASS. Lỗi thì giữ artifacts và dừng báo.

Không chạy lại CPU gate/test worker dài hoặc tải backup2GB. Main đã kiểm 69 tests completion/replay, 21 tests fresh/budget/helper protocol, actual worker/admission/delta restore13,991s và helper accounting/unknown12,070s với mạng bị khóa. Đây chưa phải kiểm chất lượng COLIEE.

## 2. Cập nhật CPU và upload

```powershell
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_fresh_053591_20261201.run upload
```

Chỉ cập nhật CPU app `coliee-cm4-full-runtime-v1`, giữ endpoint `fu-jFvyrwfnzo3v2gMypEmJzj`. Không deploy GPU apps, đổi model/prompt/chunk/reranker/index hoặc upload tar12GB/snapshot5GB/source checkpoint. Upload đúng5items của plan. Nếu thiếu snapshot đã xác minh, server dừng; không reingest tự động.

Fresh cache dùng compute bindings mới, không nhập paid cache hay block dee22 của 065831. Legacy checker vẫn strict, không reseal cache cũ dưới code mới. Deploy/upload lỗi: giữ receipts và dừng, không force overwrite hoặc mở namespace khác.

## 3. Một run thật tới terminal

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_fresh_053591_20261201.run submit
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_fresh_053591_20261201.run collect
```

Run `cpu-fresh-053591-20261201-01`, stage `fresh-case`. Một CPU input điều phối controller/helper waves theo nhu cầu. Fresh per-case grant giữ trên mọi outcome để chống duplicate; global owner chỉ release đúng own value khi complete/partial sạch. Unknown/failure giữ claim. AG không pop/reset grants.

Budget độc lập hữu hạn từ profile có sẵn: **1.109 controller requests/actions**, input9.804.672/total11.026.256, payload8.500/output1.024 mỗi lượt; **23 embedding requests/input261.360**, **24 reranker requests/reserved74.842.112**. Đây là trần của án mới, không phải số lượt cần dùng hết; không reset/tăng budget campaign cũ hoặc tự tăng cap/concurrency/minGPU.

Nếu admission đã tồn tại thì không submit lại. Có submission thì chỉ collect đúng saved call; local collect ngắt có thể chạy lại collect cùng call. Không dùng timer/host deadline để tự cancel. Admission thiếu callID, grant đã có, code/source khác hoặc provider unknown: giữ usage/reserve/receipts rồi dừng báo, không resend hay tạo run mới. Provider timeout24h hiện có giữ nguyên.

Candidate final `unresolved` là quyết định not_select hợp lệ: vẫn báo semantic uncertainty nhưng không chặn workflow hoàn tất. Query không được conclude khi còn candidate chưa final; các cặp pending vẫn hiện trong hàng đợi. Không sửa nhãn model theo gold.

## 4. Đánh giá offline sau terminal, kể cả partial

Sau khi collect lưu terminal response và job đã dừng:

```powershell
.venv/Scripts/python.exe -B -X utf8 -m pipeline_v2.reviews.cm4_fresh_053591_20261201.run evaluate
```

Lệnh kiểm saved call/result, chỉ tải **một terminal-review blob theo SHA**, kiểm nguồn/hash/offset rồi mới mở gold local. Không có model call hoặc gold trong payload. Không tải full delta chain để chấm.

Outputs ở `pipeline_v2/reviews/cm4_fresh_053591_20261201/evaluation/`: metrics, funnel, terminal review và provenance. Complete hợp lệ có final_micro; partial/unknown hợp lệ chỉ có observed metrics, final_micro=null. Không coi chưa đọc là model negative. Early failure thiếu review, source/call hash sai thì báo blocker; không fabricate evaluation hoặc dùng evaluator c3full cũ. Không overwrite evaluation đã có.

## 5. Báo cáo rồi dừng

Báo deployment/version, upload bytes, call/run/bundle/source SHA; status/stop reason/error, whole_case_complete/workflow_complete/semantic_review_status, query/pending counts; requests/actions/tokens/provider latency/transport/cold-start, helper/cache usage, known cost và unknowns. Gồm cả lỗi/retry/unknown; billing chưa biết phải giữ là chưa biết.

Báo precision/recall/F1 đúng scope complete hoặc provisional partial; gold xuất hiện ở shortlist/raw/decision/selection; các quyết định đáng chú ý kèm refs. Không kết luận chất lượng toàn COLIEE từ một án. Giữ toàn bộ artifacts và old grants; kiểm Modal idle sau chạy nếu quan sát được. Không tự chạy thêm án hoặc gửi thông báo ra dịch vụ ngoài.
