# Live P3: lỗi tokenizer snapshot và Windows stdout — 27/11/2026

AG đã chạy thật065831/citation. Controller hoạt động đủ13response/schema/stop/inputparity; run dừng ở action `search_needed` đầu tiên do hai bug adapter/runtime, **không phải semantic P2 hoặc provider timeout**. Không retry/recover/resend namespace cũ.

## Run đã tiêu gì?

[Audit read-only](failed_run_audit.json) xác minh13providerreceipts và52ledger events,13actionstarts/12actionresults. Knownusage **71.825input +2.516output**, provider275.223,519111ms, transport441.179,907ms;0embedding/0reranker. Outerunknown/knowncost0 do lỗi parser **được giữ nguyên**; chi phí được khôi phục offline từ ledger và ASCIIfooter, không sửa receipt/status lịch sử. 361files giữhash [inventory](failed_run_hashes.json).

13controllercalls cófinishstop/schemaPASS/inputparity, chưa córetrieval/citationfinal; survey partial, action13active/nativefinalnull. `prediction=[]` trong worker không là quyết định negative cho toàncase; outerpredictionnull/unknown giữ. Model chưa đi đến candidate review. Chấp nhận semanticP2 không liên quan đến hai lỗi này.

## Hai sửa đổi

1. `execution.py`: snapshot giờ pin/copy **sáu embedding tokenizer assets** từ lock (SHA/byte lengths/containment) vào cả haiarmroots vàdata_dependencies. `source_gate` và`survey_policy` đọc theo`__file__` snapshot nên cần assets tại đó. Các configJSON/Python self-root dependencies khác đã có. Không copy weights hoặc cảvendorfolder; Python150/145files không đổi, filemap/dependencyhash thay vì thêm6non-Pythonassets. Không chép assets vào namespace lỗi để resume.
2. `native_adapter.py`: child dùng`-I -B -X utf8`, binary stdout/stderr. Parser chỉ strictASCIIdecode dòng`P3_WORKER_RESULT=` JSONensure_ascii; không decode cảhumantrace bằngUTF8, không replacement/salvage JSON hỏng. Vì vậy logFrench/cp1252 lịch sử không che mấtreceiptASCII và knowncomponentusage.

## Kiểm tra đã làm

**66/66 unit tests PASS**, reviewer độc lập kiểm bản cuối. Bao gồm French/cp1252humantrace+ASCIIfooter, thiếu/trùng/truncated/non-ASCIIfooter bị bác, launchflag/binarylogs, assets hash/missing/fullprofile-lock vàcopybothroots. [Local log](local_tests.log).

[Scripted search flow](scripted_search_flow.json) chạy native worker từ snapshot mới, mạng bị cấm: replay13response thật **chỉ trong temporary ledger** → actionsearch_neededđượccommit →complete_source_survey →realDualSearch →realrerankerreservation/receipt quanh RPCgiả. Đủ15modelactionsuccess,1mockhybrid/1mockrank, tokenizerroot chính snapshot, Frenchtrace UTF8/ASCIIfooter parsePASS. Đây không resume old13requests và không gửiprovider. Hybrid response vàGPU RPCđượcmock; không claimactualembedding/Qdrant/reranker/GPU/F1. [Validation](validation.json), [review độc lập](independent_review.md).

## Namespace mới và budget còn lại

`cache/cm4-citation-p3-live-citation-065831-runtimefix-20261127`:1citationjob,executionreadytrue,0newadmission/provider. Đây là **physical attempt thứ hai của cùng logical query/arm**, bắt đầusurvey lại; không resume actionunknown hoặc claim tránh mọi công việc lặp. Parent13calls vẫn tính.

Cap controller mới **187request/187action**,1.589.500input,191.488output,tổng1.780.988; payload8500/output1024 mỗicall/retry0. Embedding16/131072 vàrerank8/19.660.800reserved giữ. Newglobal211requests/21.381.372input/191.488output. Parentknown13requests/71825input/2516output cộngnewupperbound vẫn trong **request/token** caps ban đầu200controller/224all/21.491.872input/204800output. Haiattempt không bị che thành mộtadmission. Flag`original_smoke_global_caps_not_increased` trongprepare receipt chỉ mô tảrequest/tokenbounds; cumulative physicaljobattempts là2, không phải1.

P2risk đã chấp nhận; khôngthêmjudge/promptrepair/modelchange. Không tự tăngcap hay inference/deploy bởiCodex. [Lệnh AG mới](AG_RUN.md), [prepare receipt](preparation.json), [config](runtime_config.json).
