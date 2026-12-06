# Review vận hành và protocol — 06/12/2026

Reviewer `/root/audit_fresh_operations` (`tester_advanced`), read-only; Main ghi lại báo cáo. Full trace3589events gồm897request_admitted/request_result/action_started/action_result mỗi loại, thêm run_created. Không inference/deploy/network.

## Lặp

55request có progress_warning, maxcycles3/no_progress5. Ba cycles3 tại seq550/2646/3094; ba no_progress5 tại3358/3502/3550. Cả6 có ngay next action `conclude_candidate` success tại553/2649/3097/3361/3505/3553 rồi rời candidate. Không đạt điều kiện hai lượt controller tiếp tục lặp sau threshold3/6. Không gọi stop là phù hợp rule đã chốt; không suy conclusion success là đúng ngữ nghĩa.

## 38 action errors có phí

16read_case_passages sai release request_key;17conclude_candidate và5request_identity_check còn requested evidence chưa nhận/release. Tổng38/897=4,24%. Những lượt này dùng235.788input/3.784output,409,19sprovider/573,48stransport. `retries:0` không miễn chi phí các request sửa action.

RID `f9f8df726261cf18e8ad6a056408b685ffe0b78190597fefc38dedcc32fe5895`,seq317: raw `request_key:r8`, alias đúng thành `target-a4d06e77f42c14eb`, nhưng manifest `read_requests=[]`. RID `3376fbc2ee2e131f3fe8ee3c37accd03a3eaab611e8077eba22900e9b6a19c02`,seq433: pending key9462c5c04e0a9c4ce0b7, model dùng target-096e5a7c10ecbc7e. Next RID `08ea1546ca043fbc77d7ccf5d39e9cba1867e287437ec5799fcc067b0ae4ee04`,seq437 lại dùng source ref21d0…; vẫn lỗi.

Model vi phạm protocol. Pipeline làm lỗi dễ xảy ra: release field là string bất kỳ, controls vẫn hiện khi không pending, pending key20hex giữ literal trong khi target/source keys alias rN. Không thấy alias decoder phục hồi sai. Host gate chặn đúng, không nên bỏ validation. Sửa nên giới hạn enum/controls vào pending keys; giữ route release+conclude hợp lệ, không giấu mọi conclusion.

8actionerror có next action vẫn lỗi; chuỗi541→545→549 và3085→3089→3093 có3lỗi liên tiếp. AG nói tự sửa ngay lượt sau là quá mạnh.

## Reason cap

87/211reason dài đúng240characters, gồm10/16positive. Nhiều reason kết thúc giữa từ/câu. RID009546`6aadd4…` rawreason giống final, kết thúc “Candidate r6 states:”, finish_reason=stop,135outputtokens. Không chạm1024tokens, không có bằng chứng host slicing. Native maxLength240 và decoder constraints hạn chế độ đầy đủ explanation; chưa chứng minh đó gây label sai. Cần viết compact hoàn chỉnh, không mặc định tăng outputcap.

## Thời gian/chi phí

Worker12087,58s=3h21m27,58s. Controllerprovider6621,36s;transport10690,41s;gap4069,06s. Chưa phân rã đủ lifecycle/wait/RPC/checkpoint để quy toàn bộ cho GPU/host.

Gap req50resultseq199→req51admitseq202=596,88s. Helper wave firstsubmit13:10:55Z→inferredlastreceipt13:20:26Z≈571,94s; actualhelperprovider tổng38,21s.66receipt observedsubmission→receipt median151,89s,min78,42/max165,13. Runner chủ ý queueGPU rồi làm CPUlexical trướccollect; observedwait bao gồm latecollection/CPUwork, không thuầnGPU/RPClatency. Sumhelperobserved8914,89s có overlap, không phải wall.

1860submissiondescriptors nhưng963unique model/helpercalls:897controller có hai provenance records+66helpers; thêmCPU=964. Không đếm1794controller provenance thành1794calls. Tiền/GPU/CPUbilling chưa được xác minh.

## Monitoring/backfill

Finalmonitorcallgraphmtime17:21:53.816Z→checkpointtrace18:09:48.988Z=47m55s;→snapshot18:26:30.917Z=16m42slogs, tổng64m37s. Đây là finalbackfill sau inference, không phải thêm1giờmodel.

964calllogfiles:6nonempty/958empty; app/container-onlylogs vẫn cần capture riêng. Wrapper duyệt toàn generations và fulltime-range/logs tuần tự; cache tránh download lại nhưng chưa tránh mọi repeatedscan/projection. `trace-only` tách logfetch nhưng vẫn dựng lại lịch sử. Ưu tiên kiểm incrementalfrontier/traceprojection và backfilltáchfastsupervision; giữ raw bất biến. Không cần thay model hoặc tăng token để giải quyết điểm này.

Giới hạn: reviewer chưa validate từng raw helperresponse/billingUSD hoặc live owner/apps; các observation remote trong AG report là lịch sử, không phải Codex vừa kiểm live.
