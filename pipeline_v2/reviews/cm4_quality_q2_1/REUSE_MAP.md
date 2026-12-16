# Q2.1 · Khả năng có sẵn và phần bổ sung

Đối chiếu source tại Q1 `56c0d8e`, trước khi triển khai index mới. Đây là bảng thiết kế CPU, không phải lời xác nhận evidence đã được model nhận.

| Thành phần | Có thể tái sử dụng | Giới hạn và phần Q2.1 bổ sung |
|---|---|---|
| `pipeline_v2.source.core.digest` / `Utf8Map` | SHA-256 toàn raw bytes; strict UTF-8; map char/byte từ chối cắt codepoint; giữ BOM/CRLF | Bind thêm source version và ID ổn định của index; không đổi quy ước store |
| `source.core.parse_source` | Full-byte partition gồm whitespace/unnumbered/heading/paragraph, paragraph markers cùng source span, marker trùng số; kiểm partition | Adapter giữ cấu trúc, không xuất metadata identity hoặc verdict. Cần lớp signal bất biến có provenance/method/confidence riêng |
| `source_boundaries.BoundaryIndex` | Sentence/word/clause byte boundaries, reporter abbreviation protection, literal quote lead-in | Sentence boundary chỉ heuristic; toàn nguồn cần phần dư/whitespace trong partition, không bỏ bytes theo segment_spans |
| `citation_navigation.paragraphs` / `nearby_context` | Literal bracket-marker blocks và occurrence trùng; neighborhood không quyết định ngữ nghĩa | Không phủ preamble trước marker; marker-only regexp hẹp hơn parser. Q2.1 tra whole-source không phụ thuộc menu hoặc Survey domain |
| `compact_survey.source_repr.prepare_source` | Source-bound sentence units, interval helpers, roundtrip/hash | Chỉ existing_domain và nav paragraphs; không thể dùng làm whole-source index, không thay writer snapshot |
| `EvidenceStore.verify` / `window` | Hash source, byte slice, ref/provenance verification và UTF-8 continuation | Model delivery/lifecycle thuộc store/receipt/tool; index không thay thế và không tự cấp quyền evidence |
| Audit prototype whole_case_source_index | Tham khảo loại vùng/cue và failure modes; annotation chỉ đánh giá offline | Không import/copy prototype vào runtime; prototype bỏ whitespace, có metadata/profile và dependency selection ngoài Q2.1 |

Phần mới chỉ là module CPU độc lập và test. Không production cache, không tích hợp engine/prompt/tool/schema; không sửa parser dùng chung hoặc artifact của nhánh Retrieval Quality/AG.
