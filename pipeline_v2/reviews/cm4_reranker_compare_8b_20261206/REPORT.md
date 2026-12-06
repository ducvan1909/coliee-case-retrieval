# Replay Qwen3-Reranker-8B trên cùng retrieval

Ngày06/12/2026. User yêu cầu test tương tự4B. Codex chuẩn bị local, AGdeploy/chạy trênducvan122006/main; không tự gọiModalinference/deploy. Chưa có kết quả8B.

Giữ exact22requests/1643passages của `cpu-qwen38-053591-paired-20261205-01`, inputbinding `96efbe26e200cadcea6ba06e75fb0d2d359ec6523d1079b100e1016d76fd3e46`. Input và lịch sử0.6B/4B ở `../cm4_reranker_compare_20261206/`, không sửaseal/labels/receipts. So sánh3model trêncùngpool50/top10passages,instruction,sourcehash/spans,sorting(-score,case_rank,hit_ref),cap8192,khôngtruncate. Khôngrerunretrieval/controller,khônggoldleak vào model.

Model8B revision `77d193c791ed757ca307ee72715aa132723da912`,BF16,batch1,L4. HFmetadata8.1885Bparameters,weightsstorage~16.39GB; riêng trọng sốBF16~15.25GiB chưa gồmactivation/framework. Actualinputtrướcmax639tokens4B;8Binspectorđolại. Chưađokhả năngfit;khôngclaim8BvừaL4trướcrun. Chạyrequestmedian vàlongesttokenđầu,đãtínhtrong22;OOM/modelmismatchdừng,khôngtựđổiquantization/GPU/batch.

Allowance23remotemethodcalls=1tokenizerinspect8B+22score8B,0retry. Tái dùng0.6Bsavedscores và4B22receipts đãxácminh,khônggọilạibaseline. Baseline4B0.6Bparity2calls đãexactởcampaigntrước;worker/code/modelpins lịch sử phải kiểmtrướcchạy. Historical4Bgiữnguyênbatch1/0.6Bbatch8;latencykhácngày/coldstartnênbáomatchedrequestwarm/coldriêng,khôngsize-onlyclaim.

NhãnAGcũ344boolean/346items,2unknowngiữmẫusố;nguồnnhãnchưa córeasonstừngitem. Sau8B,evaluatorxuấtuniontop10cả3modelvàpendingitems mới/unknown;AGchấmblindkhôngxemmodel/rank/score,ghi lýdo/refsởartifactriêng,khôngghiđènhãncũ. Reusefrozenlabelsđểgiữconsistentbaseline;conflictphảibáo,khôngsilentlyrelabeleval. P@10/MRRtheonhãnkhácgoldfilecoverage vàcandidateidentity. Báocảregressionqueries,khôngchỉtrungbình. MộtquerycasekhôngchứngminhCOLIEEF1 hoặcgeneralization.

App/cache/campaign8Briêng,khôngproduction hoặc4Bdeploymentchange. Modulemodedeploybắtbuộc;localimportmetadata/narrowimagelayoutphảiquatest. Canonicalcampaignmarkerlocalchặnnewoutputresend,collectonlysavedcall;khôngmultimachinefence,AGsingleoperatorvàrecheckliveapps/campaign. Rawbillingphảixuấtriêng,giữstartup/download/idle/fail/unknowncost;khôngdựavàocreditszero. XemREADY/VALIDATIONcuốivàAG_RUN/AG_PROMPT.

## Nghiệm thu local

17testsPASS gồmfull23callsmock,unknowncollectsamecall/newoutputnoresend,wirekhôngleakbaseline/labels,labelconflictreject,modulemetadata2functions vànarrowimageimport. Actualsourcevalidate22/1643/344labels;portableBASELINE120pinsbinding `e89d49f2d867588c61c1faf800b37c6d847dbe0b30ea8e3d0b1327f5d17f0706`. Threewayselfcontrolgán8Bscore=4Bscore táitạođúng4B P@10=0.6/MRR=0.7356060606,unionreview346/pending2;đây làkiểmevaluator,không8Bqualityresult. Reviewerđộclậpxácnhậnkhôngblockerlocalcònbiết. Old4B14pinsvẫnPASS. AG_RUNCLIargvvalidate/run/collect/evaluateđãparseofflinePASS. Chưađụngcampaign hoặc deploy/inference8B.
