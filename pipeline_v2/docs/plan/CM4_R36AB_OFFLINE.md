# R3.6a và R3.6b · So sánh retrieval trên lịch sử cố định

## Kết quả R3.6b ngày 22/12 · Dừng trước vận hành

Main đối chiếu commit `d329af7c91b71fcbec852eb47ca71a9938a5b97d` trên origin/codex/r32b-runtime-compat. SHA-256 trên Git blob khớp 54/54 mục. Theo VALIDATION_MATRIX.json và SESSION_MATRIX.csv, 91 test đạt, sáu phiên thực hiện sáu action mỗi phiên qua HTTP giả, không phiên nào COMPLETE. 29 + 29 là lượt candidate case trong shortlist. Hai phiên 016438 ghi kết luận unresolved. Chưa có bằng chứng về quyết định chọn án đúng.

CLI chính chỉ nhận registry-smoke và native-fixture, operational_ready=false. Đường thành công đã chạy worker 4f1e trước bản sửa recovery 481f. Báo cáo so AST phần giữ nguyên, chưa chạy mới toàn bộ đường thành công trên 481f. Bảo toàn root timeout UNKNOWN cùng reservation 6.081 input và 1.024 output. Không dùng lại root đó hoặc gửi lại.

## Đã duyệt ngày 22/12 · [Triển khai và kiểm độc lập R3.6b.1](CM4_R36B1_OFFLINE.md)

1. AG kiểm riêng commit trên bằng fixture mới, root ngắn. Chạy lại sáu phiên trên worker cuối, đối chiếu registry, isolation, receipt, recovery, chống gửi trùng, accounting và cleanup. Thử đi đến terminal với giới hạn fixture hiện có. Ghi bước cuối và blocker từng phiên, không ép verdict để đạt chỉ tiêu.
2. Codex Runtime chuẩn bị R3.6b.1 offline. Kiểm đường hoàn tất phiên và kết luận ở cả hai runtime bằng HTTP giả. Đối chiếu đủ từng lượt candidate case với trạng thái đã kết luận, chưa kết luận hoặc bỏ qua hợp lệ có lý do. Kiểm không vượt scope sau conclude_search_query. Tách policy tạo action giả khỏi đường vận hành dự kiến. Bổ sung CLI cho vòng đời gói bền vững cách ly, kiểm preflight, verify, seal, execute từng bước bằng transport giả, status, stop và đối soát sau gián đoạn. Giữ đường mạng thật tắt và từ chối root thật. Kiểm độc lập trên đúng commit cuối.
3. Giữ ba scope, sáu phiên và Review gốc. Chỉ đề xuất R3.6c sau khi có bằng chứng cho vòng đời đầy đủ và xác định đường transport thật cần nghiệm thu. Không cấp quyền prepare campaign, seal vận hành, inference hoặc deploy trong đợt này.

## Nghiệm thu R3.6a ngày 22/12/2026 · Mở R3.6b offline

Tiếp tục trên codex/r32b-runtime-compat từ `d46ad3d227a23abd6561cd5b3b7eefcac8c0ed31`. Đã đủ điều kiện chuyển mốc theo quyết định bên dưới. Không cần lặp R3.6a. Giữ nguyên các báo cáo gốc. Trạng thái CODEX_CHECKS_PASS_AWAITING_AG trong ACCEPTANCE.json là trạng thái của công cụ trước đối chiếu độc lập.

- Nguồn Codex tại pipeline_v2/reviews/cm4_r36a_replay/ trên commit trên. Gói AG tại pipeline_v2/reviews/cm4_r36a_ag_verification_20261222/ trong checkout E:/Git/coliee-case-retrieval. Main kiểm 10/10 checksum, HEAD của worktree AG, PHASE2_VERIFICATION.json và cả hai ACCEPTANCE.json. Kiểm lại transition_gate riêng cho từng scope trên cả hai bộ kết quả, đủ chín lớp PASS mỗi scope. Scope và usage khớp. Sáu phiên, 60 hit refs, 58 lượt candidate case, 0 request provider mới.
- Accounting lịch sử khử trùng SQ3 nằm trong SQ8 cho kết quả 421 request gồm 3 retry, 1.787.459 input và 45.129 output token. Không dùng tổng này làm ngân sách mới. Recovery ở đây kiểm prefix sạch và trạng thái kế thừa. Quyền được kiểm tại bước results. R3.6b vẫn phải kiểm quá trình đọc, fitting, delivery, cite, commit và crash/restart qua HTTP giả.
- FAIL của compat.boundary cũ phản ánh giới hạn chỉ nhận search query đầu. Giữ nguyên phép kiểm cũ. AG đã kiểm isolation tươi theo thứ tự đảo và mutation thành công trước khi Windows báo lỗi dọn thư mục tạm. Trong runner và test mới, đóng tường minh mọi kết nối SQLite trước cleanup, kiểm dọn được root mới trên Windows và giữ bằng chứng khi lỗi. Không sửa artifact R3.6a.

Áp dụng phần phạm vi chung và Prompt Codex Runtime R3.6b dưới đây. Không ghi vào thư mục R3.6a. Dừng trước R3.6c và mọi thao tác trên campaign thật.

## Quyết định ngày 22/12/2026

1. Codex Runtime triển khai R3.6a offline.
2. AG kiểm nguồn JSONL độc lập ngay và kiểm native reconstruction trên đúng commit Codex bàn giao.
3. Tạm dừng Q4.3c và Q4.4b. Dùng Review gốc, Case Profile và Advisory OFF. Không đưa Targeted Read hoặc detector vào phép đo.
4. Codex được tiếp tục R3.6b ngay khi cả hai báo cáo R3.6a đạt điều kiện dưới đây. Dừng sau bàn giao runner offline. R3.6c và mọi vận hành thật cần quyết định riêng.

Đọc AGENTS.md, CM4_CURRENT.md và [bằng chứng vòng trước](CM4_Q43C_R351_OFFLINE.md) từ main. Các chỉ dẫn vận hành pilot cũ chỉ dùng tra cứu. Không tạo hoặc prepare campaign thật, khóa pins, seal, chạy lại, resume, inference, gọi provider, retrieval, rerank hay deploy. Không thay đổi production, runtime lịch sử, quyền, guard, ledger, nhãn, snapshot hoặc gói đã khóa. Không đặt trần USD mới. Giữ giới hạn hiện hành. Không đưa credential hay dữ liệu lớn vào Git.

## Phạm vi và nguồn đối chiếu

| Query case | Search query | Seq cuối / admission | Runtime | Số candidate case BASELINE / CONTEXT |
|---|---:|---:|---|---:|
| 016438.txt | 5 | 723 / 724 | a250c88 | 10 / 10 |
| 053591.txt | 3 | 385 / 386 | 638ebda | 10 / 10 |
| 053591.txt | 8 | 957 / 958 | 638ebda | 9 / 9 |

Đây là ba phạm vi chẩn đoán, sáu phiên logic, 58 lượt candidate case. Ghép bằng full search_query_id, query_case_id, need_id và lineage. Thứ tự SQ chỉ để tra cứu. Lấy ID và request_id từ R351_PREFIX_CONDITIONS.csv, đối chiếu inventory và sự kiện. Không chọn theo gold. Không thay nhóm nếu lỗi. Chỉ diễn giải tác động cục bộ trên lịch sử đã cố định.

- Gốc capture tại cache/ag_r32a1_20261219/adapter_manifest.json, mục capture_inventory, năm ledger trong capture_root/ledgers/. Digest manifest và ba prefix nằm trong tài liệu vòng trước. Kiểm lại từ byte JSONL gốc trước admission. So SQLite theo seq và nội dung sự kiện, không dùng JSON serialize lại làm hash gốc.
- Gói AG tại pipeline_v2/reviews/cm4_r351_prefix_reconciliation_20261222/. Dùng thêm lineage R3.3, shortlist R3.4, packet và điểm B2 đã khóa. E:/r3b/p chỉ đọc, không khởi tạo controller trên root này.
- SQ8 giữ lịch sử gốc đã có kết luận 038147 ở SQ3. Giữ cả kết luận cũ về 033345 của 016438 theo đúng need. Không nối kết quả SQ3 mới sang SQ8, không dùng kết luận cũ thay verdict mới. Loại mọi dữ liệu tương lai khỏi state. Chỉ dùng phần sau biên làm đối chứng hoặc lấy observation đã khóa cho bước đang thử.

## Prompt Codex Runtime · R3.6a

Tiếp tục codex/r32b-runtime-compat từ e690cb89f6e4713c6b2e4c69011854371eb02e8f, tham chiếu runner a4544ef. Chỉ ghi pipeline_v2/experiments/cm4_r36_replay/ và pipeline_v2/reviews/cm4_r36a_replay/. Dùng .venv/Scripts/python.exe, root thử ngắn và mới. Main giao implementer và tester_advanced kiểm độc lập bản cuối. Giữ runner cũ để đối chứng. Dùng fixture, mock và bản sao kiểm thử cách ly, chặn mạng.

1. Xây CLI kiểm offline xuất từng lớp PASS, FAIL hoặc UNKNOWN kèm lý do, hash và nguồn. Kiểm compat.boundary, chuỗi request/action/result, prefix, PLAN, source, asset, runtime pins và observation BASELINE. Đối chiếu đủ thứ tự hit refs và danh tính candidate case của cả hai biến thể với B2.
2. Tách kiểm mô phỏng state.fork_states khỏi kiểm native. Dùng đúng runtime từng nhóm trong process cách ly để dựng lại state trước admission và thử áp observation qua đường native trên fixture. Đối chiếu lịch sử, pending, source gate, grants, quyền cite, evidence, cache, recovery, verdict cũ, usage và ngân sách còn lại. Không coi đếm excerpt là proof quyền. Xác minh quyền phát sinh đúng bước, không tự cấp quyền từ refit.
3. Kiểm hai bản sao cùng prefix có chung trạng thái đầu sau khi loại trường định danh phiên đã giải trình. Chỉ cho phép khác biệt do observation và hệ quả hợp lệ. Thử ghi vào một bản sao và kiểm bên còn lại, parent, SQ khác không đổi. Đổi thứ tự chạy phải giữ kết quả. Replay không gửi mạng và không ghi vào nguồn.
4. Test sai biên, thiếu event, khác PLAN hoặc hash, sai runtime, sai need, lẫn observation, thiếu proof, quyền hết hạn, lẫn SQ3/SQ8, prefix lồng nhau, ngân sách đã dùng và trạng thái in-flight. Không dùng trạng thái READY cố định. Đo CPU, RAM, thời gian, ghi rõ lớp không tái hiện được.
5. Commit và push checkpoint riêng. Bàn giao REPORT.md, AG_HANDOFF.md có lệnh CLI, ma trận sáu phiên, lệnh test, checksum, phiên bản và giới hạn. Chờ báo cáo AG cùng commit trước khi mở R3.6b.

## Prompt AG · Hai lượt kiểm độc lập

Chỉ ghi gói mới pipeline_v2/reviews/cm4_r36a_ag_verification_<date>/. Dùng nguồn chỉ đọc, không vá CLI, không sửa gói gốc.

1. Chạy ngay. Kiểm hash năm ledger, chín biên R3.5.1 và hai đối chứng SQ1 theo SQLite. Đối chiếu hai hash đối chứng với manifest pilot cũ. Tính ba hash prefix mục tiêu độc lập, kiểm B2, liên kết state trước admission, quyền, cache, recovery và usage. Ghi rõ phần chưa thể xác nhận trước CLI. Không tạo manifest vận hành.
2. Sau khi có commit R3.6a, dùng checkout cô lập đúng SHA, kiểm lại CLI bằng dữ liệu đã đối soát. Độc lập so state, quyền, prefix, 58 lượt candidate case và accounting. Kiểm fixture âm sai biên, thiếu proof, lẫn session và rò state giữa hai SQ của 053591. Không chỉ đọc cờ PASS từ CLI. Ghi từng sai lệch, bằng chứng và checksum trong báo cáo mới. Dừng trước prepare. Gửi kết quả cho Codex qua bàn giao của người dùng.

## Điều kiện tự chuyển sang R3.6b

Codex và AG phải ghi cùng full commit và nguồn đầu vào tương ứng, kiểm đúng ba prefix, sáu phiên, thứ tự observation, native reconstruction, quyền, isolation, recovery, accounting và kiểm âm bắt buộc. Chỉ chuyển khi mọi điều kiện bắt buộc có bằng chứng đạt. Chưa cần runner mới hoạt động để đạt R3.6a. Chỉ có hash, mô phỏng, im lặng hoặc thiếu báo cáo AG đều chưa đủ. FAIL hoặc UNKNOWN bắt buộc chặn bước phụ thuộc. Sửa lỗi trong phạm vi rồi kiểm lại trên cùng commit mới. Đổi kiến trúc hoặc phạm vi cần quyết định riêng.

## Prompt Codex Runtime · R3.6b có điều kiện

Tiếp tục từ commit R3.6a đã nghiệm thu trên cùng nhánh. Chỉ thêm runner thử nghiệm và test trong pipeline_v2/experiments/cm4_r36_runner/, bàn giao tại pipeline_v2/reviews/cm4_r36b_runner/. Tái dùng module đã kiểm, giữ đường cũ và các khóa lịch sử. Không nới allowlist cũ hay mở scope tùy ý.

- Ràng buộc ba scope đã duyệt bằng ID đầy đủ, prefix digest, runtime, PLAN, nguồn và observation. Khóa phiên gồm scope và variant. Chặn session thiếu, thừa, trùng hoặc lệch cặp. Mỗi phiên dừng trước search query kế tiếp. Phân biệt session có cùng native request ID.
- Giữ một registry điều phối, guard, chống gửi trùng và kế thừa ngân sách. Giữ usage gốc ở từng state, khử trùng báo cáo theo sự kiện lịch sử đã xác minh thuộc cùng ledger. SQ3 lồng trong SQ8 không cộng hai lần. Không dùng tổng 1.150 request của chín nhóm cho ba nhóm. Phân tách usage mới, lỗi, retry, UNKNOWN và phần còn in-flight.
- Test bằng fixture và HTTP giả trên đủ sáu phiên, hai SQ cùng query case, thay đổi thứ tự, crash/restart, mất registry, receipt sai phiên, timeout, STOP, trạng thái chưa rõ và regression runner cũ. Không gửi lại khi outcome chưa rõ. Giữ đường native, không bỏ kiểm pin hoặc quyền.
- Kiểm độc lập bản cuối, commit và push riêng, bàn giao REPORT.md, CLI, schema, kết quả, giới hạn và hướng dẫn nghiệm thu. Không tự chuyển sang R3.6c hoặc vận hành thật.
