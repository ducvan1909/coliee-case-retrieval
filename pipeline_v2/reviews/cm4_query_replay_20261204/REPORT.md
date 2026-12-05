# Replay query từ survey đã chọn nguồn — 04/12/2026

Replay này giữ phần survey chọn nguồn, sinh lại query bằng decoder đã sửa, rồi chạy retrieval/review theo P10. Codex chuẩn bị code/local/package; AG/user chạy deploy/inference. Không tự gọi provider trong lượt triển khai.

## Luồng chạy

1. Xác minh original checkpoint358/117events của `cpu-fresh-053591-query-token448-20261204-01`, manifestea28…, source/hash/offsets và29controllerreceipts. Dùng mốc trước retrieval, không nhập terminalreview513requests hoặc3defer của lần recovery.
2. Giữ nguyên54sourcechoices:21approvedneeds+33screened, bao gồm proposition/supports, attribution và `requested_args` gốc. Không thêm attribution thủ công, không chọn/group nguồn mới. Cả21supports cũ đều rỗng; giới hạn này vẫn tồn tại trong replay.
3. Sinh21query mới bằng XGrammar-compatible schema,1request/need, cap8500input/1024output, hostnonblank/448renderedembeddingtokens. Packet có proposition/supports đã khóa và nguyên văn paragraphcontext đã kiểm với fullsourceSHA. Không đoán maskedtext.
4. Chỉ khi21generation có receipt hợp lệ mới nhập context dẫn xuất vào childledger qua event riêng `frozen_survey_queries_replayed`. Original116events sauheader giữ đúngbytes/values; không giả ModelReply hoặc actionassessment, không sửa requested_args cũ. Query mới có origin `frozen_source_query_regeneration`, bind call/raw/prompt/receipt/plan/sourcechoice.
5. Tạo một closure mới cho source-bound-v5/P10 rồi retrieval→review→finish. Không mở lại survey. Không nhập oldwaves/helpers/cache hoặc175olddecisions. Newcache chỉ dùng chính query mới và currentbindings.

## Quyền chạy và chi phí

RUN mới `cpu-query-replay-053591-20261204-01`, stage `query-replay`, oncegrant riêng. Preflight cần originalgrant giữ nguyên, priorrecovery có đúng terminalpartial+reviewSHA và globalCPUowner rỗng. Không clear owner/grant hoặc reset scope của run cũ.

Controller giữ trong trần1109 đã chuẩn bị:29receipt survey lịch sử +21querygeneration + tối đa1059reviewrequests mới. Do đó mới được gọi tối đa1080controllerrequests; ledgerreviewcap1088 gồm29cũ+1059mới. Tokenallowance controller trừ reservation21×8500input và21×9524total cho querygeneration; per-call8500/1024 giữ. Helpers có scope experiment mới46embedding/24reranker cùng caps522720input/149684224reserved; không gọi đây là dùng15/3còn lại của trialcũ.

Knownfloor của trial đã kết thúc là2.155.721input/32.913output, gồm source29+oldhelpers+oldreview484. Replay báo riêng generationusage, newreviewdelta và newhelpers. Cumulativefloor = priorcompletedtrial + newgeneration/newreview/newhelper; source29không cộng lần hai. Negative/NaN/missingusage thànhunknown, không trừ floor hoặc báo0cost. Không có kết luận tiết kiệm tổngtoken trước khi có runthật.

## Recovery và kiểm tra

Admission→savedcall→raw→receipt được checkpoint. Có savedcall thì collect cùngcall; admission không callID chặn mọi dispatch mới. Empty/overflow/truncated/invalidquery giữ usage rồi dừng, không tự sinh query thay thế. Restart partial21generation dùng lại receipt đã có. Import117suffix+event118 atomic, exact117/118restoredprefix được xử lý idempotent trước baseline; chỉ một eventimport và mộtclosureP10.

Importvalidator kiểm fullsourceSHA, exactparagraphslice,54sourcechoicefingerprints,21unique request/callIDs, prompt/schema/model/decoder/usage, plan code/target/caps khớp authorizedchildheader. Cacheprovenance không fallback về oldquerypurpose.

Xem `validation.json`, `READY.json`, testlogs và actualworker/decoderprobes saufinalseal. Các fakeproviderreceipts trong tests được gắn nhãn synthetic, không phải query do model thực sinh hay evidence về COLIEEquality. Reviewer độc lập phát hiện các gap về atomicimport/proofbinding/invalidusage; Main kiểm lại bản cuối sau khi reviewer hết quota, không claim whole-package independentfinalsignoff.

**PASS_LOCAL_READY_FOR_AG.** Bản cuối7/7core+generation+worker/reentryPASS153,864s;2/2tamper/invalidusagePASS22,243s. Nhóminfrastructure48tests có46PASS/1skipWindows/1code-pinrace khi retrieval_policy đang đổi; affected actualworkerrestart test đãrerunPASS44,602s, không báo đó là clean48/48batch. [Validation](validation.json) giữlogs vàgiới hạn.

Exactpackage `cache/cm4-prepared/4fe090a7fe8923eb56224e91-bfbe52a4fb22`, bundle `a51256cc2af1a8e469cc3663`;191active source/configpins,92protected historicalfiles. Upload23.418.040bytes/5files, archiveupload0. [Actualpackage preflight](package-preflight.json)PASS2453/8500inputtokens,29oldcontroller/21syntheticgenerationreceipts/0helperadmissions/0oldcache; generationpacketinputs666–1070tokens. [XGrammar0.1.33CPU](decoder-validation.json) nhận longEnglish/quotedUnicode/multiline JSON với schema replay thực;0modelweights/provider/network.

Partialpackage `09743aa0197e189dad7d18ec-bfbe52a4fb22` bị source-driftguard chặn khi bổ sung raw-context/planheader proof checks, được giữ nguyên. Một workerreentrytest trung gian cũng bị sourcepinrace ởquery_replay.py; bảncuối7/7 ởtrên đãrerun saufreeze. Không có provider call ở các lần lỗi. Các bước local tổng hợp validation ban đầu có assertion tên “test/tests” không khớp log unittest; đã sửa trình tổng hợp, không sửa runtime để né kiểm.

## Lệnh AG

Chỉ chạy khi READY là `PASS_LOCAL_READY_FOR_AG`. Tại `G:\Git\coliee-case-retrieval`:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_query_replay_20261204.run_ag
```

Thay lệnh freshv6 trước bằng lệnh này. Nó verify→preflight→deployCPU→uploadoverlay→submitonce/collect→terminalreview/offlinegold. Không chạy lại phần đọc/chọn nguồn và không lặp diagnostic4arms. Không redeploymodelservers/uploadcorpus. `--dry-run` chỉ in argv.

Savedsubmission/result thì chỉcollect; unknownadmission không gửi lại. Nếu partial/failure thì giữ toàn bộ artifacts và báo chưacomplete, không tự chạyfresh hoặc resetquota. Gold/F1 chỉ evaluatoroffline, không đưa gold vào modelpayload.
