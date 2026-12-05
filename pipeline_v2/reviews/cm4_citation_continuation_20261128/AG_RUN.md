# AG — tiếp tục pipeline từ checkpoint, 28/11/2026

> **Đã chạy: cache/c3c1 terminal failure tại first new request69, length1.024. Không chạy lại các lệnh run/recover bên dưới.** Raw đã ghi được thiếu rootbrace +2.559whitespace tail; checkpoint/costdelta giữ đúng,0newactions. [Actual audit](../cm4_citation_continuation_actual_20261128/REPORT.md). Bước tiếp là canary decoder config mới, không resend terminal namespace.

Namespace hiện hành: **`cache/c3c1`**, một job `065831.txt` / `citation_native_v2`. Codex đã prepare và kiểm local; AG/user chạy provider. Không prepare lại namespace này, không run/recover namespace terminal `cache/p3c3` hoặc gửi lại probe `cache/t68p1`.

Đây là test pipeline tiếp từ checkpoint. `--limit 1` nghĩa là **một job**, được dùng tối đa **63 controller requests mới + 14 embedding + 7 reranker** trong cap gốc. Giữ payload 8.500 / output 1.024 / retry 0, model và các phase. Không chạy baseline hoặc sửa suy luận P2. Hết cap báo partial, không tự nâng cap hay mở run khác.

## Preflight read-only

Trong `G:\Git\coliee-case-retrieval`, kiểm profile `aitestvip1` và deployment pins chưa đổi: controller `fu-sCh7xIUzGXV26SRHi0gRBi`, embedder `fu-kux9tS4zahyx6OgQXrhfN5`, reranker `fu-iyM7JdEhLXeZ7H2d7LqDN9`. Qdrant collection `coliee_m3_full_ef2f4d6950a5b9fd` phải ready. Không deploy/đổi pin/model khi mismatch.

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.reviews.cm4_citation_continuation_20261128.validate
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli inspect --run-dir cache/c3c1
```

Validator chỉ dùng **trước lần run đầu**, có assertion 0 new admission / 0 new cost. Native ledger đã chứa 68 requests / 64 actions kế thừa. Phải giữ survey 21.403 bytes, 5 quyết định, 1 query / 9 candidates, active candidate `047054.txt`, first payload 6.717 tokens. Prediction `004268.txt` là kết quả partial cũ, chưa adjudicate theo gold.

## Chạy một job tiếp tục

```powershell
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli run --run-dir cache/c3c1 --limit 1
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli inspect --run-dir cache/c3c1
```

Giữ cùng process/call dù chờ GPU lâu, không host deadline, không kill/rerun. Có thể chạy nền rồi chờ xong mới inspect. Failure/unknown/length/partial: giữ nguyên admissions/results/raw files và báo lại; không tự retry/recover hoặc tạo namespace mới. Safe-boundary resume chỉ có khi trạng thái thực và quy trình recover cho phép, không suy ra từ việc process đã kết thúc.

Lượt đầu có thể nhận lại payload của request68, nhưng là request mới đã tính budget, không gửi lại callID cũ. Chỉ checkpoint length cũ đã xác nhận mới được cấp quyền tiếp tục; các lỗi mới không tự có quyền này. Không nhập actioncites_other của probe.

## Báo cáo sau chạy

- Trạng thái/stopdetail, newrequests/actions, native cumulative và inherited riêng; surveycoverage/searchneeds/querycandidates/citationdecisions/prediction/unresolved, wholecasecomplete/safe_to_resume. Không coi hếtbudget hay predictionrỗng là complete.
- Raw diagnostics tại native/raw_requests/<requestID>/: attempt/submission/provider_result/text/capture và seals. Nếu length, báo raw đầu/cuối/vị trí đang viết nếu nhận diện được, finish/tokens/callID/hash; không vá hoặc thực thi JSON thiếu. Nếu captureIO lỗi thì giữ knownusage và unknown riêng.
- Token/providerlatency/observedtransportelapsed của cả lỗi và success, embedding/reranker reservations/results. Không cộng imported68controller+1embedding+1reranker thêm lần nữa: outercost/components là freshdelta, cumulative_native_components/inherited_components để truy nguồn.
- Tổng lịch sử trước child: **137controller+2embedding+1reranker**, **765994input/27585output**, componentlatency**3806626.010490ms** (controllerprovider+embeddingRPC+rankelapsed). Cộng freshdelta child vào số này; không cộng toànnativecumulative. Native requestIDs/callIDs và source/hash/offsets giữ nguyên.

Nguy cơ suy luận P2 đã chấp nhận; run này kiểm đường đi thật và resume/accounting, không tự mở prompt/judge/model iteration. [Kế hoạch và invariants](../../docs/plan/CM4_CITATION_CONTINUATION_20261128.md).
