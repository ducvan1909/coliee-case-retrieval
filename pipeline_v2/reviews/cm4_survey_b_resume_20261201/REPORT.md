# Triển khai continuation B và bàn giao AG

Ngày01/12/2026. User giao triển khai rồi choAGchạy. Đã có adapter/spec/worker/service/operator riêng, bundle và launchplan; [AG_RUN.md](AG_RUN.md) là lệnh hiện hành. Codex chưadeploy/upload/submit hoặc gọi inference. Có **read-only Modal RPC** để kiểm/export sourceB; không sửa remoteowner/grant/state.

## Hành vi đã triển khai

- `survey_b_resume.py`: closedsourcecontract pin request13success/13requests/12actions, originalsource/receipt/raw/effects/manifests/spec/caps, exactpendingcontextdiff; importprefix không đổi và thêmrepair event riêng.
- `ledger.py`/`runtime_snapshot.py`: eventrepair chỉ clearpending[], bound trong childheader; replayreject duplicate/foreigncontext, không thayreceipt hoặc usage.
- Dedicatedworker/native/runtime path: seed→repair→execute_pending13→durablecheckpoint→cacheinstall/preview→provider. Cumulativecaps giữ, baselineprefix vànewdelta tách; boundary/cache scheduler vàterminalaudit córesume. Providerfactories đóng trướcpost13checkpoint.
- Service/CPUdispatch: parentownerB giữ suốtchild, successorfenceonce/source-tipgrant, failure/unknownkhôngrelease; cleanterminalrelease đòi no pending/inflight/active/effects và known cumulative tokens.
- Operator: pack/export-source/prepare/inspect/upload/one-submit/samecallcollect/lineageevaluate/compare. Export làread-only, hashcheck/resumableimmutableobjects; không nới oldA/Boperator/evaluator hoặc overwriteartifactsB.

## Kiểm chứng

[validation.json](validation.json)/[validation.log](validation.log) ghi final scopedtests vàcodehashes với socketsbịcấm. Independent reviewer chạy16core/service/operator testsPASS47,031s và review staticordering/accounting/cache/release; reviewer hếtusage trướcnghiệmthu integrationcuối. Main kiểm workerorchestrationfixture (realcompiler/cache, prefixgate/boundary mock) và actualsource riêng.

Suite cuối **177tests/0failure/0error/2skip lịch sử**,161,207giây, networkcấm0attempt. Source hashes cuối khớp code đãseal. Coreportable10tests và row-onlynegative được implementer chạy riêng, Main chạy broad suite; không gọi đó independent review của fullportablecloudrun.

[actual_source_preflight.json](actual_source_preflight.json): đã read-onlyexport originalB từsourcecall `fc-01M8RGJBZ7Q3Y9VA8BMD2VTJYP`, tip44hash `26533fc62f8f059037e39a89329ee6e9dbf9d913f65c4c35b1d831de3f80fbb4`,203blobs5.065.039byte, source51events. Gate inspectcontract/raw13/effects13/zerohelper đạt. Chạy realEngine trênactualprefix, network/providerbịcấm: repair chỉpending[], action13success, 13requests/13actions, cost79473/2222khôngđổi; post-actiondeltaCheckpointrestore giữ13manifests/prefix, preview7417inputtokens. Khai báoendpointretrieval localfixture đểcompilekhôngquerysearch; không gọi đây là fullcloud/modelsemanticPASS.

## Tương thích SQLite giữa Windows và cloud

Trước bàn giao phát hiện physical DB SHA không portable: source snapshot header writer SQLite3.44.2, restored local SQLite3.42.0. Dữ liệu/schema không đổi nhưng commit tail ghi writer-version vào header. Bản sbr1 đã giữ nguyên và không dùng để chạy.

Contract **`cm4-survey-b-source-v2`** đổi riêng encoding evidence của `source_db_sha256` và `source_files` cho hai SQLite store: SHA của canonical JSON gồm store/version/table/columns, SQL schema và toàn bộ ordered integer IDs + typed raw payloads; `bytes` là canonical JSON length. Không paraphrase payload hoặc bỏ kiểm hash. Raw physical DB SHA giữ ở `source-export-provenance.json` ngoài contract. Source/model fields, original receipts, raw text/offsets và semantics không đổi. Test header-only change PASS; schema/row change bị reject, kể cả row-only tamper với schema đã khôi phục chính xác.

## Bundle và phạm vi tiếp

Plan cuối `cache/sbr2/plan.json`, source read-only `cache/sbr1e`, contractv2 `cache/sbr2/source-contract.json`, bundle `cache/sbr2b`. Chỉ dùng sbr2; không chạy sbr1. Upload5files; archive12,43GB đượcreuse, khôngcopy/uploadlại. Exact hashes/bytes nằm trong plan và inspect cuối.

Bundle **`982e108606aa4f65c34ffdb7`**, SHA `982e108606aa4f65c34ffdb7f173f0cedea4fdaddddb9d60a32a185667e3aeeb`,216pins; upload5files20.582.393byte,overlay1.218.560byte. LaunchconfigSHA `61ead96efa4feab465240211383634e051c3df4b48014b5928c3ee3f8a08d656`.

Child `cpu-survey-053591-B-resume-20261201-01`,stage `survey-b-resume`,1096newcontrollerrequests/23embed/24ranktrongcumulativeallowanceB cũ. OriginalBfailedcost/history/grantsvàA giữ. AGchỉdeployCPU/upload/submitonesuccessor, servicekiểmactualgate lầnnữa trướcnewprovider. Chưa có resumedBmodeloutcome, semantic/F1 hoặc savings mới; khôngchạyA/Cthêm.
