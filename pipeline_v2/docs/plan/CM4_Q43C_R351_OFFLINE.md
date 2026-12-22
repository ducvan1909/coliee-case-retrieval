# Q4.3c và R3.5.1 · Hai nhiệm vụ song song đã duyệt ngày 22/12/2026

## Tổng hợp sau bàn giao ngày 22/12

**Q4.3c · 6a4cea5.** Đoạn [1053,1490) chứa p.299 còn trong comparison context nhưng bị bỏ ở passage_review._comparison_rows khi cửa sổ đang đọc cùng phía và include_active=False. Adapter C giữ các khoảng nguồn cũ trong hai ca bằng retention có chọn lọc trước fit. Chi phí input tăng 103 và 38 token so với B, vẫn thêm một request mỗi ca so với A. D không khả dụng vì quyền revisit không cho tự thêm text chưa hiển thị. Chưa có bằng chứng tăng TP. Lỗi Windows 3221225477 sau commit mock, trước NEXT_PREPARED ở ca 064454 chưa rõ nguyên nhân dù retry cùng mã thành công. Full Source Gate, quyền cite và adaptive cut chưa đủ bằng chứng. Giữ prototype, không đưa vào phép đo retrieval.

**R3.5.1 · Gói AG tại pipeline_v2/reviews/cm4_r351_prefix_reconciliation_20261222/.** Main kiểm 6/6 checksum. AG xác nhận 8/9 search query có trùng candidate case từng kết luận và 7/9 trùng mục tiêu, tương ứng 7/10 cặp mục tiêu. Cả chín biên có dữ liệu để nghiên cứu so sánh cục bộ. cond_grants_evidence_recorded được gán PASS trong script với số đếm excerpt và ref. Đây chưa phải xác minh quyền. Chi phí lịch sử đã biết cũng chưa xác minh ngân sách còn lại. Hai đối chứng xác nhận liên kết byte và sự kiện, chưa thay thế chạy native.

### Đối chiếu bổ sung của Main trên capture R3.2a.1

Nguồn ngoài thư mục pilot mà AG đã kiểm là `cache/ag_r32a1_20261219/adapter_manifest.json` (SHA-256 `b4ff09521af9dc5c17a29f3abd3620b1eb7459cb4a8e75f5cff41583e5fb592e`). Cả 5 ledger trong `capture_root/ledgers/*.txt.jsonl` khớp hash toàn tệp ở capture_inventory.files. Đọc tuần tự, đối chiếu từng JSON object tới và gồm request_admitted với seq và record tương ứng từ SQLite chỉ đọc theo đường dẫn R3.5.1. Không thấy chênh lệch. Kiểm kind và request ID ở 9 biên mới và 2 đối chứng. Hash byte trước biên của 024310 SQ1 và 028250 SQ1 khớp MANIFEST.json tại E:/r3b/p. Không ghi prefix hay manifest mới.

| Query case | SQ | Seq cuối / admission | SHA-256 byte JSONL trước admission |
|---|---:|---|---|
| 016438 | 5 | 723 / 724 | `9c2bfca1a66c655be33b528136effe17738dcec0df484dc9fcf0b8af912c1ab6` |
| 053591 | 3 | 385 / 386 | `32d2cd7cad0cc0b2d228d70d3b3cc3fb8cccfdcceecdb827b8adea796b8fcdf5` |
| 053591 | 8 | 957 / 958 | `e7cd20a8193e5cb42309fbadbe8d589cdbd966c03371bffbd8a3bcbd014e523a` |

Đã xác định được nguồn byte để thử replay. Chưa có manifest vận hành mới. Native fork, quyền, điều kiện runner và readiness vẫn chưa đạt nghiệm thu.

## Đã duyệt ngày 22/12 · [Điều kiện chuyển R3.6a sang R3.6b](CM4_R36AB_OFFLINE.md)

1. R3.6a chỉ kiểm offline trên nhánh codex/r32b-runtime-compat, tham chiếu runner a4544ef. Kiểm binding bằng compat.boundary và thử state.fork_states cách ly, đối chiếu observation gốc, state, grant, ngân sách và recovery trên fixture/mock. Thiết kế scope theo query case và search query, tách hai phiên theo variant, chống dùng lẫn state hoặc receipt. Giữ nguyên giới hạn của runner cũ. Trả CLI kiểm riêng, không prepare campaign. Không mở R3.6b khi thiếu bằng chứng.
2. AG kiểm độc lập nguồn JSONL, manifest, lineage và prefix, sau đó đối chiếu CLI cùng commit. Ưu tiên 016438 SQ5, 053591 SQ3 và SQ8. Mỗi search query dùng prefix lịch sử riêng. Không truyền kết quả SQ3 mới sang SQ8. Chỉ đo tác động cục bộ trên lịch sử cố định. Không suy ra F1 toàn hệ thống.
3. Giữ Review gốc. Dừng phát triển Targeted Read ở Q4.3c và detector ở Q4.4b trong lúc kiểm R3.6a. Hoãn integration, prepare, inference và mở rộng pilot. Chứng nhận chạy thật cần quyết định riêng.

Các hướng dẫn sau ghi lại phạm vi hai nhiệm vụ đã bàn giao.

## Phạm vi chung

Đọc AGENTS.md, CM4_CURRENT.md và [kết quả vòng trước](CM4_Q43B_Q44B_R35_OFFLINE.md) từ main. Không merge nhánh khác. Hai bên bắt đầu độc lập. Giữ nguyên Q4.4b tại e690cb8 để quan sát offline, không phát triển thêm hoặc dùng cảnh báo để thay hành động. Hoãn R3.6, tích hợp runtime và inference. Case Profile và Advisory OFF.

Chỉ đọc nguồn đã dừng. Không khởi tạo controller trên pilot thật, tạo campaign, prepare, seal, resume, chạy lại, mở rộng, gọi provider, retrieval, rerank hoặc deploy. Không sửa runtime, guard, menu, pins, quyền, nhãn, ledger, snapshot hay báo cáo cũ. Không in credential. Ghi riêng dữ liệu quan sát, mô phỏng và UNKNOWN. Kiểm hash đầu vào trước/sau. Mỗi bên bàn giao REPORT.md, lệnh tái hiện, bảng máy đọc được, kiểm độc lập, checksum và giới hạn. Nếu thiếu một lớp bằng chứng, tiếp tục phần độc lập còn kiểm được.

## Prompt Codex Review · Q4.3c

Tiếp tục codex/review-quality từ 396020432087de3e04c258116e86ebd78ff50226. Đọc REPORT.md, AG_HANDOFF.md, benchmark và code cm4_q43b_native_read. Chỉ sửa trong pipeline_v2/experiments/cm4_q43c_evidence_retention/ và pipeline_v2/reviews/cm4_q43c_evidence_retention/. Main giao implementer và tester_advanced độc lập. Dùng .venv/Scripts/python.exe trên fixture tách biệt, HTTP giả, chặn mạng. Giữ nguyên Q4.3b làm đối chứng.

1. Tái hiện 024310 → 064454 và 092108 cùng phiên bản native, quyền, tokenizer và cap. Đối chiếu từng ref qua chọn đoạn, dựng packet, trước/sau fit, serialization, HTTP mock, receipt và commit. Ghi tầng đầu tiên làm mất query case [1053,1490) chứa p.299. Nếu ref bị thay nhưng byte vẫn còn, báo hai kết quả riêng. Không mặc định lỗi token cap. 092108 không có p.299 trong query evidence gốc.
2. So payload gốc, đường Q4.3b đọc riêng và phương án giữ cùng lúc dấu dẫn, bốn nguyên tắc, Footnote 1 chứa p.229, đoạn đối chiếu p.299 khi có và evidence của candidate case. Thử tận dụng request sẵn có chỉ khi contract có đường hợp lệ ở đúng bước. Nếu phải thực hiện read trước thì báo rõ, không chèn text vào payload đã đóng băng. Không coi quyền đọc lại là quyền tự đưa nội dung vào model. Không rút offer 213 byte thành quyền tự cấp 64 byte.
3. Kiểm Source Gate, quyền đọc, delivery và quyền cite theo từng bước, chủ thể và nguồn. Tạo áp lực context qua đầu vào fixture hợp lệ để thử native partial cut, mất toàn đích và thiếu chỗ. Phân biệt với sửa payload sau freeze. Test cả sai hash, stale receipt, chú thích trong trích dẫn, thiếu quyền ở 028250 và quyền chỉ bao phủ một phần. Thiếu chỗ phải báo xung đột hoặc giữ đường gốc, không âm thầm thay evidence. Không quyết định verdict bằng quy tắc CPU.
4. Tính số request, token toàn payload từng bước và tổng theo cùng biên quyết định. So với 4.489 + 4.474 và 4.891 + 4.870 input token đã quan sát. Ghi bytes mới hiển thị, bytes nguồn mới, bytes mất, ref mất quyền, CPU, RAM và thời gian. Không cộng hai lần request chung. Ghi riêng chi phí chưa biết, không suy savings hoặc TP.
5. Báo PASS từng lớp chỉ khi có bằng chứng. Đề xuất tích hợp chỉ khi giữ đủ evidence cần đối chiếu, không rò quyền, không delivery sai và có kiểm native cho các giới hạn nêu trên. Nếu chưa đạt, bàn giao blocker tối thiểu. Kiểm độc lập bản cuối, commit và push đúng nhánh. Dừng sau Q4.3c.

## Prompt AG · R3.5.1

Chỉ tạo gói bổ sung pipeline_v2/reviews/cm4_r351_prefix_reconciliation_<date>/. Đọc cm4_r35_prefix_feasibility_20261222, khóa R3.4, lineage R3.3, nguồn sự kiện lịch sử và contract a4544ef. Không sửa gói gốc, viết runner hoặc chạy CLI vận hành.

1. Đối soát 9 search query ngoài pilot cũ, ưu tiên 016438 SQ5, 053591 SQ3 và SQ8. Dựng hai shortlist từ nguồn, tính số query có ít nhất một candidate case trùng kết luận trước theo mỗi biến thể và hợp hai phía. Tính riêng số query có mục tiêu từng được kết luận và số cặp mục tiêu. Kiểm mẫu số 9 query, 10 cặp, 18 phiên dự kiến. Báo nguyên nhân chênh lệch 7/9 và 6/9 trong báo cáo với 8/9 và 7/9 khi đếm CSV. Không ép kết quả theo số dự kiến.
2. Dựng lại từ sự kiện có hiệu lực trước request_admitted. Kiểm thứ tự, action, ID, prefix gốc, nhánh recovery/reopen, state và binding. Đối chiếu snapshot tại biên với chuỗi sự kiện trước biên. Không dùng verdict tương lai hoặc lẫn kết luận nhu cầu trước với kết luận hiện tại. Tách hash byte JSONL gốc và bản ghi SQLite theo đúng serialization, ghi cả căn cứ liên kết hai dạng. Dùng hai biên SQ1 đã có manifest làm đối chứng riêng.
3. Tính trạng thái so sánh từ chứng cứ thay cho local_prefix_comparable=True gán sẵn. Báo từng lớp PASS, FAIL hoặc UNKNOWN cùng đường dẫn, digest, seq và lý do. Kiểm nguồn quyền đọc/cite, evidence, cache, verdict cũ, usage, ngân sách và khả năng tạo hai state độc lập từ cùng lịch sử. Tách khả năng xác định biên, so sánh cục bộ, tái dựng native và hỗ trợ của runner. Thiếu manifest mới không tự tạo manifest để kiểm. Phép kiểm độc lập phải tính lại từ nguồn, thử ít nhất một đối chứng sai biên và thiếu proof trên fixture cách ly.
4. Kiểm số liệu 83 + 79 lượt candidate case, nhóm ba query dự kiến 6 phiên và 58 lượt. Chứng minh prefix lồng nhau trước khi chỉ tính một lần. Với 053591 SQ8 giữ nguyên prefix lịch sử, không nối state mới từ SQ3. Tách kết quả cục bộ có điều kiện khỏi hiệu quả toàn luồng. Đánh giá có thể giữ hay cần thu nhỏ tập đề xuất và vì sao. Không thay nhóm để né blocker.
5. Bàn giao bảng từng query, chênh lệch so với R3.5, script kiểm độc lập, fixture âm, checksum và danh sách điều kiện còn thiếu. Không suy READY từ khả năng đọc dữ liệu. Dừng sau R3.5.1.

## Điểm quyết định

Quyết định mới trong [kế hoạch R3.6](CM4_R36AB_OFFLINE.md) thay thế điểm dừng R3.6 trong các hướng dẫn lịch sử ở trên. Tiếp tục hoãn Targeted Read và pilot thật.
