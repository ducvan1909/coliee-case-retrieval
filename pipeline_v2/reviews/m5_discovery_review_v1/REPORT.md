# Báo cáo Kiểm tra Discovery & Hoàn thiện M5 (v1)

> **Trạng thái tài liệu:** Đề xuất (`proposed`) trên nhánh `discovery` (chưa khóa policy/selector để chạy holdout hay M7).  
> **Phạm vi dữ liệu:** Chỉ dùng 5 query đầu trong `discovery_queries` của [cohort.json](../../artifacts/m0_20261105_v2/cohort.json) (`017984.txt`, `090579.txt`, `021095.txt`, `078522.txt`, `013909.txt`). Toàn bộ `holdout_queries` và nhãn test không được đọc hay sử dụng.  
> **Ủy quyền Modal:** Đợt pilot live trên `coliee-qwen36-27b-fp8-l40s` được thực hiện theo ủy quyền trực tiếp của người dùng với trần cứng **tối đa 20 request assessment**, **tối đa 256 output tokens/request**, **0 retry**, dừng ngay nếu gặp receipt `unknown` và giữ toàn bộ usage kể cả lượt lỗi/cắt.

---

## 1. Tóm tắt điều hành

1. **Chuẩn bị ngữ liệu & provenance (20/20 đạt):** Xây dựng [sample_manifest.json](sample_manifest.json) và [dossiers.json](dossiers.json) gồm **20 hồ sơ A→B** trên 5 discovery queries (`10 train_gold_noticed=true`, `10 train_gold_noticed=false`), trích 100% từ raw bytes tại `data/task1_train_files_2026/cases/` với SHA-256 nguồn, UTF-8 byte spans, `text_sha256` và `SourceExcerpt.ref` khớp byte-for-byte (kể cả xử lý đúng thứ tự đoạn song ngữ Pháp-trước/Anh-sau trong `090579.txt`, `025362.txt`, `015355.txt`, `058857.txt`, `061508.txt`, `028393.txt`, `013909.txt`).
2. **Tiêu chí nhãn đề xuất ([label_criteria.md](label_criteria.md)):** Định nghĩa 5 nhãn `case_relation` (`supported`, `plausible`, `similarity_only`, `contradicted`, `unknown`) tách độc lập với `passage_location`, attribution (`speaker`), nhãn gold cặp án COLIEE (`train_gold_noticed`), và gán cờ `independent_verification_required: true` cho mọi nhãn chi tiết do AG đề xuất.
3. **Kiểm local (5/5 PASS) & Pilot live `Qwen/Qwen3.6-27B-FP8` (20/20 `received`):**
   - Local unit/replay tests ([test_m5_discovery_local.py](test_m5_discovery_local.py)): **5/5 đạt** trong `4.059s` (kiểm cô lập payload/gold/AG, idempotent resume/budget freeze, `max_retries=0`, `finish_reason="length"` usage retention, halt trên `unknown` receipt, và full Qwen tokenizer verification trên cả 20 hồ sơ).
   - Preflight ([preflight_summary.json](pilot_v1/preflight_summary.json)): `20` dossiers fit payload cap (`1.476..2.967` token/prompt; tổng `47.535` estimated prompt tokens) và context `8192`.
   - Pilot live ([pilot_run_summary.json](pilot_v1/pilot_run_summary.json), [pilot_analysis.json](pilot_v1/pilot_analysis.json)): `20/20` request thành công (`finish_reason="stop"`, `0` retry, `0` truncation, `0` unknown receipt), đối soát **khớp 100% ledger/receipt**: **`47.935` input tokens**, **`1.037` output tokens**, provider latency **`92.682,22 ms`** (steady-state `3,24s–5,26s`/call; call đầu `12,69s`), tổng elapsed transport **`257.903,49 ms`** (bao gồm cold startup Modal `138,598s`).
4. **Phát hiện chính về mô hình và harness M5:**
   - **Suy giảm phân loại nhãn:** Model chỉ xuất 2 nhãn (`supported`: 8, `similarity_only`: 12) và **không xuất lần nào** `plausible` (0), `contradicted` (0) hay `unknown` (0). Độ khớp `case_relation` so với đề xuất AG là **10/20 (50,0%)**; `passage_location` là **12/20 (60,0%)**. Trên 20 mẫu curated binary diagnostic (`supported|plausible` vs `train_gold_noticed`), mô hình đạt `TP=6, FN=4, FP=2, TN=8` (Recall `6/10`, Precision `6/8`; riêng `d03` là ví dụ thiếu ngữ cảnh chủ đích nên trên 19 mẫu đủ bằng chứng đạt Recall `6/9`).
   - **Lỗ hổng retrieval/đọc của M5 mặc định (đã chạy local):** `FixedSchedule` mặc định (`max_map_pages=2`, `max_anchor_needs=2`, `max_unmarked_needs=2`, `hits_per_channel=5`, `max_candidate_opens=5`) chỉ thu được **`8/20 (40,0%)`** gold vào candidate pool (`143` ứng viên) và chỉ mở **`4/20 (20,0%)`** gold (`25` lượt mở) — bỏ sót `0/1` trên `090579` và `0/7` trên `013909`. Trong khi đó, quét lexical top-10 trên **tất cả các đoạn** của A đạt **`19/20 (95,0%)`** gold (`16/20` case BM25, `17/20` passage BM25).
   - **Khoảng trống code M5 trước khi kiểm end-to-end:** [m5_assessment.py](../../m5_assessment.py) hiện khóa cứng `speaker={"role": "unknown"}`, chỉ đánh giá 1 context (`locator_source_need_id`), chưa có **multi-context aggregator** (`rows[0]` tại line 283) và chưa có **final selector** (`selection_status="pending_selection"`, `selected=[]` tại line 296).

---

## 2. Chọn mẫu từ Discovery, Provenance và Nguyên văn (Mục 1 & 2)

### 2.1. Kiểm tra Cohort & Exposure Ledger

- **Cohort khóa:** 5 query đầu tiên đúng thứ tự trong `cohort["discovery_queries"]` của [cohort.json](../../artifacts/m0_20261105_v2/cohort.json):
  `017984.txt` → `090579.txt` → `021095.txt` → `078522.txt` → `013909.txt`.
- **Đối chiếu `exposure_ledger.json`:** Trường thực tế trong [exposure_ledger.json](../../artifacts/m0_20261105_v2/exposure_ledger.json) là `entries` (952 án từng dùng ở exposure manifests M0). Đã xác minh **0/5** query discovery và **0/20** ứng viên trong tập mẫu xuất hiện trong `entries` hay trong `cohort["holdout_queries"]`.
- **Số gold khả dụng (`clean_task1_train_labels_2026.json`):** 5 query lần lượt có `6, 1, 5, 1, 7` nhãn gold (tổng **`20` gold**). Do `090579.txt` và `078522.txt` mỗi query chỉ có đúng **1** gold, tỷ lệ `10 positive + 10 ứng viên khó` được phân bổ cố định theo từng query như sau:
  - `017984.txt`: **3G + 2NG** (5 mẫu)
  - `090579.txt`: **1G + 2NG** (3 mẫu)
  - `021095.txt`: **3G + 2NG** (5 mẫu)
  - `078522.txt`: **1G + 2NG** (3 mẫu)
  - `013909.txt`: **2G + 2NG** (4 mẫu)
  - **Tổng cộng:** **20 hồ sơ** (`10 train_gold_noticed=true`, `10 train_gold_noticed=false`).

### 2.2. Nguyên tắc chọn mẫu, trích nguyên văn & kiểm chứng Provenance

Mọi hồ sơ được dựng bằng [build_dossiers.py](build_dossiers.py) và kiểm bằng [provenance.py](provenance.py):
- **Đọc mở rộng trước khi chốt đoạn:** Kiểm tra ngữ cảnh mở đầu/lân cận bằng [inspect_candidates_raw.py](inspect_candidates_raw.py), [inspect_pair_details.py](inspect_pair_details.py) và [inspect_edge_cases.py](inspect_edge_cases.py) (lưu dump tại [candidates_raw_preview.txt](candidates_raw_preview.txt), [pair_details_dump.txt](pair_details_dump.txt), [edge_cases_dump.txt](edge_cases_dump.txt)).
- **Tránh chọn đoạn chỉ vì giống chủ đề & loại nhiễu song ngữ:** Khi trích các án song ngữ có bản tiếng Pháp đứng trước bản tiếng Anh (`025362.txt`, `015355.txt`), slice theo `occurrence=1` để lấy đúng đoạn tiếng Anh khớp với nguyên văn trích dẫn của A.
- **Tái hiện lỗi đọc M5 lịch sử làm ví dụ thiếu ngữ cảnh:** `d03_017984_021115` (`train_gold_noticed=true`) cố ý chỉ nạp `[1]-[2]` của A và `[1]-[2]` của B (đều là đoạn giới thiệu thủ tục trước đoạn phân tích có citation) để kiểm khả năng phân biệt `unknown` với `similarity_only`. Mọi phần đoạn chưa đọc của A và B được ghi rõ trong `missing_evidence` của [sample_manifest.json](sample_manifest.json).
- **Xác minh toàn vẹn raw bytes (`20/20` PASS):** Với mỗi đoạn A và B, `provenance.verify_all_dossiers` đọc lại file gốc theo `span_bytes = [start, end)` (UTF-8 byte offset), kiểm `source_hash` (SHA-256 toàn file), `text_sha256` (SHA-256 đoạn UTF-8) và `SourceExcerpt.ref` (SHA-256 canonical JSON).

**Thiếu hụt ghi nhận của tập mẫu:** Tổng ngân sách pilot giới hạn 20 hồ sơ và toàn bộ nhãn `unknown` được đại diện bởi **1** ví dụ thiếu ngữ cảnh chủ đích (`d03`); 19/20 hồ sơ còn lại đều đã mở đoạn mang lập luận chính để tập trung chẩn đoán năng lực suy luận và phát hiện bẫy pháp lý của model.

---

## 3. Tiêu chí nhãn đề xuất & Đối chiếu nhãn tham chiếu (Mục 3)

Chi tiết đầy đủ nằm tại [label_criteria.md](label_criteria.md). Điểm cốt lõi:
- **Tách riêng 3 lớp thông tin:**
  1. `train_gold_noticed` (gold cặp án `A → B` ở mức tài liệu từ `clean_task1_train_labels_2026.json`, **chỉ evaluator giữ**).
  2. `ag_proposed_case_relation` & `ag_proposed_passage_location` (nhãn chẩn đoán ở mức **đoạn** do AG đề xuất trên các excerpt hiện có, đánh dấu **`independent_verification_required: true`** và **cách ly khỏi payload model**).
  3. `speaker` (attribution trong raw text) và `passage_location` (`pinpoint` / `bounded` / `unresolved`), giữ **trực giao** với `case_relation`.

### Tóm tắt điều kiện tối thiểu 5 nhãn `case_relation` & phủ mẫu trong 20 hồ sơ

| Nhãn | Điều kiện tối thiểu trên raw A và raw B | Số lượng AG đề xuất (`20` mẫu) | Ghi nhận tiêu biểu / lưu ý |
|---|---|---|---|
| **`supported`** | (1) A có citation marker/số hiệu/định danh gắn với mệnh đề pháp lý cụ thể; (2) B chứa đúng nguyên tắc/test/phán quyết tương ứng; (3) thông tin định danh (số file, thẩm phán, tòa, năm, cụm từ đặc trưng) tương thích nhất quán; (4) không có mâu thuẫn ngữ cảnh. | **7** (`d01, d02, d06, d09, d10, d14, d17`) | Bao gồm cả parallel citation (`d17`: `[2010] FCJ No 500` ↔ `2010 FC 413`) và trích dẫn qua án con (`d10`: cùng test 3 phần từ *Cote* và Dubé, J.). |
| **`plausible`** | A có dấu hiệu viện dẫn rõ cho mệnh đề cụ thể và B trình bày đúng nguyên tắc khớp sát, **nhưng còn ít nhất một mắt xích xác minh cứng** (che tên bởi `<FRAGMENT_SUPPRESSED>`, lệch số đoạn trích dẫn hoặc nhiều án cùng dẫn lời trích thứ cấp). | **2** (`d11, d18`) | `d11` (`021095→011064`, Gold=True): `[39]` của B trích nguyên văn Lemieux J. nhưng citation bị suppress; `d18` (`013909→067440`, Gold=True): B `[23]` khớp nguyên tắc sợ chủ quan/khách quan nhưng header B thiếu `[2011] FCJ No 153` và `[16]` IRPA chưa đọc hết. |
| **`similarity_only`** | Cả A và B đều có đoạn phân tích/lập luận thực chất đủ đối chiếu, có thể cùng chủ đề, điều luật hoặc thẩm phán, nhưng **không có bằng chứng A viện dẫn B** (A dẫn quy phạm/án khác hẳn nội dung B). | **6** (`d04, d05, d07, d12, d13, d16`) | Gồm bẫy cùng thẩm phán/cùng ngày (`d07`), cùng điều luật s.114(2) nhưng khác mệnh đề (`d05`), cùng trích một án thứ ba C ở `para. 19` (`d13`: *Aquagem* test). |
| **`contradicted`** | Có **bằng chứng trực tiếp trong raw** bác bỏ giả thuyết liên kết A→B: sai niên đại (B tuyên sau A), sai thẩm phán/cấp tòa được quy thuộc đích danh, hoặc A và B đều ghi rõ cùng trích một án thứ ba C khác hẳn. | **4** (`d08, d15, d19, d20`) | `d08` (A `090579` June 1, 2010 < B `052271` July 20, 2010, B thậm chí trích lại Pinard J.); `d20` (May 14, 2012 < June 15, 2012); `d15` (A quy cho *Rothstein J.* nhưng B là *McKeown J.*); `d19` (A và B đều trích verbatim `[2007] FCJ No 970` của Scott J.). |
| **`unknown`** | Đoạn raw hiện có **chưa đủ bằng chứng** để xác nhận, bác bỏ tương đồng hay phản chứng (ví dụ mới mở `[1]-[2]` phần sự kiện/thủ tục, chưa tới đoạn citation/analysis). | **1** (`d03`) | Đại diện bởi 1 mẫu chủ đích (`d03_017984_021115`, Gold=True) để kiểm phản ứng với ngữ cảnh cắt đầu; đã ghi rõ trong `shortfalls` của manifest. |

> **Cần kiểm độc lập (`independent_verification_required: true`):** Các nhãn chi tiết ở cột trên (đặc biệt ranh giới `plausible` trên `d11`/`d18` và `contradicted` trên `d08`/`d15`/`d19`/`d20`) là nhận định của AG từ raw text và **phải được rà soát độc lập trước khi nâng làm tham chiếu chuẩn**.

---

## 4. Kiểm local & Kết quả Pilot Live Qwen3.6-27B-FP8 (Mục 4)

### 4.1. Kết quả kiểm local & Preflight

Chạy bằng `.venv/Scripts/python.exe`:
- **Test suite local ([test_m5_discovery_local.py](test_m5_discovery_local.py)):** `Ran 5 tests in 4.059s — OK`:
  1. `test_payload_isolation_and_side_ref_validation`: xác minh payload gửi model **không chứa** `train_gold_noticed` hay `ag_proposed_*`; host từ chối khi gán sai ref A/B.
  2. `test_pending_states_budget_and_idempotent_resume`: xác minh trạng thái `pending_evidence` / `pending_budget`, dừng khi chạm `max_requests` đóng băng và **resume không gửi lại request trùng** (`actions` giữ nguyên).
  3. `test_zero_retries_truncated_usage_and_unknown_receipt_halt`: xác minh `max_retries=0`, giữ đủ usage khi `finish_reason="length"`, và **dừng ngay** khi receipt trả về `status="unknown"`.
  4. `test_missing_b_evidence_records_pending_and_rejects_oversize_prompt`: xác minh thiếu đoạn B giữ `pending_evidence`, từ chối prompt vượt `MAX_CONTEXT_TOKENS=8192`.
  5. `test_curated_dossiers_provenance_and_collection_isolation`: xác minh lại `provenance.verify_all_dossiers`, đếm token thực tế qua Qwen tokenizer tại `cache/tokenizers/qwen36_27b_fp8` (vượt `max_payload_tokens=6144` = 0 mẫu), và chạy replay `assess_fixed_baseline` end-to-end cho cả 5 query (20/20 accepted ở chế độ replay).
- **Preflight ([preflight_summary.json](pilot_v1/preflight_summary.json)):** `20/20` hồ sơ nằm trong `[1.476, 2.967]` tokens (`all_fit_payload_cap=true`, `all_fit_modal_context=true`), tổng ước lượng trước runtime wrapper là **`47.535` tokens**.

### 4.2. Ledger & Đối soát Usage của Pilot Live

- **App / Model thực tế:** `coliee-qwen36-27b-fp8-l40s` (`fu-H0trMyuxzOOOWOyVIHfKp5`), `Qwen/Qwen3.6-27B-FP8`, revision `a56219b8202864dc6d3e565be5ff1eea01f54cb4`, `vllm_version: 0.19.1`, GPU `NVIDIA L40S`.
- **Tokenizer fingerprint:** `5bf37a9c1d09e202af2a5f146076103048b02cfea492a4685675b9483621907e` · **Prompt fingerprint:** `3e338e7d366ea39009b72d14f807882ca07da1c26047540bc93ccbd64a64d1c0`.

| Query | Requests | Retries | Actions | Admitted = Charged Input Tokens | Output Tokens | Truncations (`length`) | Unknown / Errors | Provider Latency (ms) | Transport Elapsed (ms) | Report / Ledger |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `017984.txt` | 5 | 0 | 5 | 11.464 | 256 | 0 | 0 / 0 | 29.252,49 | 180.148,54 | [report](pilot_v1/017984/assessment_report_1794490275858575000.json) · [plan](pilot_v1/017984/assessment/plan.json) |
| `090579.txt` | 3 | 0 | 3 | 7.988 | 158 | 0 | 0 / 0 | 13.374,27 | 18.578,50 | [report](pilot_v1/090579/assessment_report_1794490295777708800.json) · [plan](pilot_v1/090579/assessment/plan.json) |
| `021095.txt` | 5 | 0 | 5 | 11.999 | 253 | 0 | 0 / 0 | 20.553,22 | 24.663,79 | [report](pilot_v1/021095/assessment_report_1794490322655072900.json) · [plan](pilot_v1/021095/assessment/plan.json) |
| `078522.txt` | 3 | 0 | 3 | 6.561 | 146 | 0 | 0 / 0 | 11.772,27 | 13.153,20 | [report](pilot_v1/078522/assessment_report_1794490337123554900.json) · [plan](pilot_v1/078522/assessment/plan.json) |
| `013909.txt` | 4 | 0 | 4 | 9.923 | 224 | 0 | 0 / 0 | 17.729,97 | 21.359,46 | [report](pilot_v1/013909/assessment_report_1794490360267498600.json) · [plan](pilot_v1/013909/assessment/plan.json) |
| **Tổng cộng** | **20** | **0** | **20** | **47.935** | **1.037** | **0** | **0 / 0** | **92.682,22** | **257.903,49** | `usage_matches_receipts: true` |

*(Ghi chú: chênh `+400` input tokens so với preflight `47.535` tương ứng đúng `+20` token/request từ wrapper structured schema của provider; `startup_seconds` lạnh của container Modal là `138,598s`, nằm trong transport elapsed của `017984.txt`).*

### 4.3. Kết quả chi tiết từng hồ sơ & Ma trận nhầm lẫn

| Dossier | Need | Gold | AG đề xuất (`rel / loc`) | Model dự đoán (`rel / loc`) | In / Out tok | Latency (ms) | Lý do model (tóm tắt) & Nhận xét lỗi |
|---|---|---|---|---|---:|---:|---|
| `d01_017984_082632` | `p000010` | **T** | `supported` / `pinpoint` | `similarity_only` / `pinpoint` | 2.461 / 51 | 12.689,4 | **FN**: Bịa *"B is F.C.A."* dù `[1]` của `082632` là `Rouleau, J.` (T.D.) và `017984` `[9]` dẫn `T-1256-92`. |
| `d02_017984_089381` | `p000016` | **T** | `supported` / `pinpoint` | `supported` / `pinpoint` | 2.280 / 46 | 3.759,1 | **Khớp**: Nhận đúng vụ *Lam* về quyền phỏng vấn. |
| `d03_017984_021115` | `p000002` | **T** | `unknown` / `unresolved` | `similarity_only` / `unresolved` | 1.496 / 41 | 3.241,3 | **Sai nhãn `unknown`**: Thấy excerpts mở đầu thiếu chứng cứ nhưng gán nhầm `similarity_only`. |
| `d04_017984_012280` | `p000009` | F | `similarity_only` / `pinpoint` | `similarity_only` / `unresolved` | 2.671 / 52 | 4.298,7 | `rel` đúng, **sai `loc`** (`unresolved` dù B mở đúng đoạn `[22]-[23]` trademark). |
| `d05_017984_041470` | `p000014` | F | `similarity_only` / `bounded` | `similarity_only` / `unresolved` | 2.556 / 66 | 5.263,9 | `rel` đúng, **sai `loc`** (`unresolved` dù B mở `[8]` s.114(2)). |
| `d06_090579_025362` | `p000031` | **T** | `supported` / `pinpoint` | `supported` / `pinpoint` | 2.352 / 50 | 4.521,1 | **Khớp**: Nhận đúng clean hands doctrine của Teitelbaum J. |
| `d07_090579_015355` | `p000031_head` | F | `similarity_only` / `pinpoint` | `similarity_only` / `unresolved` | 2.649 / 52 | 4.266,8 | `rel` đúng, **sai `loc`** (`unresolved` dù B `[17]-[18]` IFA đã mở). |
| `d08_090579_052271` | `p000031_head` | F | `contradicted` / `pinpoint` | `similarity_only` / `unresolved` | 2.987 / 56 | 4.586,4 | **Bỏ sót `contradicted`** & sai `loc`: không kiểm ngày B (20/07/2010) > A (01/06/2010). |
| `d09_021095_070847` | `p000005` | **T** | `supported` / `pinpoint` | `supported` / `pinpoint` | 2.291 / 53 | 4.269,5 | **Khớp**: Trích nguyên văn *Pauktuutit* / `T-1523-01`. |
| `d10_021095_087624` | `p000073` | **T** | `supported` / `pinpoint` | `supported` / `pinpoint` | 2.261 / 55 | 4.454,8 | **Khớp**: Khớp đúng 3-part test từ *Cote* & Dubé J. |
| `d11_021095_011064` | `p000023` | **T** | `plausible` / `pinpoint` | `supported` / `pinpoint` | 2.349 / 49 | 3.971,8 | Binary đúng (Gold=T), nhưng ép `plausible` thành `supported` dù citation bị suppress. |
| `d12_021095_012856` | `p000073` | F | `similarity_only` / `pinpoint` | `similarity_only` / `bounded` | 2.773 / 45 | 3.772,3 | `rel` đúng, `loc` hơi thận trọng (`bounded`). |
| `d13_021095_064690` | `p000054` | F | `similarity_only` / `pinpoint` | `supported` / `pinpoint` | 2.325 / 51 | 4.084,8 | **FP**: Tự suy *"A cites B para 19"* trong khi cả A và B đều trích một án FCA thứ ba C ở para. 19. |
| `d14_078522_026498` | `p000007` | **T** | `supported` / `pinpoint` | `supported` / `pinpoint` | 2.219 / 48 | 3.861,4 | **Khớp**: Rothstein J. exemplary-after-general damages. |
| `d15_078522_035023` | `p000005` | F | `contradicted` / `pinpoint` | `supported` / `pinpoint` | 2.258 / 47 | 3.833,5 | **FP nặng**: A `[6]` nêu đích danh *Mr. Justice Rothstein*; B `[1]` là *McKeown, J.*, chỉ trích lại Stone/Linden JJ.A. |
| `d16_078522_038386` | `p000003` | F | `similarity_only` / `pinpoint` | `similarity_only` / `unresolved` | 2.084 / 51 | 4.077,4 | `rel` đúng, **sai `loc`** (`unresolved`). |
| `d17_013909_058857` | `p000034` | **T** | `supported` / `pinpoint` | `similarity_only` / `pinpoint` | 2.199 / 66 | 5.066,8 | **FN parallel cite**: Bị kẹt chuỗi *"A cites [2010] FCJ No 500; B is 2010 FC 413"* (thực chất là 2 bộ trích dẫn song song của cùng 1 án). |
| `d18_013909_067440` | `p000027` | **T** | `plausible` / `bounded` | `similarity_only` / `unresolved` | 2.269 / 48 | 3.819,7 | **FN**: Bỏ sót khớp đoạn `[23]` về subjective/objective fear với IRPA s.96. |
| `d19_013909_061508` | `p000031` | F | `contradicted` / `pinpoint` | `similarity_only` / `pinpoint` | 2.588 / 64 | 5.036,5 | **Bỏ sót `contradicted`**: Chính reason của model viết cả hai dùng boilerplate trích `[2007] FCJ No 970` của Scott J., nhưng vẫn gán `similarity_only`. |
| `d20_013909_028393` | `p000027_head` | F | `contradicted` / `pinpoint` | `similarity_only` / `unresolved` | 2.867 / 46 | 3.807,0 | **Bỏ sót `contradicted`** & sai `loc`: bỏ qua ngày B (15/06/2012) > A (14/05/2012). |

**Ma trận nhầm lẫn `case_relation` (Model hàng dọc = dự đoán, AG đề xuất = hàng ngang; Tổng khớp = `10/20` = `50,0%`):**

| AG \ Model | `supported` | `plausible` | `similarity_only` | `contradicted` | `unknown` | Tổng |
|---|---:|---:|---:|---:|---:|---:|
| **`supported`** | **5** | 0 | 2 (`d01, d17`) | 0 | 0 | 7 |
| **`plausible`** | 1 (`d11`) | **0** | 1 (`d18`) | 0 | 0 | 2 |
| **`similarity_only`** | 1 (`d13`) | 0 | **5** | 0 | 0 | 6 |
| **`contradicted`** | 1 (`d15`) | 0 | 3 (`d08, d19, d20`) | **0** | 0 | 4 |
| **`unknown`** | 0 | 0 | 1 (`d03`) | 0 | **0** | 1 |
| **Tổng Model** | **8** | **0** | **12** | **0** | **0** | **20** |

**Chẩn đoán nhị phân trên 20 hồ sơ đã chọn (`supported | plausible` vs `train_gold_noticed`):** `TP=6`, `FN=4` (`d01, d03, d17, d18`), `FP=2` (`d13, d15`), `TN=8`.

### 4.4. Tổng hợp lỗi (nhãn, tool, ngữ cảnh, thiếu evidence, cắt output)

1. **Lỗi nhãn (5 kiểu lỗi rõ rệt):**
   - *Sụp đổ xuống 2/5 nhãn:* Model không sử dụng `plausible`, `contradicted`, `unknown`.
   - *Bịa cấp tòa & mù parallel citation:* `d01` gán sai F.C.A. cho `082632`; `d17` không biết `[2010] FCJ No 500` và `2010 FC 413` có thể là cùng một án.
   - *Bẫy án thứ ba C & sai thẩm phán:* `d13` (trích cùng para 19 của *Aquagem*), `d15` (bỏ qua `Rothstein J.` vs `McKeown, J.`), `d19` (nhận ra chung boilerplate `[2007] FCJ No 970` nhưng vẫn gán `similarity_only`).
   - *Bỏ qua mâu thuẫn thời gian:* Không so sánh ngày quyết định trên header ở `d08`, `d20`.
   - *Đánh đồng `passage_location = unresolved` với `case_relation = similarity_only`:* 7/12 lượt model trả `similarity_only` bị ép `passage_location = unresolved` (`d04, d05, d07, d08, d16, d18, d20`) dù các đoạn phân tích của B đã mở rõ.
2. **Lỗi tool & tham số ngữ cảnh:**
   - Trong pilot assessment một lượt (single-turn JSON assessment trên dossier có sẵn), `tool_calls = 0` nên có `0` lỗi gọi tool trực tiếp. Tuy nhiên, trong luồng M5 end-to-end thật ([m5.py](../../m5.py), [m5_assessment.py](../../m5_assessment.py)), lỗi tham số ngữ cảnh nằm ở việc mở B chỉ ở `[1]-[3]` khi không có locator đoạn, dẫn tới `d03`-type header-only context (khớp với run live lịch sử `m5_live_20261112T100428470Z` khi 5/5 assessment về `unknown`).
   - Đồng thời, [m5_assessment.py](../../m5_assessment.py#L89) hiện **khóa cứng `speaker={"role": "unknown"}`**, bỏ qua hoàn toàn trường attribution của schema M4.
3. **Thiếu evidence:** `d03` chứng minh model không phân biệt được "chưa có bằng chứng trong đoạn mở đầu (`unknown`)" với "đã đọc đủ nhưng không liên kết (`similarity_only`)".
4. **Cắt output (`max_output_tokens=256`):** Pilot có **`0` truncation** (`finish_reason="stop"` ở cả 20/20 lượt, output `41..66` tokens) vì [m5_assessment.py](../../m5_assessment.py#L68) giới hạn `reason` ở `maxLength=120` ký tự (`65..113` ký tự thực tế). Khi mở rộng thêm trích attribution/missing evidence hoặc nối tool call M6, trần `reason` 120 ký tự và `256` tokens sẽ dễ chặt hoặc cắt reasoning nếu bật thinking/multi-field output.

---

## 5. Đề xuất cho 5 quyết định kiến trúc của M5 (Mục 5)

Tất cả các đề xuất dưới đây giữ ở trạng thái **`proposed`** cho tới khi hoàn tất kiểm trên toàn bộ 10 discovery queries trước khi chạm `holdout`.

### Quyết định 1 — Chọn B (Retrieval Pool & Opening Locator Policy)
- **Bằng chứng thực nghiệm trên 5 query (`20` gold):** `FixedSchedule` mặc định (`max_map_pages=2`, `max_anchor_needs=2`, `max_unmarked_needs=2`, `hits_per_channel=5`, `max_candidate_opens=5`) chỉ thu được **`8/20` (40%)** gold vào pool và **`4/20` (20%)** gold được mở (`0/1` ở `090579` và `0/7` ở `013909`). Lý do: trên án dài hoặc án song ngữ Pháp-trước/Anh-sau (`090579`, `013909`), 2 map pages đầu tiên (`max_map_pages=2`) chỉ đọc phần Pháp hoặc phần mở đầu sự việc, bỏ lỡ hoàn toàn phần phân tích tiếng Anh (`p000027..p000073`) — trong khi quét lexical top-10 qua toàn bộ đoạn đạt **`19/20` (95%)**!
- **Đề xuất:**
  1. Bỏ trần `max_map_pages=2` cố định: duyệt toàn bộ `map` của A (hoặc lọc bỏ các block Pháp trùng lặp khi cần ngân sách thấp, nhưng giữ nguyên raw song ngữ theo nguyên tắc V2) để trích tất cả `anchor` needs (`<FRAGMENT_SUPPRESSED>`, số hiệu T/A/FCA/FCJ/SCR) và các đoạn unmarked mang quy phạm/test pháp lý.
  2. Thay fallback mở `[1]-[3]` của B bằng **chính sách mở có hướng dẫn từ `passage_bm25` hit + header case**: luôn mở **đoạn đầu header (`[1]` chứa tên thẩm phán, tòa, ngày)** + **cửa sổ parent + lân cận quanh passage hit điểm cao nhất** (thay vì mở mù `[1]-[3]` rồi dừng).

### Quyết định 2 — Tổng hợp nhiều context cho mỗi cặp `(query, candidate)`
- **Hiện trạng:** [m5_assessment.py](../../m5_assessment.py#L283) chỉ lấy `rows[0]["case_relation"]` từ duy nhất `locator_source_need_id`; các context khác giữ `pending_evidence`.
- **Đề xuất:** Khi cùng ứng viên `B` khớp nhiều đoạn `need` trong `A`, đánh giá tối đa `k_ctx` context đứng đầu (ví dụ `k_ctx = 2..3` context có điểm retrieval/citation khác nhau) rồi tổng hợp về cấp `(query_id, candidate_id)` theo luật bất đối xứng:
  - Bất kỳ context nào đạt `supported` (không bị `contradicted` cứng về mặt định danh toàn án như sai ngày/sai cấp tòa) nâng hồ sơ lên nhóm ứng viên mạnh.
  - `contradicted` về **niên đại (ngày B > ngày A) hoặc định danh án** áp dụng phủ quyết cấp tài liệu (`case-level veto`); `contradicted` chỉ ở một đoạn (ví dụ nhầm đoạn trích thứ ba ở `need_1` nhưng `need_2` có trích dẫn đúng) cần ghi phân biệt theo context.
  - Tổng hợp giữ danh sách `context_evidence` đầy đủ để selector dùng, tránh đếm trùng lặp nhiều lần cùng một đoạn trích thứ ba `C`.

### Quyết định 3 — Xử lý `unknown` và giữ trực giao `passage_location`
- **Đề xuất 2 tầng:**
  1. **Rule kiểm tra tiền-đánh-giá & hậu-kiểm:** Nếu `a_context_refs` hoặc `b_passage_refs` chỉ thuộc vùng header/opening trung tính (chưa có citation marker hay quy phạm phân tích) → ép trạng thái `needs_more_reading` trước (nếu còn budget) hoặc chốt `unknown / unresolved`, không để model tự gán `similarity_only`.
  2. **Sửa prompt schema:** Định nghĩa rõ ngay trong hướng dẫn prompt rằng `passage_location` chỉ đo **mức độ đã mở đúng đoạn chứa nội dung cần đối chiếu trong B** (hoàn toàn độc lập với việc A có trích dẫn B hay không), đồng thời đưa 2 ví dụ chuẩn cho `plausible`, `contradicted`, `unknown`.

### Quyết định 4 — Ngân sách đọc thêm & Khắc phục lỗi đọc pháp lý
- **Ngân sách đọc thêm có điều kiện (Conditional Read-More Budget):** Với các cặp sau lượt mở đầu rơi vào `unknown`, `plausible`, hoặc `bounded`, cấp thêm `1–2` lượt `open_source` / `expand_source` tập trung vào (a) header ngày/thẩm phán/tòa của B nếu chưa có, và (b) `search_case` theo citation/từ khóa mệnh đề của `source_need` trong B.
- **Sửa prompt & metadata gửi model:**
  1. Bổ sung quy tắc tường minh về **hệ thống trích dẫn song song Canada** (`[YYYY] FCJ No ...` ↔ `YYYY FC ...`, `F.T.R.`, `D.L.R.`, `S.C.R.`, số hiệu `T-...`), **kiểm tra thứ tự thời gian** (`date(B) <= date(A)`), **kiểm tra tên thẩm phán/tòa được nêu đích danh**, và **cảnh báo bẫy cùng trích án thứ ba C**.
  2. Gỡ bỏ hardcode `speaker={"role": "unknown"}` ở [m5_assessment.py](../../m5_assessment.py#L89) và mở rộng `reason` cap (`maxLength` từ `120` lên ~`256` ký tự, giữ `max_output_tokens=256..384` tùy cấu hình) sau khi thử nghiệm trên tập discovery.

### Quyết định 5 — Final Selector biến thiên & Phân tách Diagnostic vs End-to-End
- **Cảnh báo bắt buộc về phương pháp đánh giá:** Kết quả trên 20 hồ sơ curated (`TP=6, FN=4, FP=2, TN=8`) **chỉ là diagnostic về khả năng đọc và assessment** trên tập cặp đã chọn sẵn có tỷ lệ 50/50. Khi đo COLIEE end-to-end thực sự, solver phải tự tìm B từ toàn bộ universe (`7.708` án) cho từng A, rồi evaluator đối chiếu với **toàn bộ** tập gold của A — mọi gold không lọt vào candidate pool hoặc không được chọn đều bị tính là **FN** (`recall_ceiling` của M5 mặc định hiện mới là `8/20 = 40%`).
- **Đề xuất Final Selector (trạng thái `proposed`, chưa khóa):** [m5_assessment.py](../../m5_assessment.py#L296) hiện vẫn thiếu selector (`selection_status="pending_selection"`). Đề xuất cấu trúc selector 2 tầng trên unique `(query, candidate)`:
  - *Tầng 1 (Evidence priority):* Chọn trực tiếp nếu có ít nhất 1 context `supported` không bị case-level veto; loại bỏ ứng viên bị `contradicted` (đặc biệt sai niên đại hoặc sai thẩm phán/số file định danh).
  - *Tầng 2 (Plausible promotion + tie-breaking):* Với nhóm `plausible`, kết hợp tín hiệu retrieval đa kênh (điểm RRF / số lượng anchor needs khớp / `pinpoint` vs `bounded`), chặn cận trên hợp lý theo phân phối số gold/query trên tập discovery và tuyệt đối không ép số lượng cố định (cho phép tập kết quả biến thiên `1..N`, tối thiểu 1 ứng viên tốt nhất khi mọi ứng viên đều dưới ngưỡng nếu calibration trên 10 discovery queries ủng hộ).

---

## 6. Ma trận so sánh Baseline & Phần code cần bổ sung (Mục 4 & 5)

### 6.1. Ma trận so sánh trên 5 Discovery Queries (`total_gold = 20`)

Bảng dưới đây tách bạch tuyệt đối giữa **kết quả đã thực sự chạy kiểm local** và **cấu hình đề xuất chưa chạy**:

| Cấu hình | Trạng thái thực thi | Pool / Top-K | Pool Gold Recall | Opened / Final Gold Recall | Chi phí LLM / Nhận xét |
|---|---|---|---:|---:|---|
| **M5 Default Fixed Schedule** (`map_pages=2, anchor=2, unmarked=2, hits=5, opens=5`) | **Đã chạy local** ([discovery_5queries_inspection.json](discovery_5queries_inspection.json)) | Pool `143` (`22..40`/q), Open `25` (`5`/q) | **8 / 20 (40,0%)** | Opened: **4 / 20 (20,0%)** *(Final: chưa có selector)* | Bỏ lọt `0/1` (`090579`) và `0/7` (`013909`) do cắt map sớm và mở `[1]-[3]`. |
| **Full-query Case BM25** | **Đã chạy local** ([pilot_analysis.json](pilot_v1/pilot_analysis.json)) | Top-10 / Top-20 / Top-50 / Top-100 | Top-10: `6/20 (30%)`<br>Top-20: `7/20 (35%)`<br>Top-50: `9/20 (45%)`<br>Top-100: **`10/20 (50%)`** | Chưa qua reader/selector | Query dài bị pha loãng từ khóa pháp lý qua các đoạn. |
| **Full-query Passage BM25** | **Đã chạy local** ([pilot_analysis.json](pilot_v1/pilot_analysis.json)) | Top-10 / Top-20 / Top-50 / Top-100 | Top-10: `8/20 (40%)`<br>Top-20: `9/20 (45%)`<br>Top-50: `10/20 (50%)`<br>Top-100: **`11/20 (55%)`** | Chưa qua reader/selector | Nhỉnh hơn Case BM25 ở Top-10/20 nhưng vẫn bỏ sót 0/7 ở `013909`. |
| **All-Paragraph Lexical Scan** (Top-10/đoạn trên toàn A) | **Đã chạy local** ([discovery_5queries_deep.json](discovery_5queries_deep.json)) | Quét mọi đoạn của A | Case: `16/20 (80%)`<br>Passage: `17/20 (85%)`<br>**Union: `19/20 (95,0%)`** | Chưa qua reader/selector | Chứng minh nút thắt nằm ở **tạo needs & mở map đủ thân bài A**, không phải ở chỉ mục BM25. |
| **M5 Expanded Map + Multi-Need BM25** (`map=all`, dedupe bilingual, `opens=10..15`) | **Chưa chạy (Đề xuất)** | Dự kiến Pool `~40..80`/q | *Chưa chạy* | *Chưa chạy* | Mục tiêu đóng khoảng cách pool từ `40%` lên `>=85%` không tốn thêm dense/Modal embedding. |
| **M3 Hybrid (Dense + Case/Passage BM25 + RRF)** | **Chưa chạy cho M5 discovery (Đề xuất)** | Top-20 / Top-50 RRF | *Chưa chạy* | *Chưa chạy* | Tốn 1 lượt query embedding + Qdrant; dùng để đo độ lợi trên những gold không có từ khóa khớp sát (`d18`). |
| **M5 Expanded + Conditional Read-More + Aggregator + Selector** | **Chưa chạy (Đề xuất)** | End-to-end 10 discovery queries | *Chưa chạy* | *Chưa chạy* | Ma trận chính để khóa policy trước khi đánh giá trên `holdout`. |

### 6.2. Phần code cần bổ sung trong `pipeline_v2/` trước khi kiểm tiếp

Theo phân công hiện hành (chỉ ghi nhận thiết kế, chưa sửa code production trong lượt review này):

1. **[pipeline_v2/m5.py](../../m5.py) (M5 retrieval & opening schedule):**
   - Bổ sung chế độ duyệt hết `map` văn bản A (hoặc phân trang thích ứng cho thân bài sau khối tiếng Pháp) thay cho `max_map_pages=2` cứng.
   - Bổ sung cơ chế chọn lọc/gom nhóm `source_need` mang citation marker và quy phạm pháp lý trên toàn A.
   - Sửa logic `open_candidate` khi không có passage locator tường minh: luôn ghép `[1]` header (ngày/thẩm phán/tòa) + cửa sổ passage BM25 cao nhất thay vì `[1]-[3]` đầu văn bản.
2. **[pipeline_v2/m5_assessment.py](../../m5_assessment.py) (Assessment harness & aggregator):**
   - Mở rộng đánh giá từ 1 context (`locator_source_need_id`) sang tối đa `k_ctx` context đứng đầu cho mỗi ứng viên (không bỏ lại mọi context khác ở `pending_evidence` nếu ngân sách cho phép).
   - Loại bỏ gán cứng `speaker={"role": "unknown"}` (line 89), cho phép model hoặc parser gắn attribution thực tế và nới giới hạn `reason` hợp lý.
   - Bổ sung **bộ tổng hợp nhiều context (`aggregate_candidate_assessments`)** thay cho `rows[0]["case_relation"]` (line 283), có xét case-level veto theo niên đại/định danh.
   - Bổ sung nhánh cấp phát ngân sách đọc thêm (`expand_source` / `open_source`) cho hồ sơ `unknown` hoặc `bounded`.
3. **Module selector mới cho M5 (ví dụ `pipeline_v2/m5_selector.py`):**
   - Hiện chưa tồn tại (`selection_status="pending_selection"`, `selected=[]` tại line 296 của [m5_assessment.py](../../m5_assessment.py)). Cần triển khai selector số lượng biến thiên trên unique `(query, candidate)` cùng script đánh giá end-to-end micro-P/R/F1 trên đủ 10 `discovery_queries` trước khi chốt cấu hình cho `holdout`.

---

## 7. Danh mục artifact trong thư mục review

- Manifest & Ngữ liệu: [sample_manifest.json](sample_manifest.json), [dossiers.json](dossiers.json), [label_criteria.md](label_criteria.md)
- Scripts dựng & kiểm tra local: [build_dossiers.py](build_dossiers.py), [provenance.py](provenance.py), [test_m5_discovery_local.py](test_m5_discovery_local.py), [run_pilot.py](run_pilot.py), [analyze_pilot.py](analyze_pilot.py)
- Khảo sát raw & baseline retrieval: [inspect_discovery.py](inspect_discovery.py), [discovery_5queries_inspection.json](discovery_5queries_inspection.json), [inspect_deep.py](inspect_deep.py), [discovery_5queries_deep.json](discovery_5queries_deep.json), [inspect_candidates_raw.py](inspect_candidates_raw.py), [inspect_pair_details.py](inspect_pair_details.py), [inspect_edge_cases.py](inspect_edge_cases.py)
- Kết quả Pilot Live: [preflight_summary.json](pilot_v1/preflight_summary.json), [pilot_run_summary.json](pilot_v1/pilot_run_summary.json), [pilot_analysis.json](pilot_v1/pilot_analysis.json), và thư mục từng query `pilot_v1/{017984,090579,021095,078522,013909}/`.
