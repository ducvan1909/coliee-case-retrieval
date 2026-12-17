# Q2.3a · Model view audit trước benchmark

Base `a89a952fb66a2045fb3dcb345a3c6030d338efaa`, branch `codex/review-quality`. Authorization mới từ tệp yêu cầu người dùng: **OFFLINE PROTOTYPE ONLY**. Tài liệu main vẫn ghi Q2.3 chưa giao; authorization mới chỉ mở prototype trong thư mục review này. Không thay extractor Q2.2b hoặc production. Không đọc bộ reference/kết quả độc lập mới của AG.

## Đường hiện hành được đọc

| Điểm | Symbol/code thật | Quan sát và giới hạn |
|---|---|---|
| Host identity | `case_identity_profile.build_profile/validate_profile/resolve_ref`, `whole_case_source_index.build_index` | Case Profile chưa là consumer runtime; raw/span/hash/version/ref là chứng cứ host, P0 partial/P1 unchecked. Không serialize dataclass host vào model |
| Model projection | `model_view.project/_project_v2/_compact` | Excerpts nguyên văn kèm ref/case locator/span/structure; có source labels, source needs, query source context/regions và candidate navigation. Alias tool handles và một số trường host bị loại theo contract cũ. Đây là bản projection hiện hữu, không phải compact identity allowlist mới |
| Lặp identity | `model_view.deduplicate_candidate_text/expand_candidate_text` | M2b.1 gom candidate excerpt text trùng/overlap thành shared text blocks có kiểm source/version/hash/span. Source header có thể lặp trong text thực. Không được xóa metadata lịch sử của shared blocks hoặc coi profile thay cho text |
| Fit Review | `Engine._pack_payload/_fit_review_payload/_fit_review_evidence_payload` | Project → pack → InputPolicy; safe menu trước, thử expanded menu theo proof literal sau fit. Mất grants hoặc quá cap thì giữ safe menu. Candidate dedup chỉ giữ nếu expand trở về chính xác wire ban đầu |
| Instructions | `prompt_profiles.phase_for/InputPolicy.prepare` | Catalog/instructions/schema/recovery supplement thuộc frozen spec. Q1 giữ candidate_evidence khi pending gate chưa đủ. Profile không tạo tool conclude, không chọn prompt phase mới |
| Authority | `action_contract.visibility`, receipt checks; `query_review.conclude` | Proof revision là `context.revision`; request/hash/schema/visible refs phải khớp. Pending/read_next/unresolved vẫn có gate. Năm identity hoặc citation giống nhau không làm thỏa evidence hoặc tạo verdict |
| Recovery | `generation_recovery.evidence_binding/feedback`, `Engine.prepare/execute_pending` | Binding fingerprint gồm coverage/excerpts/aliases/schema/dispatch. Frozen requests thuộc lịch sử không được sửa để thêm profile. Retry/recovery/continuation prototype chỉ là bản sao mới để đo, không resume hoặc nhận receipt |
| Tokenizer | `ModalQwenTransport._count_prompt/freeze_request/verify_frozen_request` | Qwen tokenizer + HF chat template local thật. Chat template chứa user message/instructions/payload; output cap cũng kiểm. Không gọi remote factory |
| Provider serialization | `OpenRouterQwenTransport._request_body` | Body chứa messages, schema response_format và envelope. Formatter là hàm local; prototype không gọi send/send_frozen/_send/session.post. Schema external grammar không tự cộng thành input prompt tokens; nếu đo standalone schema tokens phải tách rõ |

## Kiểm fixture actual Engine trước thiết kế

Đã gọi `opened_pending` với mock tools và `Engine.prepare(admit=False)` cùng real InputPolicy trong fixture Q1; không có provider call. Manifest thật có `request_id/context/schema/source_revision/wire_aliases/excerpts/cm_prompt_spec/review_evidence_visibility`. Canonical excerpt row có `case_id/source_hash/span_bytes/text/text_sha256/ref`; wire row có alias/ref/span/text/source_label. Proof có source-role binding, revision, request_id, payload/schema hashes. Chỉ literal còn hiện trong wire mới là visibility; canonical row hoặc profile không đủ.

Fixture cũ dùng source IDs compatibility không phải sáu chữ số; profile API Q2.2b yêu cầu sáu chữ số. Không sửa production để làm fixture chạy. Positive prototype dùng source độc lập đúng contract; actual Engine fixture vẫn kiểm baseline/fitting/lifecycle và fallback khi không đủ binding.

## Điểm chèn prototype và điều kiện bảo toàn

Chèn vào **bản sao payload đã fit**, sau `Engine.prepare(admit=False)`. Dựng DTO mới bằng allowlist, gọi lại InputPolicy/frozen verification/provider formatter hiện hành. Sau bỏ section mới, toàn bộ baseline payload phải bằng nguyên bản; schema, instructions, output cap và provider envelope giữ nguyên. Nếu bất kỳ evidence/menu/context bị cắt hoặc không xác minh lại được, trả `PROFILE_NONE` với baseline serialized body nguyên vẹn. Đây là thí nghiệm append-only; chưa phải engine integration, không có quyền admission.

Selector chỉ chọn nguyên field theo need hiện hành; không lọc value vì khớp giả thuyết. Conflicting evidence cần giữ cả hai phía. Bỏ field đã thấy chỉ khi source/role/request/revision/raw span và final wire đều xác minh được, bao gồm mọi giá trị đối nghịch. Query case biểu diễn một lần trong request, candidate case hiện hành riêng; prototype chưa hỗ trợ multi-candidate insertion.

Nếu thêm trước fit, profile có thể làm giảm cửa sổ evidence hoặc đổi menu; cách đó bị loại khỏi prototype. Thêm sau fit vẫn tăng token và có thể quá cap; profile phải bị loại trước. Chưa có cơ sở nói token savings hoặc giảm số request: số inference mới được phép là 0.

## Lịch sử 704 attempts: tình trạng đầu vào, chưa phải kết luận quality

Locator từ `cm4_quality_q1/ROUTING.csv`: E1_053591 538 attempts + E1_024310 166 = **704**. Kiểm filesystem có đủ **704 attempt.json và 704 original manifests**. Giữ mọi error/retry trong accounting. Không lấy campaign khác hoặc đọc tập AG mới.

Tokenizer hiện hành đọc từ config `controller-qwen38-openrouter.json`; asset local có đủ, SHA tokenizer `0997f410c57a1f4e53b09e4be8f4a172d90edd9564368fb0847030937229b9f3`, chat template `af16f654968d47d09a6c604e00370b12dbc21f76456f59c9e98b82e84d9f6375`. Không tải asset mới hoặc đổi model/pins.

Manifest lịch sử trước M2a có source revision, canonical excerpt hashes, request/context/payload binding nhưng **không có modern review_evidence_visibility**. Một request mẫu đã kiểm literal payload SHA và frozen instructions; chưa suy tất cả 704 đủ binding từ mẫu đó. Runner phải kiểm từng attempt và ghi UNKNOWN/reason khi thiếu hash/raw/version/proof. Strict adapter không được tự dựng modern proof cho lịch sử: giữ NONE nếu thiếu. Có thể đo riêng append-only counterfactual token cost trên nguồn có binding xác minh được, ghi rõ không phải replay toàn Engine sau Q2.2b. Không sửa/seal/migrate lịch sử.

## Phạm vi leakage

Sentinel được cài vào các trường host identity và trường lạ/lồng, rồi kiểm delta mới ở toàn prompt/instructions/model view/tools/observations/feedback/retry/recovery/continuation/provider body. Không nhầm literal sentinel thực sự có trong nguyên văn án với host metadata bị lộ. Không xóa source bytes hoặc metadata contract legacy để làm test pass. Baseline có thể chứa những metadata được contract cũ yêu cầu (đặc biệt M2b.1); prototype phải chứng minh không thêm host identity metadata mới, không tuyên bố đã sanitize toàn bộ runtime cũ.

Nghiệm thu cuối, số UNKNOWN, kết quả leakage/utility/benchmark và file đề xuất Q2.3b được ghi sau khi code/test cuối đã kiểm. Audit này không phê duyệt bất kỳ field hoặc format nào cho production.

## Kết quả kiểm toàn bộ lịch sử

Đã kiểm **704/704 literal payload/instructions/schema và local token counts** khớp frozen input-token spec, giữ 701 logical requests, 3 attempts lỗi và 3 retry. Có 147 profile source/role cache entries; 428 attempts có ít nhất một nguồn raw/hash binding để thử hint, 276 không đủ nguồn bound và giữ phần hint trống. Không gán UNKNOWN source availability thành model utility pass.

Khi thử verifier frozen bằng transport hiện hành, **704 attempts không tương thích ở đúng `transport_fingerprint`**. Các field token/payload/schema/instructions của mẫu chẩn đoán khớp, nhưng không sửa fingerprint để vượt kiểm. `EVIDENCE_PRESERVATION.csv` ghi UNKNOWN cho các phép thử strict adapter; không gọi đó là 704 lần fitting/evidence-preservation thành công. Token benchmark tách riêng là append-only counterfactual trên frozen messages, không dùng transport hoặc campaign cũ để resume.

Source labels, raw identity headings trong excerpts/structure và IDs ở `query_id`/`m6.cm_context.candidate_id` vẫn là những nguồn model nhận hiện hành. Prototype không thêm case ID nếu role/context đã xác định nguồn, không xóa ID/span/hash contract legacy. Lặp literal identity chỉ được đo bằng proxy trong source-bound physical excerpts/shared blocks; không phải bằng chứng mọi occurrence nói về chính án hoặc có thể cắt khỏi evidence.

Review prototype đã yêu cầu siết hai điểm trước nghiệm thu: (1) toàn bộ variants phải kiểm proof đúng request/revision/payload/schema/current candidate, cả trước và sau fit; (2) fully-seen field cần nguyên source line với cue/label và version, không chỉ substring value. Inferred/suppressed vẫn giữ vì raw value không tự biểu diễn qualification. Các ca tái hiện và test độc lập nằm trong `test_prototype.py`; không thay production guards.
