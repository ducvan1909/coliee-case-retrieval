# Tiếp tục từ gen88 sau abort trước provider — 30/11/2026

SDK3 actual PASS đã được Main và reviewer kiểm local:197/197 mountedsource files/2.260.289byte khớp manifestf128; stdout29.968bytes đầy đủ,stderr0,exit0; hashesreceipt/record/stream/nonce/command khớp. Historyv2 từ06:45:29Z không đổi trước/sau cutover, đúng CPUfuID; min0/quiescence xác nhận. AGprobe wall48,753s,SDKexec2,437s,0model/functioninputs,billingCPUunknown. Hai probelỗi cũ giữ nguyên,wall48,567+46,609s cũng báo riêng; không gọi đó là thời gianGPU hoặc tiết kiệm.

## Kết luận có căn cứ và giới hạn

Theo source olddeployment đã attest và immutable/single-owner checkpoint invariants, ACKthànhcông buộc phải xuất hiện provider_attempt generation trước SDKgenerate.spawn. Chuỗi đã seal/pin86returned→87terminal→88finished không có attemptgeneration28, nên generate.spawn của lượt28 chưa tới được. Có thể đã có metadata/Volume RPC, overhead/billingCPU vẫnchưabiết; không gọi request28 là0ModalRPC. Underlying checkpoint exception cũ đã mất; race telemetry được tái tạo/sửa trước đó vẫn chưa được khẳng định là causeactual.

Proof production kiểm exactSHA gen84..88,sourceDB/admission/attempt/manifest/prompt/schema/cap,rawSDKreceiptstream/sourcecode/history/cleanup,helperinventory vàhashes. Không dùng vắngcallgraph đểchứngminh. Snapshot nguồn gen88 và tất cả report/receipt lịch sử bất biến. Probeattestation chưa tự là eventledger hoặc quyềnretry.

## Thay đổi đã triển khai local

Thêm event append-only **request_aborted_before_provider** ở childseq1697. Import nguyên events2..1696 và source manifests đã kiểmhash; child có header mới. Event bind chặt sourcegen/DB/request/admission/unknownseq1695/stopseq1696/attestation/proof vàabortID. Originalunknownreceipt giữ nguyên,khôngfakeprovider-success/usage0/action/receivedexposure. Duplicate/tamper/foreign/eventbỏquahead bịbác.

Historicalunknowncounters vàreserve2325/1024 vẫn giữ; chargedrequests426/chargedinput1.919.825/chargedoutput45.411 không giảm. Chỉ sau abort hợp lệ mới thêm unresolvedcounters để operationalguard phân biệt unknown đã xác minh bịchặn trướcprovider với unknown chưa giải quyết. Legacyusage shape/policykhôngđổi khi chưa cóabort. Newunknown khác vẫn bịchặn. Engineprepare chỉ được authorize hẹp từ event đãvalidate,request ID mới/retry_ofNone; không gửi lại requestID cũ.

Source helpers/caches/current IDs vàhistoricalIDs tách nguyên trạng: carry32helperrecords,10cachecòn,blockdee22/cjson1 giữ; registry chấp nhận cả codebindinghistoricalf128 vàda655 theohash,khôngđổilabel16cachedresults sangcode mới. Cumulativecaps khôngreset;remaining903controller/904actions/8.907.924input/10.111.228total,7embed/8rank. Campaignknownfloor2.840.156in/58.592out. Newinvocationcost delta táchcumulativeunknowncost,khôngcộng32helpercũ lần nữa.

New stage **continue-pre-effect**, sourceproof contract và per-gen campaigngrant `native-pre-effect:<gen88sha>` bảo đảm một successor dùrunID/codeoverlay đổi. Originalaccountmigrationgrant phải khớp và giữ nguyên; globalCPUownerclaimatomic trước chạy. Source restored từsealedstatevolume,khôngupload1GBbackup. Grant/owner giữ khi thấtbại; khôngauto-retry/deadlineGPU/resetbudget. Checkpointfix telemetry/diagnostics trước đã nằm trong codebundle mới. Model/prompt/phases/chunk/reranker giữ nguyên.

## Kiểm chứng

- Implementer35testsPASS38,032s:10actualevent+6budget+19harness. Reviewer10eventPASS36,297s vàlegacybudgetPASS.
- Reviewer độc lập7sourceproof/tamper/grant/config/actualworker testsPASS243,759s. Mainfirst7tests có6PASS/1pin-drift do Main sửaworker trong lúc test; không tính lần đó làPASS. Mainđã freezecode và rerun actualworkercase **PASS135,095s**.
- Actualworker normalconstruction/cache/Engineprepare:import1696+abort1697,426requests420actions,unknownhistorical1/unresolved0,prediction004268,10readycache. DrypreparekhôngđổiDB;newadmit tăngrequest427,newID≠old,retry_ofNone,khôngSDKgeneration/effectattempt. Mọi socketconnect bịtestbác. Đây là hostintegration,khôngmodelsemantic/end-to-endPASS.
- Main final39launch/runtime/checkpoint/budget testsPASS0,614s;7launchcases gồmclosed24fileevidence/basepin vàserviceorchestration/grant/ownerrelease. Reviewer độc lập7launchPASS0,681s. BaseSHA cố định vàclosedallowlist bác uploadextra/.env/symlink. SDK3actualevidence vàgen88fullaudit trước giữ.

Đã prepare bundle `c80a9a091efc3d15d0c695c9`,200codepins,29uploads/44.532.780byte;overlay573.440byte. Main và reviewer chạy lại `run.check()` đềuPASS,sourceDBhashkhôngđổi,0admission/submission/upload. Bảncode worker đã freeze khi reruntest;finalindependentreviewkhôngcònfindingchặn trongphạmvioffline.

Không chạy deploy/Modal/inference bởi Codex; chưa có cloudsuccessorresult hoặc gold/F1. Localtests/replay/offset/protocol không chứng minh COLIEEquality. NextAGchỉCPUredeploy/uploadsmalloverlay+24evidencefiles/submitmộtsuccessor/collectsamecall,khôngGPUredeploy/tar12GB/snapshot5GB/reingest hoặc freshcaserestart.
