# AG: thử Qwen3-Reranker-8B trên retrieval đã đóng băng

ĐọcAG_RUN.md,READY.json,REPORT.md và `pipeline_v2/docs/CM4_AG_MONITORING.md`. User giao test8B tương tự4B. Cho phép deploy riêngapp8B trênducvan122006/main,bằngmodulemode;downloadweightsrevisionpin,1tokenizerinspect8B+22score8B,tổng23methodcalls,0retry. Khôngrerun0.6B/4B,retrieval,embedding,controller,fullcase hoặcpromoteproduction. Giữ BF16/L4/batch1/cap8192/top10,khôngtruncate;khôngtựđổiGPU/precision/model/caps nếuOOM. Hai requestsđầumedian/longesttheoactualtoken8B,đãtínhtrong22.

Kiểmpinsbaselineinput/labels/receipts vàworker8Btrướcdeploy/chạy. Canonicalcampaign8Briêng;khôngcopy/xóamarkerhoặcđổioutputđểrerun. Chỉsingleoperator/check-out;localmarkerkhôngphảiremotelockđamáy. Nếuactive/unknowncall,collectsamecall,khôngresend. Khôngđụngproduction/4Bdeployment,caches,owners,grants hoặcworkloadkhác.

Theo dõi toàn bộ log xuyên suốt run: CPU/coordinator, controller, embedding/reranker, checkpoint, lỗi/retry/unknown, progress_guard và tiến triển evidence. Lưu full log ra file, không chỉ đọc dòng cuối hoặc đợi terminal. Giữ log monitoring riêng với checkpoint correctness.

Gói này khôngcócontrollerloop/progressguard;theodõiinspect→smoke2→20requestcònlại,từngadmission/submission/receiptvàmicrobatchprogress. PhânbiệtcanonicalrequestID/candidatecase/sourcehash,khôngdựavàoalias. Dừngngaymodel/source/targetmismatch,OOM,invalidscores,missingreceipt/nguycơgửitrùng;khôngauto-retry. Logimlặngthìđọcstatus/logđúngsavedcall,khôngsuychưaexecute. Khi dừngghiIDs,timestamps,receiptvàusage;chỉcancelcall/childđãchứngminhthuộccampaign,khôngworkloadkhác. Chỉcollectsamecall;khôngresumesubmitremainingcells hoặcclearcampaign. Chi phíchưađủgiữunknown.

Báo attempted/admitted/submitted/returned/accepted/executed riêng; token/provider latency, transport wait, wall time, startup và billing riêng. Giữ chi phí run lỗi/cancel/retry/unknown,khôngmặcđịnh0. Partialkhôngcomplete. Xuấtrawbillingreporttheoapp/time/resourcevàworkspacevolumephầnchưaattributable;creditskhôngxóameteredcost. Giữfullstdout/stderrquaTee vàfullapplogs cócall/containerIDs.

Sauchạy,evaluate3waytrêncùnginput. Giữ344nhãnAGcũvà2unknown,lưuartifactnhãn8Briêng. Chấmpendingblindkhôngmởmodel/rank/score/membership;khôngdùnggoldfileđểsuysemanticlabel. LưureviewID,relevant/irrelevant/unknown,reasonvàliteralrefs/attributionsourceđểCodexreview;khôngsửanhãncũthầm lặng. Nếucầnđínhchínholdlabel,báoconflictriêng,chưagộpmetrics. Candidatecasechỉtríchauthoritycóthểlàpassagehữuích nhưngkhôngtựlàidentityđúng. Chưachấmđủthìbáofloor/coverage/unknown,khôngqualityclaimhoànchỉnh.

Bàngiao3wayP@10/MRR,goldcoverage,perquerygains/regressions,đặcbiệt8335f9a2/09efad2f/e9ad001a/fe1d4395/009880,latencyVRAMvàrawbilling. Khôngsoabsolutescoresgiữamodel,khônggọishortlistcoverageCOLIEEF1. Giữappscale0cuốitheoobservedmetadata,khôngstopappkhác;xácminhprofileducvan122006/main. Không cầnxinlạiquyềnnếuđúnggóivàallowance;dừngbáoblockernếucódrift/unknown.
