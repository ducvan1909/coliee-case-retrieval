# AG — chạy namespace sửa tokenizer/encoding, 27/11/2026

> **Đã chạy và dừng terminal vì MAX_PATH; không dùng lại lệnh run bên dưới.** Lượt này có 55 controller + 1 embedding, 0 reranker. Hướng hiện hành: [AG_RUN sửa đường dẫn 28/11/2026](../cm4_citation_p3_pathfix_20261128/AG_RUN.md), namespace ngắn `cache/p3c3`; giữ nguyên receipts/history cũ.

Run cũ `cm4-citation-p3-live-citation-065831-20261127` đã gọi13controllercalls; giữ nguyên unknown/actionactive, **không run/recover/resend**. Namespace mới đãprepare codefix, cùngquery065831/chỉcitation. Không baseline/gold/evaluate/P2repair. Codexchưagọiprovider mới.

**Run mới bắt đầu survey lại**, có thể lặp công việc cũ. Cap mới187controllerrequest/actions, cộng13cũ khôngvượt200; giữembedding16/rerank8batches; globalnew211requests/21.381.372input/191488output. Tổngrequest/tokenparent+newtrongcapsmokeđãgiao, nhưng có2physicalattempts. Hếtcap→partial, khôngautoextend/retry; khôngfixedhostGPUdeadline.

Trong `G:\Git\coliee-case-retrieval`, kiểmprofileaitestvip1/controller`fu-sCh7xIUzGXV26SRHi0gRBi`/reranker`fu-iyM7JdEhLXeZ7H2d7LqDN9`/embedder`fu-kux9tS4zahyx6OgQXrhfN5`/Qdrantcollection`coliee_m3_full_ef2f4d6950a5b9fd` cònđúngpins vàready nhưpreflightAGtrước. Khôngdeploy/đổimodelkhipinmismatch. Namespaceactualproviderflagtrue/onejobready,0admissionshiệntại.

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli run --run-dir cache/cm4-citation-p3-live-citation-065831-runtimefix-20261127 --limit 1
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli inspect --run-dir cache/cm4-citation-p3-live-citation-065831-runtimefix-20261127
```

Chờ cùng tiếntrình/call; nếu lâu chạy nền nhưruntrước, khôngkill/rerun. Khôngpreparelạinamespaceđãcó. Run xongmớiinspect. Failure/unknown/partial giữadmission/receipts, dừngbáokếtquảkhôngtựthêmrun.

Báo: request/action/status/stopdetail, prediction/unresolved/surveycoverage; mọi known/unknown tokens vàprovider/transportlatency cảcontroller/embedding/rerank; runtimepaths/sourcehashes/inputparity/schema/finish/callIDs; riêng lần đầu vượt`search_needed` rồiretrieval/rerank đã chạy đếnđâu. **Chi phí tổng =13calls parent (71825in/2516out/provider275223.519111ms) +mọiusage runmới**, không báo parent0theoouterreceiptbug. Derived audit riêng đã lưu, không sửa parentunknown.

Kiểm local/receipt nếu cần màkhônggọi provider:

```powershell
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.reviews.cm4_citation_p3_live_failurefix_20261127.validate
```

Validatorassert0newadmissionschỉđúngtrướcrun; saukhichạy dùngnativeledger/inspect đểaudit, khôngrerunvalidatorrồicoi0admissionassertfailurelàmodelbug. Không dùng oldAG_RUN trỏnamespaceđãlỗi.
