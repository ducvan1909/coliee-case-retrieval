# R2.7b — Reranker Input Builder, CPU/offline

**Builder nội dung được nghiệm thu offline với giới hạn asset; chưa đủ bằng chứng token fit hoặc chất lượng ranking.** Base `169ecc595f6477f6cd31195a1e4bb096776864d2`, branch `codex/retrieval-quality`, tài liệu main `8c1658e05afc89133a86c2ba2718faaa90ab6fcb`, đặc biệt contract6.1. Main đọc AGENTS/CM4_CURRENT/CASE_TERMINOLOGY, R2.5 architecture/audit/manifest và R2.6 B0; implementer viết module/adapter/CLI, tester độc lập viết tests và chạy replay khác path.

Chỉ thêm module CPU `pipeline_v2/experiments/context_manager_v2/reranker_input_builder.py`, gói review này và cập nhật CM4_CURRENT. **Không nối DualSearch, không sửa runtime hiện có, retrieval/fusion/pool/passages/document order, model/chunk/reranker/protocol/Top10/pins.** Không merge main/Review Quality. Không đọc hoặc dùng trực tiếp55mô tả do AG viết; không tạo context bằng model. Không rerank/retrieval/inference/deploy/prepare campaign.

## 1. Input thực và thời điểm dữ liệu có mặt

Trace source: `source_gate.query_text` (`source_gate.py:100`) dựng canonical proposition + hỗ trợ thuộc role đã duyệt. `engine.py` đoạn `search_cases_by_issue` giữ approved retrieval query/provenance riêng với `source_query_text`, anchor, supports và writer context. `cm4_modal_runtime/retrieval_policy.need_branches` chọn các nhánh; không coi `args.text` là mọi nhánh. `DualSearch.prepare/_prepare_branches` khóa canonical query/documents trước helper admission. Builder mới không tham gia đường này.

BASELINE lấy **actual `admission.payload.query`**, không tái tạo từ score/output hoặc lấy retrieval text thay thế. Adapter kiểm actual admission SHA/request ID, need/query-case ID, fingerprint preparation nội bộ và **external prepared binding đã audit trong R2.6 B0**, source bytes và ordered documents. External binding phát hiện cả đảo hit_refs khi hai documents trùng chữ; không chấp nhận chỉ rebind object đã sửa. Không sửa original prepared object/binding/fingerprint.

`audit_history.py` chỉ xuất locators/query-scope và helper mapping status từ host R2.5, dùng R2.6 RAW_CHANNEL_AUDIT/BASELINE_DIFF cho B0 preparations. Không xuất gold/verdict/scores vào adapter/builder, không đọc fusion-variant documents của R2.6. Builder chỉ nhận source query case, approved retrieval query, baseline query/hash, proposition/support rows được allowlist. Candidate documents nằm riêng trong adapter/CLI, không dùng để chọn context. Full query-case text ở host chỉ để hash/slice validation, không nối toàn body vào query model.

## 2. Quy tắc cố định

[DESIGN.md](DESIGN.md) chốt trước historical coverage; không chọn theo gold, verdict, rank/score, candidate text, cohort hoặc ngoại lệ ID.

| Variant | Quy tắc |
|---|---|
| BASELINE | Giữ nguyên admission query và SHA256 UTF-8; source-bound đối chiếu canonical `query_text`, legacy đối chiếu source anchor |
| PROPOSITION | Approved retrieval query, sau đó proposition nguyên văn nếu chưa chứa sau whitespace comparison |
| CONTEXT | PROPOSITION + tối đa2supports thuộc citation/group_member/context/legal_context, sắp source span/role/ref |
| ATTRIBUTION | CONTEXT + tối đa2supports attribution đã có căn cứ; không suy từ judge/date regex hoặc đoán speaker |

Adapter được phép lấy thêm context từ **pre-rerank `query_source_context.rows`** chỉ khi cùng query-case/hash, có writer provenance, whole row nằm hoàn toàn trong approved `a_paragraph.paragraph_span_bytes` và disjoint anchor. Chọn tối đa2nearest rows theo byte distance/tie source order; không scan body, không chọn theo nội dung hay candidate case. Đây là context theo scope cấu trúc, không bảo đảm semantic legal relevance. Không tự gán untyped row thành attribution hoặc phục hồi citation bị che.

Source row phải khớp source SHA, UTF-8 byte span/text, case và ref. Ref identity là `(case_id,source_hash,span,text)`; cùng evidence khác role hợp lệ, khác bytes cùng ref INVALID. Kiểm toàn bộ canonical support bindings trước PROPOSITION, kể cả ngoài context cap. Verified refs vẫn được giữ ở host khi text đã có và được dedup. BASELINE refs gồm proposition + canonical supports; legacy chỉ anchor. Không rewrite phủ định/ngôn ngữ/quotation hoặc tự chọn ngày trong nhiều ngày. Text mới chỉ ghép bằng newline. Không tạo experiment từ khác biệt whitespace.

CPU guards: query12000chars, tổng additions4000chars, không cắt text để ép fit. Đây **không phải** giới hạn token của model. Failure ở stage sau giữ variant trước đã dựng hợp lệ; lỗi canonical/source có thể làm các constructed variants INVALID/UNKNOWN trong khi actual BASELINE admission vẫn được ghi riêng nếu hash hợp lệ. Unknown/forbidden top-level builder schema bị từ chối toàn bộ; không echo metadata vào query. Thiếu evidence không được lấy baseline giả làm variant.

## 3. Inventory toàn86 và baseline equivalence

| Cohort độc lập | Search queries | Output rows | BASELINE READY | PROP READY/IDENTICAL | CONTEXT READY/IDENTICAL | ATTRIBUTION IDENTICAL |
|---|---:|---:|---:|---:|---:|---:|
| Production hoàn chỉnh | 51 | 204 | 51 | 50/1 | 23/28 | 51 |
| E1 paired | 21 | 84 | 21 | 21/0 | 17/4 | 21 |
| Partial006926 | 14 | 56 | 14 | 14/0 | 5/9 | 14 |

Không cộng các cohort chồng lấn thành tập query cases độc lập; partial không final FN/F1. **86/86 BASELINE queries byte-identical với admission;6354documents giữ đúng bytes/thứ tự/pool/passages/ref mapping.** Bảo toàn24duplicate-text document instances, không gộp chỉ vì cùng chữ. 73historical helper mappings EXACT,13UNKNOWN giữ nguyên; đối chiếu prepared documents không tự được dùng để nâng confidence mapping còn mơ hồ.

Tất cả86history là source-bound v5; **không có legacy record lịch sử**. Legacy được kiểm bằng fixture thực hiện đúng `DualSearch.prepare` (rerank query=anchor), không tuyên bố replay legacy production. Có6unique query-case source versions (E1 lặp query cases),117unique verified source/ref/span rows. Export có6original group_member support instances và67scoped context instances; không có explicit attribution support đủ điều kiện. Những con số này là source binding, không phải semantic source identity/gold annotations.

Final344rows: **216READY,128IDENTICAL,0UNKNOWN/INVALID về nội dung**. READY bao gồm86baseline rows, không phải216calls hoặc216thí nghiệm mới.

| Variant | Khác baseline sau whitespace comparison | Đầu vào mới so các variants trước | Mean added chars / max chars |
|---|---:|---:|---:|
| BASELINE | 0/86 | 0 | 0 /708 |
| PROPOSITION | 85/86 | 85 | +151.98 /919 |
| CONTEXT | 86/86 | 45 | +547.51 /2737 |
| ATTRIBUTION | 86/86 | **0** | +547.51 /2737 |

CONTEXT trùng PROPOSITION41/86; ATTRIBUTION trùng **CONTEXT86/86**, dù `identical_to` chỉ về variant đầu tiên tương đương. Không đếm ATTRIBUTION thành thí nghiệm độc lập hoặc tự thêm attribution để tạo khác biệt. [VARIANT_DIFF.csv](VARIANT_DIFF.csv) ghi cả raw query hashes/byte identity và whitespace comparison, source refs, char deltas và documents digest cho đủ344rows.

## 4. Token verification và runnability

Model `Qwen/Qwen3-Reranker-0.6B`, revision `e61197ed45024b0ed8a2d74b80b4d909f1255473`; cap **8192tokens/pair** từ protocol không đổi. Checker mô phỏng chính xác CPU tokenization worker: prefix → `<Instruct>: {INSTRUCTION}\n<Query>: {query}\n<Document>: {document}` → suffix, tất cả `add_special_tokens=False`. Không cắt query/documents, bỏ cặp quá dài, đổi tokenizer hoặc gọi model. Vượt cap chỉ rõ index/count, giữ nguyên các cặp khác và exit2.

Snapshot local đúng model/revision không có trên máy kiểm. **0/25416 pair slots được đo token,25416UNKNOWN** (6354×4variant rows, bao gồm duplicates — không là calls). `TOKEN_LIMITS.csv` giữ344compact rows với document_count/verified_pairs/unknown_pairs cho từng scope/variant; pair indices tương ứng ordered sidecar. Nếu có local asset, counts và over-limit indices được giữ trong JSONL, không thay passage để fit. Trường over_limit_pairs0 hiện tại nghĩa là **chưa quan sát do không đo**, không chứng minh không vượt cap. Không dùng chat/embedding tokenizer hoặc chars/4. READY nội dung không đồng nghĩa token READY hoặc được phép inference.

## 5. Tests, sai khác đã xử lý và tài nguyên

**32/32tests mới PASS.** Tester độc lập xác nhận suite builder/adapter/CLI/tokenizer và replay fresh path; baseline queries/ordered document digests/344scopes/mapping statuses đối chiếu đầy đủ. Tính xác định kiểm trên query/status và hash output; không chỉ đếm tổng. Output v3 SHA256 `d8be649be41b931243725597cebdb3e410e023fdb7730dcef393eb9a01ecd790` khớp giữa Main và tester.

Regression **85tests:84PASS,1ERROR** trong `RetrievalQueryContractTests.test_actual_tokenizer_short_batch_and_max_single_query_output_fit` vì thiếu `cache/tokenizers/qwen36_27b_fp8/tokenizer.json`. Đây là asset tokenizer chat của test cũ, **khác** pinned reranker tokenizer đang cần. Test/runtime cũ không sửa; không download, mock thay asset để biến thành PASS hoặc đổi ERROR thành skip. Các DualSearch/shortlist/source-gate cases còn lại PASS. Không chạy full-repo suite.

Draft full build v1 từng có4false INVALID ở2E1records: cùng ref/hash/span/text dưới hai role group_member/context bị so toàn dictionary. Đã sửa ref identity, giữ negative test cho khác bytes và thêm positive cross-role test. Draft files giữ local immutable; không sửa snapshot/run lịch sử, không đổi caps/quy tắc để làm đẹp coverage. Bảnv3 bổ sung đầy đủ canonical BASELINE host refs; query strings/statuses không đổi so v2. Không dùng outcome/rank mới để sửa quy tắc.

Final history export wall3.0009s/CPU3.0s; final builder wall0.8406s/CPU0.734375s. Draft builder v1 wall0.9341s/CPU0.859375s (có4INVALID); v2 wall0.8278s/CPU0.734375s; export draftv1 wall3.5366s/CPU2.875s. Regression kể cả ERROR wall4.6516s/CPU ghi trong receipt local. Đây là từng local run, không provider latency hoặc tổng phiên; tổng interactive/agent work UNKNOWN. Remote retrieval/rerank/inference/deploy requests mới0, pipeline tokens/cost mới0. Bốn historical retries thiếu usage vẫn UNKNOWN theo R2.5/R2.6, không tính thành tiết kiệm.

## 6. Bàn giao và lựa chọn tối đa một variant

[AG_HANDOFF.md](AG_HANDOFF.md) có CLI6.1, export history, schema/sidecar/checksums/exit codes và cách token-check CPU sau khi có đúng asset local. Fixture không nhãn và `--help` dùng được không credential/network. JSONL lớn/history/source text/sidecars giữ local trong RESULTS/ignore, không commit corpus hoặc model assets. Input/output và report/sidecar collisions, duplicate JSON keys/scope đều bị từ chối, không ghi đè.

**Chỉ đề xuất PROPOSITION làm input variant chính cho một bước đo được giao riêng sau này**:85/86inputs mới, source bindings đủ và kích thước text tăng ít hơn CONTEXT. Đây không chứng minh ít token hơn hoặc tốt hơn về rank/Recall@10/F1/cost. CONTEXT là optional diagnostic đã dựng, chưa chọn làm variant chính; ATTRIBUTION không có experiment độc lập trên lịch sử này. Không suy ranking/verdict/F1 mới, không promote runtime, không chạy scorer để tìm variant thắng.

MEASURED=historical/source bytes; REPLAYED=baseline query/doc matching; READY/IDENTICAL/UNKNOWN/INVALID là content state; token readiness tách riêng. Fixture fake tokenizer chỉ kiểm thuật toán/template, không là token measurement của6354passages. Module mới chưa được nối runtime. **Dừng sau R2.7b Input Builder.**
