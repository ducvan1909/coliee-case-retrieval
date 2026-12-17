# Q2.3a · Variant và format contract

Tất cả là thí nghiệm **PROVISIONAL**, chưa phê duyệt field hoặc format cho production. Không tự serialize host dataclass; `model_object` dựng object mới từ `ModelProfile/ModelField/ModelValue` với allowlist. Quyền kết luận, coverage, receipt, Source Gate và citation semantics không đổi.

| Variant đầy đủ | Eligibility | Selection và uncertainty |
|---|---|---|
| PROFILE_NONE | Không tạo compact object | Payload/provider body baseline giữ nguyên |
| PROFILE_EXPLICIT | Chỉ P0 trong policy và không unchecked; mọi value của field phải explicit | Không bỏ inferred/suppressed opposition để ngụy tạo certainty: loại cả field đó. Giữ mọi value của conflict explicit |
| PROFILE_UNCERTAINTY | Như trên, cho inferred/suppressed có nguồn hợp lệ trong field được hỗ trợ | Giữ uncertainty và conflict. Không suy giá trị, mở rộng tên hay khôi phục phần bị che |
| PROFILE_SELECTIVE | Eligibility độc lập với danh sách field liên quan | Chọn **nguyên field**, không lọc value theo giả thuyết. Thiếu signals → eligibility explicit an toàn. Trong adapter, chỉ bỏ field fully shown với đúng source/request/revision/version/full source-line proof; inferred/suppressed vẫn giữ |

Policy `Q2.3a-PROVISIONAL-v1`: bảy P0 là ứng viên thí nghiệm, không có field nào được tự nâng thành checked hoặc production-approved. Cho phép thử policy hẹp qua `allowed_fields`; P1/field lạ không được đi qua. Hiện không dùng kết quả đánh giá độc lập mới của AG. Đặc biệt case_name còn hạn chế từ Q2.2b; explicit nói về quan sát nguồn, không phải identity đúng đã xác minh.

Mỗi value tối đa 256 ký tự, mỗi DTO compact JSON tối đa 2.048 ký tự. Vượt giới hạn loại toàn profile, không cắt evidence/value hoặc bỏ một phía conflict. Khi có ngày đầy đủ trong projection thì bỏ năm dẫn xuất; dedup exact `(value,certainty)`. Chưa gộp alias/person/case identity bằng CPU. Không đưa raw evidence dài, raw refs, ID mappings hoặc source metadata. Không gửi case ID mới; role query case/current candidate case xác định từ context đã kiểm. Candidate thay đổi thì phải ràng buộc lại.

## Bốn format đo offline

| Nhãn | Cách biểu diễn | Rủi ro và phạm vi |
|---|---|---|
| COMPACT_JSON | Allowlisted object với field/value/certainty/conflict | Nhiều key nên có overhead; uncertainty có cấu trúc |
| LABELLED_TEXT | Nhãn field và giá trị, `(inferred)`/`(suppressed)`/`(conflicting)` khi có | Dễ đọc; parser phía model không phải schema cứng |
| SINGLE_LINE | Cùng nhãn/qualifier trên một dòng | Gọn hơn trong một số mẫu, nhưng nhiều value/conflict dễ khó đọc |
| SHARED_QUERY_CONTEXT | Một query case context và current candidate case identity riêng trong request | Hiện active-candidate-only nên object bằng COMPACT_JSON; **không giả lập tiết kiệm multi-candidate hoặc chia query qua nhiều request** |

Adapter chỉ thử compact JSON/shared representation. Labelled/summary là renderer và benchmark offline, chưa tích hợp engine/provider path production. Có notice quan sát/uncertainty/không authority; benchmark tính notice vào section tokens. Format ít token nhất không được coi là utility hoặc chất lượng tốt nhất. `RENDER_EXAMPLES.json` là ví dụ synthetic, không hardcode vào runtime.

Short refs không được phát hành trong prototype này: overhead 0, không có khẳng định resolve/delivery/receipt cho profile. Thêm short ref ở Q2.3b cần request/revision/source/visibility validation và phân biệt hint cần mở với evidence đã delivery; không dùng internal host ref dài thay thế.

## API offline

`SourceBinding(case_id, source_role, source_version, source_hash)` và Host Case Profile chỉ ở host. `project_profile(host, raw, binding, variant, policy, selection)` trả `Projection(dto,reason)`; reason không vào model. `SelectionContext(relevant_fields)` chỉ nhận tên field, không gold/verdict/expected candidate hoặc giá trị matching.

`fit_prepared` kiểm payload/spec bằng verifier thật, thêm section vào bản sao wire đã fit, gọi InputPolicy/fitter/formatter hiện hành. Bỏ section mới phải khôi phục chính xác baseline payload; instructions/schema/envelope phải giữ nguyên. Sau fit phải kiểm lại binding/projection. Hỏng bất kỳ bước nào thì trả NONE với baseline body, không sửa engine hoặc historical manifest. Nếu ngay baseline frozen spec không tương thích thì báo UNKNOWN/exception, không dựng baseline giả.

`offline_prepare` chỉ gọi `prepare(admit=False)` trên fixture engine. Các helper trong `fixture_adapter.py` có NoNetwork guard; synthetic modern proof được ghi rõ **không phải receipt hoặc campaign**. Không dùng helper với run thật.
