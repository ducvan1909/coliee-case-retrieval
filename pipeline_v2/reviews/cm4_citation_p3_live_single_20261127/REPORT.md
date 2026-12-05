# Citation-only provider smoke đã chuẩn bị — 27/11/2026

Theo yêu cầu “cho lệnh”, đã tạo fresh namespace cho `065831.txt`, chỉarm `citation_native_v2`. `stage_runtime(arms=...)`/CLI`prepare --arm` lọc arms/jobs **trước** khi tạo specs/preflight; mặc định paired cũ giữ nguyên, citation-onlypairedconfirmedfalse. Baseline chỉ được copy để giữ provenance, không có job baseline.

**60/60 local tests PASS**, reviewer độc lập kiểm code/cuối tests và manifest thật. Scope regression gồm defaultpaired/singlecitation/invalidarm/CLIroute/caps/recovery; worker/controller-budget code không đổi, không lặp12native-scriptedscenarios đã nghiệm thu. [Local log](local_tests.log), [prepare receipt](preparation.json).

Namespace `cache/cm4-citation-p3-live-citation-065831-20261127`:1query/1citationjob/execution-readytrue, firstpayload4.289token,0controller/embedding/rerankerrequests và0outeradmissions. Snapshotmaps150/145Python+commonJSON bằng đúng namespace trước; oldnamespaces không sửa/reseal. P3infrastructurebinding đổi vì optionalarmroute, oldruns chỉ đọc archival.

[Runtime config](runtime_config.json):controller200requests/actions,1.7Minput,total1.9048M;embedding16requests/131072input;rerank8batches/19.6608Mreserved;global1job/224requests/21.491872Minput/204800output. Những cap này là giới hạn bounded smoke, không hứaquerycomplete hay chi phí tiền. Nếu hết cap, giữpartial/chi phí, không tựextend/retry.

Người dùng đã chấp nhận P2reasoningrisk và yêu cầu lệnh chạy; các flagsconfig mới đã chốt cho phạm vi này. Giữ P2historicalNOT_PASSED_CLOSED, không đổi thànhsemanticPASS, không thêmjudge/model/pipelinephase. Codex chỉprepare; **AG/người dùng thực thi Modal theo phân công**,0providercalls bởiCodex. [LệnhAG](AG_RUN.md). Actualprovider/decoder/retrieval/quality cầnquan sát ởrunthật; không dùnglocalPASS làmF1.
