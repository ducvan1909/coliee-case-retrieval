# Báo cáo Forensic Audit: Vòng lặp `read_candidate_identity` <-> `read_query_citation_context` trong run `cpu-qwen38-053591-gatefix-20261205-01`

- **Run ID / Thư mục volume:** `cpu-qwen38-053591-gatefix-20261205-01`
- **CPU Root Call ID:** `fc-01M924KJ5GRQ15MT1PCS7PA9AX` (`TERMINATED`)
- **Chế độ audit:** Chỉ đọc (read-only) từ bản export volume đã khôi phục & đối soát toàn vẹn `2055` delta checkpoint + SQLite ledger tại `cache/cm4-qwen38-gatefix-loop-20261205/`. Không sửa code/prompt/config/snapshot đã seal, không deploy, không gửi inference mới.
- **Tài liệu máy đọc được kèm theo:**
  - Trace đầy đủ từng request `#234..#588` (`355` dòng): [loop_trace.jsonl](file:///g:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_qwen38_loop_audit_20261205/loop_trace.jsonl) và [loop_trace.csv](file:///g:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_qwen38_loop_audit_20261205/loop_trace.csv)
  - 12 request tiêu biểu đầy đủ wire/schema/feedback/tokens/hashes: [representative_requests.json](file:///g:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_qwen38_loop_audit_20261205/representative_requests.json)
  - Tổng hợp số liệu, `LoopGuard` replay, khảo sát `ord 1..51`, chi phí, helper RPC và ledger: [audit_summary.json](file:///g:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_qwen38_loop_audit_20261205/audit_summary.json)

---

## Tóm tắt điều hành

Vòng lặp chính xảy ra trên **cùng một cặp `query case` `053591.txt` / `need-33c3b08ef75e9a0056286b5d` (`query_id = da8a70b2...`) và `candidate case` `006222.txt`**, kéo dài liên tục qua **351 request không tạo thêm byte mới (`#238..#588`)** ngay sau bước đọc dư thừa đầu tiên (`#237`), tiêu tốn **`1,817,997` input tokens / `8,089` output tokens** (chưa tính `#588` CPU unreturned; đối soát GPU `#588` thêm `5,212` in / `23` out).

Nguyên nhân không phải host từ chối quyết định hay thiếu nút thoát trên schema (`conclude_candidate` và `request_identity_check` được mở ở `353/353` request `#236..#588` và `wire_m6.requested_evidence` rỗng ở `352/353` request), mà là **hiệu ứng cộng hưởng của 4 lớp lỗi**:
1. **Tool/state ([passage_review.py](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/passage_review.py#L520-L522), [L910-L923](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/passage_review.py#L910-L923)):** Chỉ có 1 slot `extra_target` và nhánh `if not extra: _intro(...)`, làm `read_candidate_identity` (`006222.txt [0, 900]`) và `read_query_citation_context` (`053591.txt [3940, 4256]` hoặc `[3678, 4798]`) **đá văng nhau ra khỏi prompt ở 100% các lượt sau `#236`** (`0/352` request `#237..#588` có cả hai đồng thời).
2. **Tool/state ([passage_review.py](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/passage_review.py#L724-L737)):** `read_candidate_identity` bỏ qua `delivered()` khi `identity_check_enabled=True` và không gắn `read_mode`, khiến lựa chọn đọc `[0, 900]` luôn hiện lại như mới ở mọi lượt lẻ.
3. **Input ([audit_summary.json](file:///g:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_qwen38_loop_audit_20261205/audit_summary.json#L4947-L5229)):** Ở survey (`#36 -> #37`), câu 1 của đoạn `[11]` (`[3940, 4178]`, xác định chủ thể `"the officer"`) bị cắt đi; `ord 37` chỉ thấy `"She concluded that the PA had not exhausted..."` (`[4178, 4256]`) ghép cùng `[10475, 10691]` (`Justice Décary` của đoạn `[25]`), sinh ra `need-33c3b08ef75e9a0056286b5d` giả và đóng băng packet `writer_source_v1` cụt chữ `"She"`.
4. **Control ([configured-spec.json](file:///g:/Git/coliee-case-retrieval/cache/cm4-qwen38-gatefix-loop-20261205/restored/work/configured-spec.json#L8280-L8298), [live.py](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/live.py#L515-L520), [prompt_profiles.py](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/prompt_profiles.py)):** `LoopGuard` phát hiện đúng 100% từ `#241` (`progress_warning`) và vượt ngưỡng dừng ở `#243` (`cycles=3`) / `#244` (`no_progress=6`), nhưng cấu hình `"loop_guard_mode": "warn"` không can thiệp, còn đoạn `RECOVERY` được chèn vào instructions chỉ là boilerplate sửa lỗi validation batch (`"Correct only the reported rejected input..."`).

---

## 1. Xác định chính xác đoạn lặp

### 1.1. Tách đúng theo `need_id` + `candidate case` + `target`/`revision` và giải đáp mốc `#236` vs `#237`

Kiểm tra trực tiếp `wire_aliases` trong manifest của `#236` ([fface381...json](file:///g:/Git/coliee-case-retrieval/cache/cm4-qwen38-gatefix-loop-20261205/restored/work/native/session/manifests/fface38157d2602180a1322996b74ec28d793d6cb1e8aec87413e02fd74e33cd.json)) và `#237` ([8cbc21a2...json](file:///g:/Git/coliee-case-retrieval/cache/cm4-qwen38-gatefix-loop-20261205/restored/work/native/session/manifests/8cbc21a26f0b3494e68241bd159c62335fab62eef8f3b7edb2283b91bd04dceb.json)) khẳng định **#236 (`wire_need_id="r25"`) và #237 (`wire_need_id="r24"`) thuộc CÙNG MỘT canonical need, KHÔNG phải hai need khác nhau**:

| Thuộc tính | Request `#236` | Request `#237` |
|---|---|---|
| `canonical_need_id` | `need-33c3b08ef75e9a0056286b5d` | `need-33c3b08ef75e9a0056286b5d` |
| `query_id` | `da8a70b2953f427d42028b11ba20e4dac7c4586ead01d2ff15e584b3475131a8` | `da8a70b2953f427d42028b11ba20e4dac7c4586ead01d2ff15e584b3475131a8` |
| `wire_need_id` (`m6.cm_context.need_id`) | `"r25"` (`wire_aliases["r25"]` = `need-33c3b0...`) | `"r24"` (`wire_aliases["r24"]` = `need-33c3b0...`) |
| `candidate_id` | `006222.txt` | `006222.txt` |
| `source_revision_in_need` | `null` (survey đã khóa) | `null` (survey đã khóa) |
| `review_evidence_revision` | `0` | `1` (sau đó tăng `+1/turn` tới `352` ở `#588`) |
| Vì sao alias wire dịch `r25 -> r24` | `_project_v2` đánh số tuần tự: `r1..r8` (8 excerpts, gồm `_intro` `[0,1568],[0,900],[237,250],[264,279]`) + `r9..r24` (16 `reading_options`) -> `r25` | Mất `_intro` nên chỉ còn `r1..r4` (4 excerpts) + `r5..r23` (19 `reading_options` gồm 3 `identity` `r21..r23`) -> `r24` |

Toàn bộ đoạn `#236..#588` chỉ xoay quanh `need-33c3b08ef75e9a0056286b5d` trên `candidate case` `006222.txt`, với `local['extra_target']` lật qua lại giữa **3 canonical targets**:
- `read_candidate_identity` -> `identity-e9f8cab72298c88e` (`006222.txt`, `[0, 900]`, `read_mode`: không gán): **176 lần** (`#237` + 175 lượt lẻ `#239..#587`).
- `read_query_citation_context` -> `target-f5f78a0a803c8ae4` (`053591.txt`, `[3940, 4256]` đoạn `[11]`, `read_mode="revisit"`): **89 lần** (lượt chẵn trong `#238..#586`).
- `read_query_citation_context` -> `target-11f03f1706728013` / `target-f602f070f51ddf14` (`053591.txt`, `[3678, 4798]` cụm `[10..12]` `near_original_scope`): **88 lần** (`#236` với `new_content`, 86 lượt chẵn `revisit` trong `#246..#586`, và `#588` đối soát GPU).

> [!NOTE]
> Ngoài vòng lặp chính ở Query 4 (`006222.txt`), các query trước cũng có hai đợt đọc lặp nhỏ (về sau tự thoát): Query 2 trên `004268.txt` (`#92..#113`, 22 reqs, 8 cảnh báo `LoopGuard`, 5 lần lỗi giả lập `release_requests`) và Query 3 trên `039558.txt` (`#191..#230`, 40 reqs, 32 cảnh báo `LoopGuard`, 2 lần `conclude_candidate` bị từ chối ở `#215, #216` do span `read_passage_attribution` chưa đọc hết).

### 1.2. Phân biệt trạng thái lifecycle của toàn bộ `588` controller requests

- **Admitted (trên CPU ledger):** `588` (`#1..#588`). Task 1 (`ta-01M924KMES6Q3FR2PV7EGBX00R`) chết vì `KeyboardInterrupt` trước `#1` với **0** controller request.
- **Submitted tới GPU (`Qwen.generate`):** `588` (`work/effects/000001..000588` đều có `attempt.json` và `submission.json`).
- **Returned về CPU:** `587` (`#1..#587` đều có `request_result`, `raw.json`, `returned.json`).
- **Accepted bởi harness (`schema_validation="passed"`, `cm_tool_repair=null`):** `587/587` request đã trả về. Không có request nào bị từ chối ở tầng schema/transport trong `#1..#587`.
- **Executed:** `587` (`579` `status="success"`, `8` `status="error"` tại tầng ngữ nghĩa/ràng buộc: `#98, #104, #105, #106, #111` trên `004268.txt`; `#154` trên `094029.txt`; `#215, #216` trên `039558.txt`). Trong đoạn Query 4 (`#234..#587`), **100% (`354/354`) đều `accepted` và `executed` thành công**.
- **Request `#588` (`55f52749...`, call `fc-01M92EXYKD16B00NGCMYBW5EF9`):** Đã `admitted` (`created_at = 1796452839.98`) và `submitted` (`submitted_at = 1796452842.18`), **KHÔNG returned trên CPU** (bị hủy `InputCancellation` trước khi nhận kết quả -> không có `request_result`, `accepted=false`, `executed=false` trong ledger). Kiểm tra read-only cùng `call_id` trên GPU ([modal_readonly_metadata.json](file:///g:/Git/coliee-case-retrieval/cache/cm4-qwen38-gatefix-loop-20261205/modal_readonly_metadata.json)) xác nhận worker GPU trả về `SUCCESS` với `{"action": "read_query_citation_context", "args": {"target_ref": "r10"}}`, mà theo manifest `#588` là `target-f602f070f51ddf14` (`053591.txt [3678, 4798]`, `read_mode="revisit"`).

### 1.3. Các mốc ranh giới chính xác của vòng lặp

| Mốc | Request | Giải thích chính xác |
|---|---|---|
| Chuyển sang `need-33c3b0...` & mở `006222.txt` | `#234`, `#235` | `#234` (`query`) gọi `search_corpus`; `#235` (`results`) gọi `open_candidate_passages` vào `006222.txt`. |
| Hành động đọc hợp lệ cuối trước vòng lặp (đem lại bytes mới cuối cùng) | `#236` (`read_query_citation_context(r11)` `[3678, 4798]`) | Trước `#236`, `053591.txt` còn 3 khe `\r\n` (`[3938,3940]`, `[4256,4258]`, `[4796,4798]` = **+6 bytes**) chưa ghép liền. Đọc `[3678, 4798]` giúp lấp +6 bytes đó khi nạp prompt `#237`, đồng thời đẩy `LoopGuard` `no_progress` giữ ở `0`. |
| Bắt đầu chọn lại vùng đã giao (lần đọc dư thừa #1) | `#237` (`read_candidate_identity(r21)` `[0, 900]`) | `[0, 900]` đã được giao ở `#236` (trong `_intro`), nhưng bị văng khỏi prompt `#237` nên model chọn đọc lại `[0, 900]`. |
| **Điểm khởi đầu thuần vòng lặp (`0` byte mới hoàn toàn)** | **`#238` -> `#588` (`351` turns; `350` CPU returned)** | Từ admission của `#238` trở đi không có bất kỳ byte mới nào được giao (`053591.txt = 12,808`, `006222.txt = 2,281`). `#238` tăng `no_progress = 1` và khởi tạo State B (`006222.txt [0, 900]`). |
| Lần đầu `LoopGuard` bật `warning` trong wire input | `#241` | `progress_warning: {"cycles": 2, "no_progress": 3}` và gắn `RECOVERY` vào cuối `instructions_text`. |
| Lần đầu vượt ngưỡng `cycle_limit = 3` / `no_progress_limit = 6` | `#243` / `#244` | `#243`: `cycles=3, no_progress=5` (`reason="semantic_context_cycle"` nếu mode=`stop`). `#244`: `cycles=3, no_progress=6`. |
| Kết thúc quan sát | `#587` (returned) / `#588` (submitted) | `#587` trả về `read_candidate_identity(r21)` (`guard_before: 175/349 -> guard_after: 89/350`); `#588` nhận `progress_warning: {"cycles": 89, "no_progress": 350}` rồi dừng do `InputCancellation`. |

---

## 2. Dựng lại những gì model thực sự nhìn thấy (12 request tiêu biểu)

Mọi số liệu dưới đây trích trực tiếp từ `events.sqlite3`, `manifests/*.json`, `work/effects/*/attempt.json` và [representative_requests.json](file:///g:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_qwen38_loop_audit_20261205/representative_requests.json).

### 2.1. Bảng đối chiếu 12 request tiêu biểu (`#234..#588`)

| Ord | `request_id` / `call_id` | `instructions_sha256` (`RECOVERY`?) | Bytes prompt / In / Out tokens | Latency / Transp (ms) | Wire `excerpts` (spans thực xuất hiện) | `last_action` & `progress_warning` trong wire | Raw JSON output & Action canonical | `LoopGuard` (trước -> sau) |
|---|---|---|---|---|---|---|---|---|
| **234** | `87933ced...` `fc-01M92BQQZM...` | `77d874d0...` (`permit_selection`, No) | `11,451 B` `3,026` / `23` | `4,548.7` / `8,949.0` | `053591.txt [7125, 7619]` (`r23`) | `conclude_search_query` (`success`); `pw=null` | `search_cases_by_issue(source_need_ref="r1")` -> `search_corpus` | `1/1 -> 1/0` (`warn=F`) |
| **235** | `dd34728a...` `fc-01M92BR1K7...` | `1ceef65b...` (`candidate_list`, No) | `6,824 B` `1,614` / `22` | `2,341.4` / `6,612.3` | `[]` (chỉ có 5 card trên page đầu) | `search_corpus` (`hit_count=10`); `pw=null` | `open_candidate_passages(candidate_ref="r2")` -> `006222.txt` | `1/0 -> 1/1` (`warn=F`) |
| **236** | `fface381...` `fc-01M92BR8R4...` | `0d1f58b6...` (`candidate_review`, No) | `21,283 B` `5,688` / `23` | `7,174.7` / `11,332.6` | `053591`: `[4178,4256]` (x2), `[10475,10691]`; `006222`: `[0,1568]`, `[0,900]`, `[237,250]`, `[264,279]`, `[41928,42641]` | `open_candidate_passages` (`success`); `pw=null`; `qsc=r28` | `read_query_citation_context(target_ref="r11")` -> `target-11f03f1706728013` (`053591 [3678,4798]`, `new_content`) | `1/1 -> 1/0` (`warn=F`) |
| **237** | `8cbc21a2...` `fc-01M92BRMNV...` | `0d1f58b6...` (`candidate_review`, No) | `20,033 B` `5,234` / `24` | `7,278.7` / `11,551.6` | `053591`: `[3678,4798]`, `[4178,4256]`, `[10475,10691]`; `006222`: chỉ `[41928,42641]` (mất `[0,900]`) | `read_query_citation_context`; `pw=null`; `req_ev=[r28: 3678..4798]` | `read_candidate_identity(target_ref="r21")` -> `identity-e9f8cab72298c88e` (`006222 [0,900]`) | `1/0 -> 1/0` (`warn=F`) |
| **238** | `3ad43b1e...` `fc-01M92BS08D...` | `0d1f58b6...` (`candidate_review`, No) | `19,297 B` `5,147` / `23` | `7,090.5` / `11,557.4` | `053591`: `[4178,4256]` (x2), `[10475,10691]`; `006222`: `[0,900]`, `[237,250]`, `[264,279]`, `[41928,42641]` | `read_candidate_identity`; `pw=null`; `req_ev=null` | `read_query_citation_context(target_ref="r21")` -> `target-f5f78a0a803c8ae4` (`053591 [3940,4256]`, `revisit`) | `1/0 -> 1/1` (`warn=F`) |
| **239** | `e6b0f059...` `fc-01M92BSCCW...` | `0d1f58b6...` (`candidate_review`, No) | `19,127 B` `5,025` / `24` | `4,267.3` / `8,434.3` | `053591`: `[3940,4256]`, `[4178,4256]`, `[10475,10691]`; `006222`: `[41928,42641]` | `read_query_citation_context`; `pw=null`; `req_ev=null` | `read_candidate_identity(target_ref="r21")` -> `identity-e9f8cab72298c88e` (`006222 [0,900]`) | `1/1 -> 1/2` (`warn=F`) |
| **241** | `54a999a2...` `fc-01M92BSY2H...` | `1507ca30...` (`candidate_review`, **Yes**) | `19,455 B` `5,087` / `22` | `4,103.0` / `8,046.8` | Như `#239` (`053591 [3940,4256]` + `006222 [41928,42641]`) | `read_query_citation_context`; `pw={"cycles": 2, "no_progress": 3}` | `read_candidate_identity(target_ref="r21")` -> `006222 [0,900]` | `2/3 -> 2/4` (`warn=T`) |
| **243** | `caa237e7...` `fc-01M92BTFH3...` | `1507ca30...` (`candidate_review`, **Yes**) | `19,455 B` `5,087` / `22` | `4,109.0` / `8,289.3` | Như `#239` | `read_query_citation_context`; **`pw={"cycles": 3, "no_progress": 5}`** | `read_candidate_identity(target_ref="r21")` -> `006222 [0,900]` | `3/5 -> 3/6` (`stop=T` nếu mode=`stop`) |
| **244** | `63d69471...` `fc-01M92BTR5F...` | `1507ca30...` (`candidate_review`, **Yes**) | `19,625 B` `5,209` / `23` | `4,126.4` / `8,252.4` | Như `#238` (`006222 [0,900]` + `053591 [4178,4256]`) | `read_candidate_identity`; **`pw={"cycles": 3, "no_progress": 6}`** | `read_query_citation_context(target_ref="r21")` -> `053591 [3940,4256]` (`revisit`) | `3/6 -> 4/7` (`stop=T`) |
| **380** | `70eabe0a...` `fc-01M92D1PDM...` | `1507ca30...` (`candidate_review`, **Yes**) | `19,628 B` `5,212` / `23` | `4,094.6` / `9,006.5` | Như `#238` | `read_candidate_identity`; `pw={"cycles": 35, "no_progress": 142}` | `read_query_citation_context(target_ref="r10")` -> `target-f602f070f51ddf14` (`053591 [3678,4798]`, `revisit`) | `35/142 -> 71/143` |
| **587** | `8c6b0dd6...` `fc-01M92EXNS8...` | `1507ca30...` (`candidate_review`, **Yes**) | `5,091` / `22` | `4,171.1` / `8,198.8` | Như `#239` (`053591 [3940,4256]` + `006222 [41928,42641]`) | `read_query_citation_context`; **`pw={"cycles": 175, "no_progress": 349}`** | `read_candidate_identity(target_ref="r21")` -> `006222 [0,900]` | `175/349 -> 89/350` |
| **588** | `55f52749...` `fc-01M92EXYKD...` | `1507ca30...` (`candidate_review`, **Yes**) | `19,628 B` `5,212` / *(GPU: `23`)* | *(CPU unret.; GPU `4,196.0`)* | Như `#238` (`006222 [0,900]` + `053591 [4178,4256]`) | `read_candidate_identity`; **`pw={"cycles": 89, "no_progress": 350}`** | *CPU chưa executed*; GPU raw: `read_query_citation_context(target_ref="r10")` -> `target-f602f070f51ddf14` (`053591 [3678,4798]`, `revisit`) | `89/350 -> null` |

*(Ghi chú hashes: từ `#241..#588`, manifest `payload_sha256` & `rendered_prompt_sha256` thay đổi theo từng lượt chỉ vì `progress_warning` tăng số đếm `cycles`/`no_progress` và trong State C `[3678,4798]` vs State A `[3940,4256]`; còn `excerpts_sha256` ở trạng thái B `#238, #244, #380, #588` giữ nguyên tuyệt đối `13165633833c66c92cfcebf9b2c1681f75481cc4df17292473585077d9b2da9c`, `schema_sha256` giữ nguyên `4da01616c86007a79958e787fd61811bc240fc8c804b5f90c7a79ed28f6a1f13`, và tại trạng thái A `#239, #241, #243` `excerpts_sha256` giữ nguyên `2a03e58f86b4447d11185199fffe9a818f723725d0865fab4fa251d91aded73b`.)*

### 2.2. Phân tách rõ **Available** vs **Delivered** vs **Visible (tại lượt)** vs **Model Selected**

Tại thời điểm bước vào `#238` (và kéo dài nguyên vẹn tới `#588`):
- **Available trong corpus / regions:** Toàn bộ `053591.txt` (`13,312 B`, 29 đoạn, gồm `[10..12]` `[3678, 4798]`) và `006222.txt` (`45,117 B`, gồm intro `[0, 1568]` + passage `[41928, 42641]`).
- **Delivered trong `state.delivered`:** `053591.txt` đã giao **`12,808 B`** (gồm liền mạch `[3678, 5230]`: toàn bộ `[10]`, `[11]`, `[12]`, `[13]`); `006222.txt` đã giao **`2,281 B`** (`[0, 1568]` + `[41928, 42641]`). Tức là **mọi bằng chứng cần thiết để kết luận đều ĐÃ ĐƯỢC DELIVER TỪ `#237`**.
- **Visible thực tế trong `wire_payload['excerpts']` (sau `compile_view` + `_fit_review_payload`):**
  - **Lượt chẵn (`#238, #240, ..., #588` — State B):** Model thấy `006222.txt [0, 900]` + `[237, 250]` + `[264, 279]` + `[41928, 42641]`, **NHƯNG mất hoàn toàn `[3940, 4178]`** của `053591.txt` (chỉ thấy câu cụt `[4178, 4256]` `"She concluded..."` + đoạn lạc `[10475, 10691]` `Justice Décary`).
  - **Lượt lẻ (`#237, #239, ..., #587` — State A / State C):** Model thấy `053591.txt [3940, 4256]` (hoặc `[3678, 4798]`) nên hiểu `"She"` là H&C officer, **NHƯNG mất hoàn toàn `006222.txt [0, 900]` / `[0, 1568]`**, chỉ còn `[41928, 42641]` (đoạn `[35]` cắt đầu `"rthermore..."`).
- **Model Selected (`retain_evidence` = chưa bao giờ dùng):** Model không lần nào sử dụng tham số `retain_evidence` hay `release_requests` trong `#236..#588` (`wire_m6_retained_evidence_nonempty = 0/353`); model chỉ gọi thuần `target_ref` của `read_candidate_identity` (`r21`) hoặc `read_query_citation_context` (`r21` hoặc `r10`).

---

## 3. Hai hành động đọc có đem lại gì mới không?

1. **Span/cursor và quay lại đầu vùng:**
   - Ở mọi lượt `read_candidate_identity` (`176/176` lần), model chọn đúng một target duy nhất là `r21` (`006222.txt [0, 900]`), chưa bao giờ chọn `r22` (`[237, 250]`) hay `r23` (`[264, 279]`). Vì `900 <= byte_limit (3200)` và `passage_review.py:506, 912-923` lưu `purpose_positions[fp] = left (0)`, mỗi lần quay lại luôn đọc từ `cursor = 0` đến `900`.
   - Ở mọi lượt `read_query_citation_context` (`177/177` lần tính cả `#236`), model chỉ xoay quanh `[3940, 4256]` (`316 B`, `89` lần) và `[3678, 4798]` (`1120 B`, `88` lần), luôn `cursor = left` và in nguyên vẹn cùng một đoạn văn bản từ đầu tới cuối.
2. **Evidence mới (bytes/refs) & câu chuyện `+6` bytes ở `#237/#238`:**
   - Trong survey, các đoạn `[10]` (`[3678, 3938]`), `[11]` (`[3940, 4256]`) và `[12]` (`[4258, 4796]`) được giao tách rời, chừa lại **3 cặp `\r\n`** ở `[3938, 3940]`, `[4256, 4258]`, `[4796, 4798]` (**6 bytes**). Vì vậy khi `#236` gọi `[3678, 4798]`, `_gaps` đánh dấu `read_mode="new_content"` và lần nạp `#237` (ghi vào ledger khi `#237` admitted, đo diff trước `#238`) giao đúng 6 bytes `\r\n` đó, nối liền `[3678, 5230]`.
   - Từ `#238..#588` (**351 request liên tiếp**): **`0` bytes mới** và **`0` refs mới**. Nội dung các excerpt ở cặp chẵn/lẻ lặp lại từng byte (`excerpts_sha256` chỉ lật giữa `13165633...` và `2a03e58f...` / hash State C).
3. **Mất context cũ khi đổi tool & 0% đồng hiện diện:**
   - Do [passage_review.py:910-921](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/passage_review.py#L910-L921) chỉ giữ một `local['extra_target']` duy nhất, gọi `read_candidate_identity` sẽ đẩy `extra_target` sang `006222.txt` (xóa `[3940, 4178]` / `[3678, 4798]`), và gọi `read_query_citation_context` lại đẩy `extra_target` sang `053591.txt`, khiến nhánh `if not extra:` ([L520-L522](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/passage_review.py#L520-L522)) tắt `_intro()` và xóa luôn `[0, 900]` + `[0, 1568]` + `[237, 250]` + `[264, 279]` của `006222.txt`.
   - Trong toàn bộ `353` request của cặp này (`#236..#588`), **số lượt mà cả identity `[0, 900]` của `006222.txt` lẫn toàn đoạn `[11]` `[3940, 4256]` của `053591.txt` cùng xuất hiện là `0`** (`352` lượt `#237..#588` khuyết một trong hai; `#236` có `[0, 900]` nhưng lại thiếu `[3940, 4178]`).
4. **Shared `query_source_context` (`writer_source_v1`) đi vào packet ra sao?**
   - **Có đi vào thực tế và đúng binding:** Trong cả `353/353` lượt `#236..#588`, `m6.query_source_context` xuất hiện (`context_id = r28` ở `#236`, `r27` ở `#237..#588`, canonical writer request `e361792c2a5cf833a28bf3c54347a58d33674f8cb8cf16ea02caba6e0a96f8fb` = `ord 37`), `retrieval_query = "PA had not exhausted all courses of action open to him"`, `source_refs = ["r2", "r3"]`, khớp 100% nguyên văn từ `053591.txt`.
   - **Nhưng chính `ord 37` lại là nguồn lỗi cắt ngữ cảnh:** Ở `ord 36` (`5932a960...`), model đã thấy trọn đoạn `[11]` `[3940, 4256]` (`"[11]\r\nIn its negative decision on the H&C application... the officer decided that the articles submitted as evidence were insufficient to allow her to find that state protection was inadequate. She concluded that the PA had not exhausted all courses of action open to him."`) và đã chấm đúng câu 1 (`[3940, 4178]`) là `no_search_needed / facts` (`"Describes the officer's specific factual findings..."`). Tới `ord 37`, phần câu 1 đã screen bị lược bỏ, chỉ còn **câu 2 cụt `[4178, 4256]`** ghép với đoạn kề sau chưa screen của buffer là `[25]` `[10475, 10691]` (`Justice Décary stated:`). Vì mất chữ `"the officer"` ở `[3940, 4178]`, `Qwen3.8` tại `ord 37` tưởng nhầm `"She"` là trích dẫn án lệ (`attribution="court"`, `decision="search_needed"`), tự đặt `context_complete=true` (dù host ghi nhận `paragraph_complete=false`), và host duyệt luôn làm `source_need` mới với hai mảnh `[4178, 4256]` + `[10475, 10691]`.
   - **Kiểm tra quotation / post-quote citation:** Trong `053591.txt [10..13]` (`[3678, 5230]`) **không có trích dẫn hay dấu ngoặc kép án lệ nào cả** (chỉ thuật lại quyết định của H&C officer). Ở đây thứ bị mất là **phần quy chiếu ngay trước câu anchor (`[3940, 4178]`)**, không phải citation sau quotation. Trong khi đó `006222.txt` đoạn `[35]` (`[41928, 42641]`) có cụm `"exhausted all the courses of action open to him or her"` lấy từ án thứ ba `<FRAGMENT_SUPPRESSED> 206 N.R. 272`, nên retrieval kéo đoạn này lên.

---

## 4. Tại sao model chưa chuyển sang quyết định?

Kiểm tra schema JSON (`eff_att['payload']['kwargs']['schema']`) trên toàn bộ `353` request (`#236..#588`) cho kết quả rõ ràng:

1. **Các nhánh quyết định KHÔNG bị ẩn hay khóa bởi readiness gate:**
   - `conclude_candidate` có mặt ở **`353/353` request**, luôn mở `citation_relation` in `("cites_other", "unresolved")`. Với `"unresolved"`, nhánh `anyOf` trong schema cho phép `b_refs: minItems=0` và `identity_refs: minItems=0` (`a_refs` min `1`, luôn có `r1..r3`).
   - `request_identity_check` có mặt ở **`353/353` request**, luôn mở `target_status` in `("bound", "unbound")`, `a_refs` min `1`, `b_identity_refs` min `0`, `b_rule_refs` min `0`.
   - `return_to_candidates`, `read_case_passages`, `read_passage_attribution` cũng có mặt liên tục trong `353/353` request.
2. **Trạng thái `requested_evidence` trên wire thực tế KHÔNG chặn ở `#238..#588`:**
   - Dù `canonical_context['passage_session']['review_evidence']['read_requests']` vẫn lưu `status: "pending"` ở `352/353` request (vì [passage_review.py:841](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/passage_review.py#L841) gọi `refresh()` trước `add_request()` ở dòng `920`), `compile_view()` ([L555-L557](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/passage_review.py#L555-L557)) lại chạy `refresh()` trên `review_draft` trước khi dựng `m6.requested_evidence`.
   - Hệ quả thực đo: `wire_m6.requested_evidence` chỉ xuất hiện **1 lần duy nhất ở `#237`** (chờ +6 bytes `\r\n` của `[3678, 4798]`) và **`null` ở toàn bộ `352` lượt còn lại (`#238..#588`, kể cả `#236`)**. Host **không** từ chối hay bắt model đọc tiếp.
   - *(Đáng chú ý: Ở các lượt lẻ `#237, #239, ..., #587`, khi `[0, 900]` bị đẩy ra, `identity_refs` trong schema bị co từ `5` refs xuống còn đúng `1` ref `['r4']` là `[41928, 42641]` — đoạn rule chứ không phải header `006222.txt` — nên `cites_other` thiếu ref định danh đích danh của candidate, còn `unresolved` vẫn dùng được.)*
3. **Bẫy bất đối xứng của tool options & tự chọn ở `temperature = 0.0`:**
   - `read_query_citation_context` gắn nhãn `read_mode: "revisit"` cho `[3940, 4256]` và `[3678, 4798]`, nhưng ở lượt chẵn prompt bị mất câu `[3940, 4178]` nên model vẫn ưu tiên bấm đọc lại ngữ cảnh `"She concluded..."` (`[3940, 4256]` hoặc cụm `[3678, 4798]` đứng ngay dòng đầu của `query_source_regions`).
   - Ngược lại, ở lượt lẻ prompt mất hoàn toàn `[0, 900]` của `006222.txt` và [passage_review.py:725-726](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/passage_review.py#L725-L726) **không trừ `delivered()`** khi `identity_enabled=True` cũng **không gắn `read_mode`** (`MISSING` ở `528/528` options trên `176` lượt). Thấy mất hoàn toàn mở bài candidate và thấy `read_candidate_identity` mới xuất hiện sạch sẽ không cảnh báo `"revisit"`, model với `temperature = 0.0` luôn chọn `read_candidate_identity(r21)`.
   - Kết luận: **Model tự chọn đọc tiếp tại cả hai pha**, không phải bị host ép đọc (khác với lỗi `Unread requested evidence` từng chặn `#154, #215, #216`), nhưng lựa chọn tất định đó bị gài bẫy trực tiếp bởi hai trạng thái khuyết nửa chứng cứ luân phiên nhau.

---

## 5. `LoopGuard` hoạt động ra sao?

Replay trực tiếp `live.LoopGuard(no_progress_limit=6, cycle_limit=3)` qua toàn bộ `2350` event ledger cho **`0` sai lệch (`guard_mismatches = 0 / 588`)** so với `progress_warning` thực xuất hiện trong wire payload.

1. **Cách `LoopGuard` tính tiến triển & độ trễ 1 nhịp của `current_records` ([live.py:223-295](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/live.py#L223-L295)):**
   - `substantive(state)` băm `candidates`, `fetched`, `delivered`, `assessments`, cộng `screened_query_spans`, `deferred_pairs`, `finalized_candidates`. Vì từ `#238` trở đi không có byte nào mới được giao và không có kết luận mới, `no_progress` tăng đều `+1` mỗi turn từ `#238` (`guard_after: 1`) đến `#587` (`guard_after: 350`).
   - `key` cho `cycles` băm cả `_intervals(list(state.current_records.values()))`. Do `_observe_progress` chạy ngay sau `execute_pending()`, `state.current_records` vẫn mang danh sách excerpt của **request vừa thực thi** (trước khi `prepare()` cho request kế tiếp dựng excerpt mới). Do đó:
     - Lượt chẵn (`State B` nhìn thấy `[0, 900]`) đếm riêng đến `175` (tổng `176` lần tính cả `#238`).
     - Lượt lẻ tách làm 2 nhóm (`State A` nhìn thấy `[3940, 4256]`: `89` lần; `State C` nhìn thấy `[3678, 4798]`: `86` lần sau mốc reset + `1` lần trước reset ở `#237`). Đó là lý do ở `#587` (`guard_before`) hiện `cycles: 175, no_progress: 349`, còn ở `#588` hiện `cycles: 89, no_progress: 350`.
2. **Xác nhận `progress_warning` thực có trong input model & không bị cắt bởi token-fit:**
   - Tổng cộng có `392` request nhận `progress_warning` trên wire toàn run (`348` request liên tiếp `#241..#588` trên `006222.txt`, `32` trên `039558.txt`, `8` trên `004268.txt`, `4` đơn lẻ khác).
   - Ở `006222.txt`: bật cảnh báo đầu tiên tại `#241` (`{"cycles": 2, "no_progress": 3}`); chạm `cycle_limit = 3` tại `#243` (`{"cycles": 3, "no_progress": 5}`); chạm `no_progress_limit = 6` tại `#244` (`{"cycles": 3, "no_progress": 6}`).
   - `_fit_review_payload` ([engine.py:2555-2625](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/engine.py#L2555-L2625)) không hề drop `progress_warning`: cả `last_action_feedback['progress_warning']` và đoạn suffix trên `instructions_text` (`instructions_sha256` đổi `0d1f58b6... -> 1507ca30...`) đều xuất hiện nguyên vẹn trong prompt gửi GPU từ `#241` đến `#588`.
3. **Vì sao `progress_warning` vô hiệu trước vòng lặp:**
   - **Guard đo đúng hoàn toàn, nhưng cấu hình không cho can thiệp:** [configured-spec.json](file:///g:/Git/coliee-case-retrieval/cache/cm4-qwen38-gatefix-loop-20261205/restored/work/configured-spec.json#L8280-L8298) niêm phong `"loop_guard_mode": "warn"`, `"cycle_limit": 3`, `"no_progress_limit": 6`. Nên nhánh `if outcome['stop'] and loop_guard_mode == 'stop'` ở [live.py:519](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/live.py#L519) không bao giờ chạy.
   - **Tín hiệu đưa vào prompt quá mơ hồ và sai ngữ cảnh:** Trong `last_action_feedback` chỉ có hai số nguyên `{"cycles": N, "no_progress": M}` không nói nguyên nhân hay hành động nào bị lặp; còn đoạn text nối thêm khi có `progress_warning` trong [prompt_profiles.py](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/prompt_profiles.py) là:
     > `"Correct only the reported rejected input using the current tool schema and source choices. Preserve unresolved work and coverage. Respect the current batch maximum, including recovery to one item. Do not repeat an unknown submitted request or claim unexecuted work was completed."`
     Câu này viết cho lỗi **rejected input / batch limit** chứ hoàn toàn không cảnh báo rằng model đang lặp hai lệnh đọc đã giao đủ bytes và nên giữ `retain_evidence` / kết luận `unresolved` / `return_to_candidates`.

---

## 6. Nguyên nhân gốc (ưu tiên, tách lớp, kèm evidence)

| # | Tầng | Nguyên nhân & Cơ chế | Evidence tiêu biểu | Mức chắc chắn |
|---|---|---|---|---|
| **1** | **Tool/state** | **Single-slot `extra_target` + tắt `_intro` gây 0% đồng hiện diện chứng cứ:** [passage_review.py:921](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/passage_review.py#L921) ghi đè `extra_target` giữa query read và candidate read; [L520-L522](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/passage_review.py#L520-L522) bỏ qua `_intro()` ngay khi `extra_target` khác `None`. Đọc `053591.txt` thì mất identity `006222.txt [0,900]`; đọc `006222.txt` thì mất đầu đoạn `[11]` `[3940,4178]` của `053591.txt`. | `#236 -> #237 -> #238`: `excerpts` `#236` có `[0,1568],[0,900]` nhưng thiếu `[3940,4178]`; `#237` có `[3678,4798]` nhưng mất sạch `[0,900]`; `#238` lấy lại `[0,900]` thì mất `[3678,4798]` và `[3940,4178]`. Tỷ lệ đồng hiện diện = `0/353`. | **Rất cao** (trực tiếp chứng minh trong code & `loop_trace.jsonl`) |
| **2** | **Tool/state** | **`read_candidate_identity` không kiểm tra `delivered()` và thiếu `read_mode`:** Ở [passage_review.py:725-726](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/passage_review.py#L725-L726), `if not identity_enabled: prior_identity += delivered(...)` khiến `identity_enabled=True` bỏ qua hoàn toàn lịch sử đã giao, và không gắn `read_mode='revisit'` cho `r21..r23`. Mỗi lượt `extra_target` chuyển sang query case là `read_candidate_identity` bật lại như chưa từng đọc. | `schema_checks_236_588`: `read_candidate_identity_read_modes: {"MISSING": 528}` trên toàn bộ `176` lượt lẻ (`#237..#587`). Ở `#239, #241, ..., #587` dù `[0, 900]` đã giao từ `#236`, option `r21` vẫn hiện lại sạch sẽ. | **Rất cao** (code & schema toàn bộ run) |
| **3** | **Input** | **Cắt câu giữa đoạn `[11]` ở survey `ord 37` tạo need giả và packet `writer_source_v1` cụt chữ `"She"`:** `ord 36` đã screen `[3940, 4178]` (`"the officer decided..."`) nên `ord 37` chỉ nhận câu 2 `[4178, 4256]` (`"She concluded..."`) + `[10475, 10691]` (`Justice Décary`). Packet cụt này bám theo `353/353` lượt `#236..#588`, làm mọi lượt chẵn chỉ hiện `"She concluded..."` khiến model tưởng còn thiếu attribution trên `query case`. | [audit_summary.json](file:///g:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_qwen38_loop_audit_20261205/audit_summary.json#L4947-L5229) (`ord 36` vs `ord 37`: `paragraph_coverage="partial"`, `visible_span_bytes=[4178,4256]`) và `query_source_context` trong `#238, #244, #380, #588`. | **Rất cao** (lỗi khởi phát chuỗi nhân quả) |
| **4** | **Control** | **`loop_guard_mode="warn"` không giới hạn vòng lặp + `RECOVERY` instruction sai đích:** `LoopGuard` phát hiện chuẩn xác ở `#241` và vượt ngưỡng dừng tại `#243/#244`, nhưng `loop_guard_mode="warn"` giữ nguyên chạy tới khi operator hủy ở `#588`; còn text `RECOVERY` là mẫu dành cho batch validation error, không yêu cầu thoát loop đọc. | [configured-spec.json:L8284-8287](file:///g:/Git/coliee-case-retrieval/cache/cm4-qwen38-gatefix-loop-20261205/restored/work/configured-spec.json#L8280-L8298), [live.py:519](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/live.py#L519), `#241..#588` `instructions_text`. | **Rất cao** (quyết định quy mô thiệt hại `~345` lượt thừa) |
| **5** | **Model (tương tác ở `temp=0.0`)** | **Model ưu tiên đọc lại để lấp mảnh thiếu cục bộ thay vì chốt `unresolved` / dùng `retain_evidence`:** Ở `temperature=0.0`, dù `conclude_candidate(unresolved)` và `request_identity_check` luôn hợp lệ trên mọi lượt `#238..#588`, trước prompt luôn bị thiếu đúng mảnh đối chiếu (thiếu `[3940,4178]` ở lượt chẵn hoặc thiếu `[0,900]` ở lượt lẻ) và không hiểu cảnh báo `progress_warning`, `Qwen3.8` rơi vào chu kỳ tất định chu kỳ 2. | `#238..#587`: `175` lần `read_candidate_identity(r21)` + `175` lần `read_query_citation_context(r21/r10)`; `0` lần gọi `conclude_candidate`, `retain_evidence` hay `return_to_candidates`. | **Cao** (xác nhận bởi deterministic parity `#238..#588`) |

**Quan hệ giữa 5 nguyên nhân:** Nguyên nhân **(3)** tạo ra `need-33c3b0...` từ câu văn cụt `"She concluded..."`; nếu chỉ có (3), ở `#236 -> #237` model đã đọc đoạn `[3678, 4798]` chứa đầy đủ `"the officer"` để nhận ra đây không phải trích dẫn án lệ (`unresolved` hoặc `cites_other`). Chính **(1)** làm `[0, 900]` bị đẩy ra ngay lúc `[3678, 4798]` xuất hiện ở `#237`, còn **(2)** đẩy model quay lại đọc `[0, 900]` ở `#237`, từ đó **(1) + (2) + (3) + (5)** khóa chặt chu kỳ 2, và **(4)** cho phép chu kỳ đó chạy không phanh suốt `351` lượt tới khi hủy tay.

---

## 7. Chi phí, tài nguyên và tình trạng sau hủy

### 7.1. Thống kê từng giai đoạn (không đếm trùng checkpoint)

Nguồn: Ledger & effects [audit_summary.json:L7186-L7817](file:///g:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_qwen38_loop_audit_20261205/audit_summary.json#L7186-L7817).

| Giai đoạn / Khoảng request | Admitted / Returned | Input tokens (admitted / returned) | Output tokens (returned) | Provider latency sum (s) | Transport elapsed sum (s) | Wall-clock span (s) |
|---|---:|---:|---:|---:|---:|---:|
| Survey (`#1..#50`) | `50` / `50` | `333,328` / `333,328` | `7,358` | `809.60` | `1,163.14` | `1,177.92` (`#1 created -> #50 rec`) |
| Query 1 (`#51..#89`, `need-7ee6a8...`) | `39` / `39` | `149,802` / `149,802` | `1,994` | `338.05` | `667.11` | `684.77` |
| Query 2 (`#90..#161`, `need-22dd25...`, gồm vòng nhỏ `004268.txt`) | `72` / `72` | `334,646` / `334,646` | `3,852` | `624.03` | `936.94` | `976.50` |
| Query 3 (`#162..#233`, `need-7552d1...`, gồm vòng `039558.txt`) | `72` / `72` | `327,162` / `327,162` | `2,720` | `421.49` | `729.07` | `775.20` |
| **Tổng ngoài Query 4 (`#1..#233`)** | **`233` / `233`** | **`1,144,938` / `1,144,938`** | **`15,924`** | **`2,193.17`** | **`3,496.27`** | — |
| Query 4 pre-loop (`#234..#237`, gồm `#236` đọc cuối +6 B & `#237` lặp #1) | `4` / `4` | `15,562` / `15,562` | `92` | `21.34` | `38.45` | `38.96` |
| **Đoạn thuần vòng lặp 0 byte mới (`#238..#587` CPU returned)** | **`350` / `350`** | **`1,817,997` / `1,817,997`** | **`8,089`** | **`1,484.44`** (`24.74m`) | **`3,013.55`** (`50.23m`) | `3,305.20` (`#238 -> #587 rec`) |
| Request `#588` (CPU admitted, **GPU reconciled**) | `1` / `0` (CPU) | `5,212` admitted (`5,212` GPU) | *unknown on CPU* (`23` GPU) | *unknown CPU* (`4.20s` GPU) | *unknown CPU* | `+4.78s` tới `#588 sub` (`+18.72s` tới `task_2 finish`) |
| **Tổng đoạn lặp kể cả `#588` đối soát GPU (`#238..#588`)** | **`351` / `350`+1 GPU** | **`1,823,209`** | **`8,112`** (`8,089 + 23` GPU) | **`1,488.63`** | `3,013.55` + *unknown #588* | **`3,309.97`** (`#238 -> #588 sub`, **`55.17m`**) |
| **Tổng controller Task 2 (`#1..#587` CPU + `#588` ledger)** | **`588` / `587`** | **`2,983,709` adm / `2,978,497` ret** | **`24,105`** ret (`25,129` charged*) | **`3,698.96`** (`61.65m`) | **`6,548.27`** (`109.14m`) | **`7,631.38`** (`127.19m`: `#1 -> task_2 finish`) |

*\*`state.usage()` tính `charged_output_tokens = 25,129` vì giữ mức reserve `max_output_tokens = 1,024` cho request `#588` chưa có receipt CPU; thực tế trên GPU `#588` dùng `23` output tokens (tổng thực GPU `#1..#588` = `24,128`). Trên tổng `587` returned calls, đoạn lặp `#238..#587` chiếm **`61.03%` input tokens (`1,817,997 / 2,978,497`)** và **`46.02%` tổng thời gian transport**; riêng `#238..#588` kéo dài ~`55.2 phút`.*

### 7.2. Helper RPC (`embedding` + `reranker`) & GPU container startups

- Toàn bộ helper chạy **1 đợt bulk wave duy nhất (`waves_run0001`, `elapsed_seconds = 608.97s`)** nằm **sau Survey (`#50`) và trước Query 1 (`#51`)**, không phát sinh thêm RPC trong lúc lặp `#238..#588` (`search_corpus` ở `#51, #90, #162, #234` chỉ đọc kết quả đã materialize mất tổng `535.99 ms` CPU).
- **`embedding` (`Qwen/Qwen3-Embedding-4B`, L4):** `44` calls / `44` items / `3,471` input tokens (`padded_tokens=3471`) / `remote_elapsed_seconds = 2.36s` / `gpu_model_pool_seconds = 2.25s` / wall clock `[1796446429.21 .. 1796446750.90]` = `321.70s` (tổng cộng dồn `obs_s = 7,263.39s` do gọi song song trên 1 instance `17576c9f...`; `model_load_seconds = 9.89s` lặp lại trong metadata mỗi response, **không** nhân 44 lần).
- **`reranker` (`Qwen/Qwen3-Reranker-0.6B`, L4):** `22` calls / `1,559` docs / `485,028` `input_tokens` (`padded_input_tokens=698,840`, `reserved_pair_tokens=12,771,328` trong wave summary) / `inference_seconds = 33.20s` / wall clock `[1796446840.54 .. 1796447030.54]` = `190.00s` (cộng dồn `obs_s = 2,112.70s` do chạy song song; `load_seconds = 18.72s` ghi tĩnh trên response).
- **Controller GPU cold starts (`Qwen/Qwen3.8-27B-FP8`, L40S):** Ghi nhận đúng 2 mốc `startup_seconds`: `137.72s` trên `#1..#50` (`50` calls), rồi sau khoảng nghỉ `631s` của wave helper, container scale xuống và `#51` khởi động lại container mới với `startup_seconds = 163.39s`, giữ ấm từ `#51` đến `#588` (`538` calls).

### 7.3. Đối soát `#588`, chi phí chưa xác định (unknown usage) và trạng thái Ledger sau hủy

- **Đối soát `#588` qua `call_id = fc-01M92EXYKD16B00NGCMYBW5EF9`:** Hủy CPU **KHÔNG tự hủy child GPU call** đã submit lúc `1796452842.18`. Worker GPU đã xử lý xong (`status="SUCCESS"`, `input_tokens=5212`, `output_tokens=23`, `latency_seconds=4.196s`) và trả về `read_query_citation_context(r10 -> target-f602f070f51ddf14 [3678, 4798])` trước hoặc quanh thời điểm Task 2 kết thúc (`1796452860.90`), không tạo side-effect nào vào ledger vì kết quả không về tới CPU.
- **Các phần usage giữ trạng thái unknown / tách riêng:**
  - **Task 1 (`ta-01M924KMES6Q3FR2PV7EGBX00R`):** Chết vì `KeyboardInterrupt` lúc `1796442626.44` khi chưa có checkpoint/request nào (`0` controller calls); khoảng `2,603.07s` (`43.38m`) từ lúc Task 1 kết thúc đến khi `#1` của Task 2 được tạo (`1796445229.51`) gồm khởi tạo/restore Qdrant trước Task 2 — chi phí CPU Task 1 và phần setup đó **unknown** về USD thực tế.
  - **Đơn giá / hóa đơn Modal (USD)** của CPU + L40S + L4 không có trong artifact volume -> giữ nguyên trạng thái **unknown** (chỉ báo số đo vật lý tokens & giây).
- **Kiểm tra Ledger vs output thô `conclude_candidate`:** Toàn run có `30` lần model xuất `conclude_candidate`, trong đó **`2` lần thất bại ở `#215, #216` (`039558.txt`, `status="error"`)** và **`28` lần `accepted + executed`** khớp tuyệt đối `final_citation_edges` (`28` cạnh) trong checkpoint cuối `ordinal 2055`:
  - Query 1 (`c3eaa57c...`): `10` kết luận (`cites_other=7, unresolved=3`).
  - Query 2 (`4afb02a0...`): `9` kết luận (`cites_B=2` [`068793.txt`, `094029.txt`], `cites_other=3, unresolved=4`).
  - Query 3 (`9161aca7...`): `9` kết luận (`cites_other=5, unresolved=4`).
  - **Query 4 (`da8a70b2...` / `006222.txt`):** **`0` lần gọi `conclude_candidate`, `candidate_conclusions` rỗng hoàn toàn, `reviewed = null`**. Toàn bộ công sức `355` request ở Query 4 chưa ghi bất kỳ prediction hay quyết định nào vào ledger.

---

## 8. Đề xuất sửa tối thiểu đúng tầng & Kế hoạch kiểm chứng local/replay

### 8.1. Sửa tối thiểu đúng tầng (so sánh với việc chỉ đổi `warn -> stop`)

| Phương án | Cơ chế sửa | Điều gì được giải quyết | Hạn chế nếu làm riêng lẻ |
|---|---|---|---|
| *Baseline chỉ đổi `warn -> stop`* | Giữ nguyên code review/survey, chỉ đổi `loop_guard_mode` thành `"stop"` | Cắt được thiệt hại tối đa sau ~6 lượt (`#243`/`#244`), tiết kiệm ~344 lượt thừa | **Không sửa bug gốc:** Query 4 vẫn kẹt sau 3 chu kỳ, toàn bộ run bị dừng `status="semantic_context_cycle"` chưa xong Query 4 (`006222.txt` và 9 candidate còn lại mất trắng), không sửa việc mất đồng hiện diện chứng cứ hay lặp `read_candidate_identity`. |
| **Đề xuất đúng tầng (tối thiểu 4 điểm nhỏ, phối hợp)** | **1. Tầng Tool/View (`passage_review.py`):** Giữ cố định 2 pin nhỏ (hoặc luôn giữ `_intro` self-identity `[0, 900]` + `[237, 250]` + `[264, 279]` tối đa ~1 KB của candidate khi `extra_target` trỏ vào `query case`, đồng thời tách 1 slot `extra_query_target` riêng khỏi `extra_candidate_target`).<br>**2. Tầng Tool options (`passage_review.py:724-734`):** Bỏ điều kiện `if not identity_enabled` để `read_candidate_identity` luôn xét `delivered(engine, case, digest)` và gán `read_mode = 'new_content' \| 'revisit'`; ẩn hoặc gắn nhãn rõ `(ALREADY_DELIVERED - no new content)` khi span đã nằm hoàn toàn trong `delivered`.<br>**3. Tầng Survey (`query_gate` / `survey_slice`):** Khi một câu trong đoạn đã được screen (`#36`), khi trình bày câu kế tiếp (`#37`) của **cùng đoạn văn** phải kèm văn cảnh dẫn đầu đoạn (chế độ read-only pronoun/speaker context `[3940, 4178]`) hoặc chấm nguyên đoạn để không cắt đại từ `"She"`.<br>**4. Tầng Control (`live.py` + `prompt_profiles.py`):** Tách `PROGRESS_WARNING` riêng cho loop đọc (nói rõ: *zero new bytes across K turns; candidate identity & query context already delivered; finalize `unresolved`/`cites_other` or `return_to_candidates`, do NOT re-read `rX`*), và sau khi vượt `cycle_limit + margin` ở `mode='stop'` thì **ép chuyển bước / auto-park candidate thành `unresolved` hoặc tạm để `pending` (`return_to_candidates`)** thay vì abort chết cả run. | Giải quyết **căn nguyên**: model thấy cả `[0, 900]` và `[3940, 4256]` cùng lúc từ `#237`; không bị dụ bởi `read_candidate_identity` không nhãn `revisit`; giảm ngay tỷ lệ tạo `source_need` giả từ đại từ cụt; và có đường thoát an toàn ở tầng candidate thay vì sập toàn run khi vẫn gặp vòng lặp mới. | Cần unit/replay test kỹ để đảm bảo thêm `_intro` ~1 KB không vượt `max_payload_tokens = 8500` (`#237` đang ở `5,234` tokens, dư hơn `3,200` tokens headroom!). |

### 8.2. Kế hoạch kiểm chứng local / replay đề xuất (chưa chạy inference mới)

1. **Unit test co-occurrence & `delivered()` trong [test_passage_review.py](file:///g:/Git/coliee-case-retrieval/pipeline_v2/experiments/context_manager_v2/tests/test_passage_review.py):**
   - Test 1 (`dual_visibility`): Mở candidate `006222.txt`, gọi `read_query_citation_context(053591.txt [3678, 4798])`; kiểm tra payload kế tiếp **vẫn còn** `[0, 900]` self-identity trong `excerpts`, và ngược lại khi gọi `read_candidate_identity` hay đổi target không làm mất cặp so sánh cốt lõi; đồng thời chạy `_fit_review_payload` kiểm tra tổng tokens vẫn dưới `8500`.
   - Test 2 (`identity_read_mode`): Sau khi `[0, 900]` đã nằm trong `state.delivered`, xác nhận `read_candidate_identity` không còn xuất hiện như lựa chọn mới (hoặc phải có `read_mode="revisit"` nhất quán với `read_query_citation_context`).
2. **Unit test survey intra-paragraph context:**
   - Replay dữ liệu `053591.txt` đoạn `[11]` (`ord 36 -> ord 37`): kiểm tra sau khi chấm `[3940, 4178]`, câu `[4178, 4256]` vẫn giữ được ngữ cảnh chủ thể `"the officer"` thay vì tách trơ trọi `"She concluded..."` kèm đoạn `[25]` cách đó 6 KB.
3. **Offline state-replay test trên chuỗi `#235..#244` đã export:**
   - Dùng manifest/ledger đã export tại `cache/cm4-qwen38-gatefix-loop-20261205/restored/`, replay cục bộ bước chuẩn bị `#237` và `#238` qua `compile_view` mới để xác minh: (a) `[0, 900]` + `[3940, 4256]` đồng hiện diện trong `wire_excerpts`, (b) `requested_evidence` trên canonical context được `refresh()` đồng bộ đúng, (c) `LoopGuard` bật recovery message chuyên biệt khi `cycles >= 2` và cơ chế giới hạn ở cấp candidate không để lọt chu kỳ 351 turns.
4. **Hồi quy bộ test hiện có:** Chạy lại toàn bộ test context_manager_v2 bằng `.venv/Scripts/python.exe -m pytest pipeline_v2/experiments/context_manager_v2/tests/` trước khi chuẩn bị bất kỳ đợt chạy Modal mới nào.
