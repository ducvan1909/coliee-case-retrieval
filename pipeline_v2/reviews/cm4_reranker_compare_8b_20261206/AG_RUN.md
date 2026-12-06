# AG deploy và chạy replay8B

Đọc `AG_PROMPT.md`, `REPORT.md`, `READY.json` và [monitoring](../../docs/CM4_AG_MONITORING.md). Scope mộtquerycase053591,exact22requests/1643passages,khôngpipelinefullrun. Allowance23calls=1inspect+22score8B,khônggọilạibaseline0.6B/4B,0retry.

## 1. Local preflight

```powershell
Set-Location G:\Git\coliee-case-retrieval
if ($env:MODAL_TOKEN_ID -or $env:MODAL_TOKEN_SECRET) { throw 'Ambient credential overrides; stop' }
$env:MODAL_PROFILE = 'ducvan122006'
$env:MODAL_ENVIRONMENT = 'main'
$ag8bConsole = 'pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/ag-console.log'
if (Test-Path -LiteralPath $ag8bConsole) { throw 'Previous console exists; reconcile before any execute' }
.venv/Scripts/python.exe -m modal profile current 2>&1 | Tee-Object -FilePath $ag8bConsole -Append
if ($LASTEXITCODE -ne 0) { throw 'Profile failed' }
.venv/Scripts/python.exe -B -m pipeline_v2.reviews.cm4_reranker_compare_8b_20261206.verify_ready 2>&1 | Tee-Object -FilePath $ag8bConsole -Append
if ($LASTEXITCODE -ne 0) { throw 'Pins failed' }
.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_compare_8b.cli validate --input pipeline_v2/reviews/cm4_reranker_compare_20261206/input.json --baseline-dir pipeline_v2/reviews/cm4_reranker_compare_20261206/execution --baseline-labels pipeline_v2/reviews/cm4_reranker_compare_20261206/labels.json --baseline-manifest pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/BASELINE.json 2>&1 | Tee-Object -FilePath $ag8bConsole -Append
if ($LASTEXITCODE -ne 0) { throw 'Source baseline validation failed' }
.venv/Scripts/python.exe -m modal app list --json 2>&1 | Tee-Object -FilePath $ag8bConsole -Append
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect apps' }
```

Đọcactualprofile/appstate,campaignmarker8B vàexecution8B;khôngchạytrùng từoperator/máykhác. Khôngxóaowner/fencecủa4Bhoặcworkloadkhác. Old4Bcampaigncònmarker làexpected;8Bnamespacekhác,khôngresume4B. Khôngsuytasks0thànhđượcclearunknowncall.

## 2. Deploy8B riêng bằng module mode

```powershell
.venv/Scripts/python.exe -m modal deploy -m pipeline_v2.experiments.cm4_reranker_compare_8b.modal_app 2>&1 | Tee-Object -FilePath $ag8bConsole -Append
if ($LASTEXITCODE -ne 0) { throw 'Deploy failed; no submit' }
```

Chỉapp8B `coliee-cm4-reranker-compare-8b-20261206`,cache8Briêng. Khôngdeployproduction/4B. Modulemodebắtbuộc vìimagechỉmountpackagepath,`include_source=False`. GhipinactualfunctionIDs/appID/deploylogs. Cho phéptảiexactweights8Brevision `77d193c791ed757ca307ee72715aa132723da912`;khôngbranchmain/quantizedsubstitution.

Mởterminaltheodõiriêng,cùngcwd/profile/environment;streamtrướcrunđếnsaucollect:

```powershell
$env:MODAL_PROFILE = 'ducvan122006'
$env:MODAL_ENVIRONMENT = 'main'
.venv/Scripts/python.exe -m modal app logs coliee-cm4-reranker-compare-8b-20261206 --follow --timestamps --show-function-id --show-function-call-id --show-container-id 2>&1 | Tee-Object -FilePath pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/ag-app-full.log
```

## 3. Chạy một lần

```powershell
.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_compare_8b.cli run --input pipeline_v2/reviews/cm4_reranker_compare_20261206/input.json --baseline-dir pipeline_v2/reviews/cm4_reranker_compare_20261206/execution --baseline-labels pipeline_v2/reviews/cm4_reranker_compare_20261206/labels.json --baseline-manifest pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/BASELINE.json --output-dir pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/execution --campaign-dir cache/cm4-reranker-compare-8b-20261206-campaign 2>&1 | Tee-Object -FilePath $ag8bConsole -Append
if ($LASTEXITCODE -ne 0) { throw 'Stopped; inspect saved IDs, never resubmit' }
```

L4/BF16/batch1;1CPUinspect actual8Btokenizerchọnmedian/longestrequestđầutrong22scoring,khôngextraGPUwarmup. Giữinputexactkhôngtruncatecap8192;ghipeakVRAM/tokens/padded/scoreseconds/clientelapsed/loadseconds/containerIDs. Khôngkhẳngđịnhfittrướcsmoke. OOMhoặcmodel/source/functionmismatchdừng,khôngchuyểnGPU/precision/batchvàrunchồng. Giữadmission/error/costunknownkểcảloadfailure.

## 4. Collect khi lỗi/đứt mạng

Chỉsavedcalls,khôngsubmitcellcònthiếu. Khôngrerun`run`,đổicampaign/outputhoặcxóamarker. Nếuadmissionkhôngsubmission,giữunknown;khôngtựresend. Cầnsuccessorallowancemớisauđốisoát,nếubịpartial.

```powershell
.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_compare_8b.cli collect --input pipeline_v2/reviews/cm4_reranker_compare_20261206/input.json --baseline-manifest pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/BASELINE.json --output-dir pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/execution 2>&1 | Tee-Object -FilePath $ag8bConsole -Append
```

## 5. Đánh giá3way và chấm nhãn mới

```powershell
.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_compare_8b.cli evaluate --input pipeline_v2/reviews/cm4_reranker_compare_20261206/input.json --baseline-dir pipeline_v2/reviews/cm4_reranker_compare_20261206/execution --baseline-labels pipeline_v2/reviews/cm4_reranker_compare_20261206/labels.json --baseline-manifest pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/BASELINE.json --output-dir pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/execution --gold data/task1_train_files_2026/clean_task1_train_labels_2026.json --report-dir pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/evaluation 2>&1 | Tee-Object -FilePath $ag8bConsole -Append
if ($LASTEXITCODE -ne 0) { throw 'Evaluation invalid; keep diagnostics' }
```

Chấmpendingreviewitems blindtrướckhiđọctop10/modelmembership,scores,ranks;reuse344labelsAGcũ,khôngcoi2unknowncũlàfalse. Reviewlabel=true nếu passagegiúpđúngproposition/authoritytarget;false nếuchỉtopic/keywordhoặckhácscope;unknownnếuthiếubằngchứng. Đọcliteralopening/quotelead/attributionquanguồnrefkhiidentitychưa rõ; khônggáncandidatecaseidentitytừquotealone. Ghi `labels.json` mới reviewID→bool,omitunknown; `label_reasons.json` mới ghi reviewID,label/unknown,reason,sourcehash/spans/ref. Giữoldlabelsnguyênvẹn;conflict báo riêngkhôngsilentoverride. Newlabelsphảithuộcunion3model.

Chạylạicùngevaluate với `--labels pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/labels.json` và `--report-dir pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/evaluation-labeled` (fresh). Nếuunknownchưachấm,báoknownpositivefloor/coverage;khônggọiaccuracyđãgoldverified. Reportperquerywins/ties/losses,vịtrícandidatecasegold,unioncoveragevàregressions8335f9a2/09efad2f/e9ad001a/fe1d4395;009880vắngpoolkhôngđổilỗicho8B. Khôngsoabsolutescoregiữamodel.

## 6. Billing và bàn giao

```powershell
.venv/Scripts/python.exe -m modal billing report --for today -r h --tz Asia/Ho_Chi_Minh --show-resources --json | Out-File -FilePath pipeline_v2/reviews/cm4_reranker_compare_8b_20261206/billing-hourly.json -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw 'Billing export failed; report cost unknown' }
.venv/Scripts/python.exe -m modal app list --json 2>&1 | Tee-Object -FilePath $ag8bConsole -Append
.venv/Scripts/python.exe -m modal profile current 2>&1 | Tee-Object -FilePath $ag8bConsole -Append
.venv/Scripts/python.exe -B -m pipeline_v2.reviews.cm4_reranker_compare_8b_20261206.verify_ready 2>&1 | Tee-Object -FilePath $ag8bConsole -Append
```

Lưurawbillingexportworkspace làm nguồn rồi lọcđúngapp8B/time/resourceđểattributecost,khôngcộngworkloadkhác. Billingcònlagthìbáopending,không0. Appcompute/egressvàworkspacevolumesphânbiệtriêng,creditkhôngxóameteredcost. Báo23callattempt/admit/submit/return/accept/executed riêng,fail/unknown/retry(khôngcấpquyềngọiretry),startup/warm/client/whole-scorekhônggọi pureGPUcompute. Gửifullreceipts/logs/rawbilling,3wayreports,labels/reasonsvàobservedfinaltaskstate/profile. Khôngauto-promote8B/stopworkloadkhác.
