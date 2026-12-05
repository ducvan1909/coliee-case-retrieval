# Native smoke4 đã chuẩn bị — 29/11/2026

Theo user “cho lệnh chạy smoke”, đã chuẩn bị config/plan local `cache/cm4-cloud-native-smoke4-20261129`, dùng nguyên bundle đã cloudpreflight `188d41bd41447fa4647d689a` và run/checkpoint `cpu-mount-20261129-201223`. Không đổi productioncode, không cần deploy hoặc upload lại bundle.

Native đã seal default tối đa4controllercall mới, cache-only, allowmaterializationfalse; không embedding/reranker mới, không fresh-case restart. Input payloadcap8500/outputcap1024; maximum lượt smoke theo các cap là34.000input/4.096output, nằm trong allowance đã duyệt chứ không phải budget được cộng mới. Không chắc4call sẽ tới cache consumption hoặc có4quyết định.

Thêm review-local dispatch helper `cli.py` để AG uploadconfigJSON, localadmittrướcspawn, pincode/CPUfunction, khôngresend; collect giữsamcall và allowance4/unknownusage khi thấtbại. Không dùng collector CPU0model cho native. `check` xác minh savedcloudpreflight và mọi hash productioncode trong manifest.

**5 tests PASS, 0,875s**, fakeSDK/networkonly: config/scope, admissionbeforeupload/spawn, samecheckpoint/noresend, heldowner/grantrefusal, spawngapunknown, failedcollectscope/unknown. Việc nhỏ ở dispatch/handoff do Main làm và kiểm, chưa independent subagent review hoặc liveinference. Các test này không kiểm citationreasoning/Modelquality.

Codex đã chạy prepare/check local; 0remoteupload/deploy/providercall, không có admission/submission của namespace smoke lúc chuẩn bị. ConfigSHA `148233704b38751a6151468df81b1ee250f749671cab3521571a7bf634b58909`; có allow_provider_executiontrue vì AG userđãyêucầu smoke, nhưng không có remote effect khi chỉ prepare/check. Nativegrant parent/campaign vẫn do CPUapp cưỡng chế khi AGsubmit, không minted thêmallowance.

[AG_RUN](AG_RUN.md) là lệnh hiện hành. AGcheckprofile/quiescence→submitđúngmộtjob→collectsamecall→báorồidừng. M3/cjsonunknown/hash/source/provenance giữ; không tăngcap/đổiGPU/scaler/full16/tựresume sau4call. Cần audit rawreceipts/effects/state sau kếtquả trước khi mở bước tiếp.
