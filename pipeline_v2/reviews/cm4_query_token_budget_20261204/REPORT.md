# Query token budget và sửa prompt — 04/12/2026

Triển khai yêu cầu sau audit prompt: retrieval_query cùng token cap với source query; sửa permit navigation/partial scope và nested quotation scope. Context bổ sung giữ nguyên, kết quả là diagnostic các biến thể, **không phải đối chứng tách tác động**. Codex chưa deploy/inference bản này. Gói hiện hành và kiểm seal ở [READY](READY.json).

Campaign mới `cache/cm4-completion/6aaa3b5febb793a406b0bbb5.json`, cùng bundle `ea28fe3a43c24dc8d0895d52` cho diagnostic và fresh. Packages `7b318672ed10f70aee3c0bb2-17921fefbacb` và `aaaa19f21739d97f77e3511c-0e894fff2ea9`. Dùng lệnh cuối báo cáo để kiểm pins trước chạy.

## Thay đổi

| Phần | Hiện hành |
|---|---|
| retrieval_query | Bỏ maxLength240 ký tự. Host dùng cùng embedding_query_budget/render_query/tokenizer/profile với source, cap448 gồm instruction và special tokens. Không truncate. |
| Single/batch/group/choose | Schema query dùng chung minLength/pattern; non-search/final reasons vẫn có giới hạn riêng như trước. |
| Permit prompt | resume_source_survey trước sửa/group → đóng revision mới → tìm kiếm. Giữ partial/unresolved, không có blanket ban hoàn tất khi còn unresolved; chỉ finish qua action được offered. |
| Query prompt | Giữ đúng nguồn đang tìm trong quotation lồng; tên bên trong không tự xác định nguồn bên ngoài. Nguyên văn được chấp nhận nếu là query hữu ích. |
| Output budget | Controller1024 giữ. Query448 là trần, không phải mục tiêu độ dài. Prompt dùng ít batch items hơn khi query dài; giữ recovery hiện có và không lấy truncated JSON làm quyết định. |
| Diagnostic | Giữ context đầy đủ và attribution thủ công hiện tại. Ghi supplemented_variants_not_controlled và causal_attribution_allowed=False; report dùng variant_differences, không quy kết riêng prompt/attribution/context. |

Contract source-bound-v4, policy retrieval_query_plus_attributed_source_v2, fresh runtime/spec/launch v5. Source/model/index/pool50/top10/output caps và final identity decisions giữ. Query/support provenance, purpose/cache namespace và both-branch token fit được kiểm trước provider. Old query240/sealed packages giữ nguyên; không dùng lệnh/gói cũ cho code mới.

## Bằng chứng local

- Actual embedding tokenizer: `word ` ×415 là2075ký tự nhưng448 rendered tokens, được nhận. ×416 là449 rendered tokens, bị chặn hoặc giữ unresolved, không cắt text. Unicode cũng kiểm để tránh nhầm ký tự với token.
- Controller tokenizer fixture: một query gần cap448 với4supports tạo JSON627tokens, fit1024; ba query dài là1853tokens, không fit. Đây là lý do cần ít items khi query dài. Không khẳng định mọi response hợp schema đều luôn fit1024.
- Independent review:20/20newcontract/wavetestsPASS; actual Engine/InputPolicy/catalog/citation/pinnedtokenizer chấp nhận query448, frozen permit1495tokens khớp; schema không cho immediate group/revise trong retrieval và prompt đã hướng dẫn resume đúng. Legacy prompt/schema fingerprint3/3 giữ.
- Supplement generator independent boundary: query448 accepted,449 reject và giữ usage; không retry. Chưa có P1/P2 xác nhận trong core/prompt/token-cap scope đã kiểm. Package/final gates do Main nghiệm thu.
- Bộ kiểm cuối **183 tests:182PASS/1Windows symlink skip**,168,552giây,0failure/error; [tests.log](tests.log), [tests.json](tests.json), [validation.json](validation.json). Provider bị chặn trong local tests; schema/token/provenance PASS chưa chứng minh semantic/retrieval quality hoặc deployed xgrammar.
- Lượt đầu có1code-pinerror vì evaluator đang được hoàn thiện trong lúc test; một lượt tiếp theo bị ngắt do tên module ở command. Hai log giữ tại tests-initial.log/tests-interrupted.log. Sau freeze, runner kiểm tên module trước và bộ cuối phía trên đã PASS; không có provider call ở các lượt lỗi/gián đoạn này.

## Phép đo và chạy AG

Giữ bốn biến thể diagnostic tham chiếu reason cũ/query mới với source cũ/source có attribution, nhưng context mới đã bổ sung nên **không gọi đây là controlled ablation hoặc phép đo tác động riêng**. Query mới vẫn có generation receipt riêng; attribution thủ công vẫn ghi nhãn, không coi là lựa chọn của model run cũ. Sau diagnostic là fresh integrated run để đo final selected/TP/FP/FN và usage.

Scopes không tăng: diagnostic controller4/embedding16/reranker8; fresh controller1109/embedding46/reranker24; controller8500input/1024output. Token caps embedding522720 và reranker149684224 reserved giữ theo scope trước. RUN/grant purpose mới; không clear/reset owner/grant/unknown cũ. Chưa remote preflight; AG kiểm trước chạy.

Tại root `G:\Git\coliee-case-retrieval`:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_query_token_budget_20261204.run_ag
```

Thêm `--dry-run` chỉ in steps, không RPC/process. Lệnh thật preflight → deploy CPU1lần → diagnostic bổ sung/evaluate → fresh/evaluate cùng bundle. Không deploy lại Qwen/embedding/reranker. Saved call chỉ collect; unknown admission không resend. Dùng gói mới ở READY, không campaign e89c… hoặc f888… cũ.

Không có kết quả inference mới trong báo cáo này. F1, chất lượng query và chi phí thực của run mới còn chờ AG.
