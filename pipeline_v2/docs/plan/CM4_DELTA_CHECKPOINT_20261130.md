# CM4: checkpoint theo delta, tách khỏi snapshot toàn bộ

## Completion và run mới — 01/12/2026

User đã giao sửacompletion/queue vàchạyán mới. Đãtáchfinalinsufficient khỏiworkflowpending, giữ41cặpchưafinaltrongactivequeue và188finalunresolved nguyênnhãn. Hostreadoncebudget giữ; Delta backendkhôngđổi. [AG_RUN án053591](../../reviews/cm4_fresh_053591_20261201/AG_RUN.md) dùngstagefresh-case/0importhistory, cùngmodel/chunk/rerank/corpus/snapshot, khôngunknown/cachesold065831. Chọnán bằngsource-onlymetadata; goldđápánchỉsau terminal. Bundle48db6ff83182ea36c05b844b/208pins/5uploadfiles20,33MB,0remote bởiCodex. Main69+21tests vàactualworker/deltarestorePASS; chưaliveoutcome. AGchạy1ánthật rồi evaluatecảpartial, khôngcầnthêmlivegate.

## Kết quả solver 01/12/2026 và giới hạn kết luận

Run thực thêm99calls saugen272 đãterminalpartial2450,614req/608act,khôngcomplete. [REPORT/audit/evaluation](../../reviews/cm4_clean_partial_20261201/REPORT.md) giữhashes302/303/tail/native/trace,observedpartialF1=0/final_micro=null. Manifest nhỏ763B–2,7KB không phải tổngdelta payload:gen3022050Bthamchiếu2,2MBtail;chưađủallchainmetricsđểclaimmọibarrierzeroDBbackup. GPUcócoldstart/replacement, khôngchạyliêntụccùngcontainertrọnrun.

Hostbottleneck mới xác minh nằm ởbudgetguard:state.requestsgetter deepcopiescollection mỗi receipt. Sửa localreadonce,benchmarkactual515req15,018s→0,083s,quyếtđịnhbudgetgiữ;chưadeploy/newbundle/wholecloudspeedclaim. Khôngđổ2364sreplygapchocheckpoint. Unknownembeddingcũvàcompletioncoi188finalunresolvedlàunfinished làhaiđiểmriêng;chưađổipolicy/model/semantics. Tiếp theo thảoluậnquytắccompletion/queryclosure vàphạmvi mới,khôngdùngold5eplanđểrerunchưaxửlý.

## Đã đạt cloud gate gen272; chuyển sang chạy hết án

Gate thực tế2053events/469MBDB đã persist/restore trênVolume: base một lần,3tails khôngfullSQLitebackup,7rows3,86MB1,601s và0rows0,861/1,076s. Raw/state/projection/oldowners đúng,0model,cloudbillingunknown. Không cần chạy lại gate/smoke trướcsolver.

Đã chuẩn bị clean-boundary stage riêng `continue-clean-boundary`, source2053events giữabortcũ đúngmộtlần vàkhôngredispatchaction2053. [AG_RUN chạy tiếp thật](../../reviews/cm4_gen272_clean_20261130/AG_RUN.md) dùngbundle5e2156f4de392ff75f5bec36/206pins/11uploadfiles39,34MB,plan `cache/g272c`;controller814/helper7/8/cache5 vàhistoricalcosts giữ. Model/prompt/phases/caps không đổi. Main43quicktests+actualworker325,681sPASS,independentfinalreview chưa códoagentusage-limit. SauAGsolverterminal mới đánh giángữnghĩa/gold/F1; source/bundle/gate cũ giữlịch sử.

## Mốc nguồn mới gen272 — 30/11/2026

AG đã chạy oldpre-effect từgen88 đếngen272 rồi hủy. Fullbackup và audit gen272 đã đạt2053events/515requests/509actions, lastaction2053 xong, không pending/active/inflight; oldabort1697 giữ. [Audit-final](../../reviews/cm4_gen272_state_audit_20261130/audit-final.json) sửa số508 trong AGsummary bằngDB+finalsealedtrace509. Remaining814controller/helper7/8/cache5. Vì nguồn đã tiến thêm89calls, các kế hoạch gate/successor gen88 bên dưới chỉ là lịch sử.

[AG_RUN CPUgate gen272](../../reviews/cm4_gen272_delta_gate_20261130/AG_RUN.md) dùngsourceGEN9038.../DB55944.../2053events, dedicatedgateclaim giữ oldglobal+2grants, khôngmodel/solver. Saucloudpersist/restorePASS mới chuẩn bị clean-boundary successor riêng nhập2053events, không thêm abort hoặc resend89calls. Không thay model/prompt/phases/caps hoặc mở semanticgoldgate. LocalMain24testsPASS, actualprojectionfull2053PASS bởiimplementer/reviewer; cloud/preemption/solver chưađạt. Chi tiết vàpins ởreviewmới.

## Cập nhật triển khai 30/11/2026

Đã triển khai local backend V2, writer registry/IPC/effect integration, parent refs, terminal telemetry riêng và CPU-only persist/restore gate. 62testPASS2,328s + actualworker gen88/delta restore1testPASS185,866s; benchmark thực đầu/giữa/cuối ghi trong [REPORT](../../reviews/cm4_delta_checkpoint_20261130/REPORT.md). Medianlocalcuốirun4,130s→0,045s/barrier,no-opcommit;chưaCloudVolume/model/speedupclaim. Independentwriterreview có nhưng reviewerusage-limited trước finalacceptance;Mainhoàn tất tests.

**[AG_RUN hiện hành chỉ CPU gate](../../reviews/cm4_delta_checkpoint_20261130/AG_RUN.md)**,bundle4e15f7e2d0ef8ef173244632/203pins,finalplan `cache/cm4-delta-run-20261130-final`. Không dùng oldc80/bfb922plans. Chưadeploy/remote/inference bởiCodex. Phần phía dưới giữ đề xuất và tiêu chí gốc để đối chiếu; các giới hạn chưađạtcloud/preemption/retention được ghi trongREPORT.

Ngày 30/11/2026. Đây là đề xuất, chưa triển khai hoặc deploy. Không sửa checkpoint đã seal, code chạy hay kế hoạch resume đã prepare. Lượt khảo sát không gọi Modal/model.

## Vấn đề đã đo từ run thật

Ở gen88, snapshot tham chiếu tổng 1.149.283.953 byte. Riêng DB events là 346.779.648 byte. `Checkpoints._write` hiện duyệt toàn cây work/m3_runtime, backup từng SQLite, hash file và hash blob đã tồn tại; DB đổi thì tạo một blob nguyên file mới. Tái dùng blob giúp tránh một phần ghi mới nhưng không loại bỏ backup/hash toàn lịch sử.

So sánh metadata gen84–88 đã seal:

| Chuyển generation | DB events đổi? | Tổng byte của blob mới so với generation trước |
|---|---|---:|
| 84 → 85 | Không | 2.240.691 |
| 85 → 86 | Không | 2.250.341 |
| 86 → 87 | Có | 359.125.811 |
| 87 → 88 | Không | 11.252 |

Đây là byte của blob nguyên file mới, không phải số đo network/billing thực của Volume. Cả generation85/86 vẫn làm công việc backup/hash dù DB không đổi.

113 events sau source1583 chiếm 35.119.140 byte record mới. Trong số đó có 27 action mới; action_result gần cuối khoảng 1,25 MB/event. Request_admitted mới khoảng 9–37 KB. Delta không mặc nhiên chỉ vài KB. Mục tiêu là không đọc/copy lại hàng trăm MB lịch sử khi chỉ có một ít dữ liệu mới.

## Phương án chọn

Giữ một snapshot gốc bất biến và lưu chuỗi delta có seal. SQLite trên đĩa local vẫn phục vụ chạy hiện hành; dữ liệu phục hồi bền vững là snapshot gốc + event suffix + các artifact mới + manifest liên kết chúng.

```text
Snapshot gốc đã kiểm hash
   └─ delta 1: events mới + artifact refs + effect states
        └─ delta 2: events mới + artifact refs + effect states
             └─ ... → snapshot gộp mới khi cần
```

Không thay model, prompt, phases, source refs, offsets, semantic event hoặc policy lựa chọn án trong đợt đầu. Chưa tối ưu việc lặp cm_context trong event; trước hết loại chi phí xử lý lại lịch sử khỏi đường chờ provider.

### 1. Tách nguồn bất biến khỏi cây dữ liệu đang chạy

- Corpus, index, snapshot Qdrant, lịch sử parent và proof cũ được tham chiếu bằng manifest/hash của nguồn đã seal.
- Không copy parent vào active work rồi quét/backup lại các DB lịch sử ở mỗi barrier.
- Verify nguồn khi khởi động/import; giữ parent cần thiết để restore. Chưa xóa hoặc garbage-collect nguồn cũ trong đợt này.
- Mutable roots chỉ chứa phần thực sự thay đổi của attempt hiện hành.

### 2. Persist đuôi event thay cho backup toàn events.sqlite3

- Duy trì cursor bền vững theo store. Xuất các record đã commit sau cursor, có seq đầu/cuối, số record, SHA, parent manifest hash và source/base binding.
- Giữ nguyên nội dung event và thứ tự. Không đổi JSON hoặc tạo trạng thái suy luận để giảm byte.
- Khôi phục bằng copy snapshot gốc sang SQLite local rồi áp dụng delta đúng một lần. Bác thiếu seq, trùng seq có nội dung khác, sai hash hoặc sai parent.
- Cursor chỉ tiến sau khi delta và manifest đã commit thành công. Commit chưa rõ không được suy ra đã lưu hoặc cho phép gửi lại provider.
- Có thể nén delta, nhưng hash/provenance của dữ liệu gốc và encoding phải rõ. Đo sau bước delta trước khi chọn compression hay đổi schema.

### 3. Artifact bất biến ghi một lần

Frozen request/manifest, payload, provider raw result, evidence và helper receipt có content hash, size, request/action identity. Ghi blob mới một lần; manifest delta chỉ thêm ref mới. Không chạy rglob/hash lại toàn bộ các artifact cũ.

Writer phải đăng ký artifact mới vào inventory trước khi barrier ACK. Mtime không phải bằng chứng file bất biến. Artifact đã đăng ký mà bị sửa hoặc thiếu phải fail closed.

### 4. Giữ barrier bền vững quanh effect, làm payload barrier nhỏ

| Thời điểm | Phải lưu bền vững trước khi đi tiếp |
|---|---|
| Trước generation/helper request | Admission, budget reservation, frozen request/artifact refs, effect attempt và các event chưa flush |
| Sau khi có call ID | Call ID gắn đúng request/effect; lỗi commit thì giữ trạng thái chưa rõ, không gửi lại |
| Sau khi nhận raw result | Raw result, call binding, token/finish metadata; chưa được dispatch từ output bị cắt |
| Trước provider kế tiếp hoặc kết thúc run | Accepted receipt, exposure và local action events đã phát sinh sau raw barrier |

ACK chỉ trả khi tất cả blob/delta được manifest tham chiếu và chính manifest đã commit thành công. Các store thuộc cùng barrier phải có consistent cut: worker tạm ngừng mutation hoặc dùng transaction/lock thích hợp, ghi rõ cursor/version của từng store. Backup từng DB độc lập không đủ để chứng minh toàn state nhất quán.

Nếu crash sau raw barrier nhưng trước accepted receipt/action barrier, resume phải revalidate cùng raw theo frozen schema/refs rồi xác định pending/started/completed action bằng ledger; không gửi lại model hoặc tự coi evidence đã delivered. Call chưa xác định thật sự vẫn giữ unknown và không tự resend.

### 5. Có registry cho toàn bộ state cần phục hồi

Không chỉ làm delta cho controller rồi bỏ các DB khác:

- Controller events: adapter theo seq.
- Embedding events: adapter theo id append-only.
- Helper RPC journal/cache: artifact bất biến và reservation/call/receipt refs.
- M3 attempt DB và các DB có update: adapter logical state/version đã kiểm, hoặc snapshot riêng khi store đó đổi trong giai đoạn chuyển tiếp.
- Mutable correctness store chưa có adapter phải bị báo rõ; không âm thầm loại khỏi checkpoint.

Khởi đầu có thể dùng fallback snapshot cho DB phụ nhỏ. Controller-only barrier không được snapshot lại DB phụ không liên quan và mọi DB parent bất biến.

### 6. Tách log khỏi correctness barrier

Heartbeat/stdout/stderr và trace chẩn đoán ghi theo các đoạn tail, flush riêng hoặc gộp khi tiện. Chúng không chặn model vì đang append. Failure diagnostic và receipt/evidence cần quyết định resume nằm trong durable journal riêng, không chỉ trong stdout.

Log chưa flush có thể thiếu một đoạn khi crash; admission, call ID, raw response, budget và action state phải giữ đúng chính sách barrier. Cần phân biệt hai mức bảo toàn này trong báo cáo.

### 7. Snapshot gộp dùng để giới hạn replay

Tạo snapshot toàn bộ khi chuyển định dạng lần đầu, khi chain/replay vượt ngưỡng đã đo, và ở điểm kết thúc nếu cần bản export độc lập. Snapshot gộp không nằm trên đường chờ từng provider call. Chỉ công nhận snapshot mới sau verify/seal đầy đủ; giữ chuỗi cũ đến khi nghiệm thu.

Không chọn mặc định “mỗi20lượt” khi chưa có đo replay và chi phí compaction. Đầu tiên để chain ngắn, giữ toàn bộ lịch sử và đo trước khi thêm chính sách retention.

## Các cách không chọn làm hướng chính

| Cách | Hạn chế so với delta logic |
|---|---|
| Chỉ checkpoint toàn bộ thưa hơn | Mỗi lần vẫn phụ thuộc kích thước lịch sử; cần giữ riêng các barrier admission/call/result |
| Chia SQLite thành chunk rồi hash mọi chunk | Có thể giảm byte ghi mới, nhưng vẫn quét DB lớn; không xử lý triệt để chi phí host |
| Chép WAL/SQLite đang mở trực tiếp | Đòi hỏi bằng chứng transaction/checkpoint/reset/restore phức tạp; không phải bước sửa nhỏ |
| Giữ GPU nóng lâu hơn | Có thể giảm cold start nhưng không loại chi phí host; cần tính billing riêng |

## Triển khai và điều kiện nghiệm thu

1. **Đo và lập registry:** tách thời gian quét, backup, hash, ghi blob, serialize manifest, commit/ACK. Tính byte đọc/ghi local và byte blob mới; không gọi chúng là network transfer đã đo.
2. **Làm delta store + restore offline:** dùng gen88 làm base bất biến; thử cùng chuỗi event và artifact thật. Reader định dạng cũ vẫn còn; không sửa nguồn cũ.
3. **Nối effect barrier và writer registration:** controller, embedding, reranker, M3; chuyển log ra khỏi barrier. Không auto retry hoặc tăng caps.
4. **Fault injection và replay:** crash trước/sau admission commit, spawn, lưu call ID, nhận raw, accepted receipt, action start/result và compaction. Kiểm không mất/đếm lặp việc, không nhân provider submission và không tạo exposure từ dữ liệu chưa nhận.
5. **Benchmark cùng workload đầu/giữa/cuối run:** cùng logical events, refs, actions, cache consume, warnings, prediction, reported/charged usage và unknown state. Đo wall/CPU/IO/bytes/restore p50/p95 khi đủ mẫu. Chứng minh checkpoint thường không còn backup/hash toàn DB hay parent history; định lượng kết quả rồi mới hứa tăng tốc.
6. **Cloud:** một thử nghiệm CPU không model để kiểm persist/restore/kill; sau khi đạt mới một đoạn continuation thật. Gói code binding mới và attempt/ownership hợp lệ; không resume namespace cũ bằng code đã đổi.

Không cần thêm model judge hoặc thay nghiệp vụ COLIEE. Những call thật sự unknown vẫn cần same-call recovery hoặc bằng chứng riêng; delta checkpoint không tự giải quyết khoảng trống spawn→callID.

## Tác động đến gói resume hiện có

Gói c80a9a... đã prepare chưa bị sửa hoặc chạy trong lượt đề xuất. Đề nghị ưu tiên tối ưu checkpoint trước lần full run kế tiếp; sau khi triển khai phải prepare overlay/contract mới và kiểm lại binding. Không vừa sửa production code vừa cho AG chạy gói đã seal cũ.

## Căn cứ khảo sát

- `pipeline_v2/deployments/modal_cm4_runtime/checkpoints.py`: full rglob/SQLite backup/hash/copy/verify.
- `pipeline_v2/experiments/cm4_modal_runtime/effects.py`: attempt/submitted/returned barriers.
- `pipeline_v2/agent_harness/ledger.py`: append-only controller events và read_after.
- `pipeline_v2/m6_hybrid.py`: embedding events append-only.
- `pipeline_v2/experiments/cm4_gpu_schedule/journal.py`, `cm4_modal_runtime/cloud_wave.py`: helper admission/reservation/submission/receipt.
- Sealed gen84–88 metadata trong `cache/cm4-account-unknown-quick-20261130/recent-generations` và DB gen88 SHA3715a374...; chỉ đọc bằng SQLite mode=ro&immutable.

Reviewer độc lập đã phản biện proposal: ưu tiên logical suffix, giữ consistent cut và cả3effectbarriers, không bỏ DB phụ, không dùng log làm correctness source và không hứa delta vài KB. Chưa triển khai hoặc benchmark thiết kế này.
