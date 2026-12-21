# Q4.1 — Bàn giao CLI và dữ liệu tái hiện

Nhánh `codex/review-quality` từ `c039e3c`; kế hoạch main `1a9cdca`, evaluation commit `0d1d5b4`, runtime pilot `a4544ef`. Đọc [REPORT.md](REPORT.md), [MODEL_ASSESSMENT.md](MODEL_ASSESSMENT.md), [SCHEMA.md](SCHEMA.md), [INDEPENDENT_LOCK.json](INDEPENDENT_LOCK.json). Chỉ audit offline, không tạo/prepare/resume/controller/inference/retrieval/rerank/deploy, không đổi prompt/runtime/extractor/pins/nhãn. Case Profile và Advisory vẫnOFF; không mở46nhóm hoặc ba phiên dở.

Chạy từ checkout cách ly đúng commit bàn giao; Python từ venv hiện có. Nguồn `E:/r3b/p` chỉ đọc. Thay `<NEW_ID>` bằng tên thư mục **chưa tồn tại**, mọi output vẫn trong thư mục audit. Không chạy trên `p4_locked_final.json` lỗi alias, không merge nhánh evaluation. `audit.py` lấy LOCKED_OUTPUTS bằng gitshow commitpin và verifySHA878bc044…527004; thiếu commit/source/WAL/hash/binding là blocker, không sửa nguồn để vượt kiểm.

```powershell
$q41Python = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
$q41Dir = 'pipeline_v2/reviews/cm4_q41_citation_audit'
$q41New = "$q41Dir/local/<NEW_ID>"
& $q41Python -B "$q41Dir/audit.py" --pilot-root E:/r3b/p --output "$q41New/audit"
& $q41Python -B "$q41Dir/profile_audit.py" --pilot-root E:/r3b/p --output "$q41New/profile"
& $q41Python -B "$q41Dir/profile_compare.py" --audit "$q41New/audit/AUDIT.json" --profiles "$q41New/profile/PROFILES.json" --pilot-root E:/r3b/p --output "$q41New/profile_comparison"
& $q41Python -B "$q41Dir/authority_audit.py" --audit "$q41New/audit/AUDIT.json" --pilot-root E:/r3b/p --output "$q41New/authority"
& $q41Python -B "$q41Dir/verify_source_bytes.py" --audit "$q41New/audit/AUDIT.json" --pilot-root E:/r3b/p --output "$q41New/source_bytes"
& $q41Python -B "$q41Dir/decision_history.py" --pilot-root E:/r3b/p --output "$q41New/history"
& $q41Python -B -m unittest discover -s "$q41Dir" -p 'test_*.py' -v
```

Giữ gói cũ và checksum, so CSV mới với committedPAIR/DECISION/EVIDENCE/Profile tables. Performancewall/CPU có thể khác; không patch summary cho khớp. SOURCE_INVENTORY chứa đường nguồn máy đã kiểm; khi chuyển máy cần nguồn read-only đúngpin và cơ chế path đúng contract, không chỉnhmanifest gốc. File `.bin` name làstorageID, khôngrawSHA; sourcehash phải đọcbytes và đối chiếu session manifestpins.

Mốc nghiệm thu:94pairs49/45;77conclusions43/34,17pending6/11;77decisionattempts,477postfitliteralrows,293rows đượcconclusion chọncite; sourcehash trước/saukhớp. Officialresponse schema77/77match;29tooldescriptorUNKNOWNdo`ready` không đồng nghĩa schemaresponsefail. Packetrole2match/75UNKNOWN không chứng minh quyềnciteđầyđủ; khôngresetpacket, khôngstripready/aliasđểépPASS. Hostproofkhông phải networkcapture hoặc semanticgold.

Profile104source-role/73unique/1.352fieldinstances; currentdecisionvalue rows159đãvisible,4offline/partial,843missing,221pending.4newrowsđềujudgesinferred, khôngnângthànhexplicit. Upperbound22CORE/22WITH_JUDGESbỏqua needeligibility/fitting, không phải sốrequest sẽinject. Không bậtprofile từ audit.

Khóa nhận định trước khi nối EVALUATION. Gói hiện tại đã có6findingfileSHA khóa; `publish_findings.py` là bước authoringmộtlần và cố ý chặn lockđãtồn tại, **không chạy lại đểghiđè gói bàn giao**. Reviewer mới ghi nhận định/checksum riêng trong output mới trước khi đọc kết quả audit khác, ghi rõ priorlabelsđãbiết. Không lấy nhãn pilot hoặc Q4.2/R3.3 làm đầu vào cho bảng nhận định ban đầu.

Sau khi xác minh lock, có thể kiểm bước post-lock chính thức và giao nhận vào thư mục mới:

```powershell
& $q41Python -B "$q41Dir/join_evaluation.py" --report-dir "$q41New/evaluation_join"
& $q41Python -B "$q41Dir/delivery_audit.py" --report-dir "$q41New/final_checks"
& $q41Python -B "$q41Dir/artifact_inventory.py" --verify
```

Join chỉ đọc EVALUATION từ đúng0d1d5b4 sau khi6findinghashkhớp, không tự đọc officiallabelsfile/nhãnneedmới. Nhãn chấmquerycaseofficialID, chưa là citation-target semanticgold; không sửa bảng đã khóa để khớp TP/FP/FN. Không gộp003821/004608IDs hoặc chuyển17pendingthànhnegative. Dừng sau khi lưu tables/checksums/bất đồng; Main hội tụ với các audit khác sau khóa riêng.

Raw postfit/context/profiles/ledger lớn chỉ ở ignoredlocal, khôngcommit. Ctrl+C dừng scriptđọc; giữ log/output dở, chạy lại thư mục mới sau khi xử lý input đúngquy trình. Không source write hoặc backgroundservice. Chi phí provider mới/request/token đều0; không có lệnh execute/status/stop runthật trong gói này. Vận hành ngoài audit chỉ theo [CM4_AG_MONITORING.md](../../docs/CM4_AG_MONITORING.md) và authorization riêng; khôngresumeđểlấyevidencebổsung. **Dừng sau Q4.1.**
