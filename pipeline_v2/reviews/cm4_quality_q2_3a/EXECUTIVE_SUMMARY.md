# Q2.3a · Tóm tắt nghiệm thu

Prototype offline hoàn tất trên `codex/review-quality`, base `a89a952`. Không sửa production hoặc extractor Q2.2b; không merge main/retrieval-quality, không đọc bộ AG độc lập mới, không inference/deploy/campaign.

- Bốn variants NONE/EXPLICIT/UNCERTAINTY/SELECTIVE, allowlisted DTO mới; eligibility PROVISIONAL tách selection. Bảo toàn conflict/uncertainty, giới hạn kích thước và request/source-bound visibility.
- Adapter append sau baseline fit; thay evidence/menu/instructions/schema, vượt budget hoặc sai binding thì bỏ profile. Không có receipt, coverage, Source Gate, relation/verdict hoặc request mới.
- Tester độc lập: **26/26 prototype + 93/93 regression PASS**, không skip. Sentinel thật trên host/field/value/nested metadata được quét toàn serialized surfaces; literal source sentinel vẫn giữ nguyên. Cắt excerpt hoặc đổi host sau fit đều phục hồi exact baseline body.
- **704/704 frozen messages đo token được**, giữ 3 lỗi và 3 retry/usage unknown. Có 428 attempts đủ một raw source binding; 276 không đủ nguồn để thử hint.
- **704 strict adapter replay UNKNOWN** vì `transport_fingerprint` không tương thích và thiếu modern visibility. Không rewrite frozen spec/pins để ép chạy; local counterfactual token không phải Engine replay.
- Explicit tổng input delta trên 704 attempts: JSON **+45.186**, labelled **+26.452**, single-line **+25.365**. Uncertainty JSON **+60.616**. Đây là bổ sung context, không phải savings so NONE. Historical selective hiện chỉ safe explicit fallback.
- 8 utility fixtures: 19/20 field opportunities hiện được; date còn thiếu là hearing-only candidate. Giữ neutral-citation conflict và court counterevidence. Không có Review precision/F1 hoặc model verdict mới.
- Fit+provider local fixture wall p50 NONE/explicit/uncertainty/selective khoảng **2,13/11,08/11,90/4,15 ms**; peak Python khoảng **44/98/95/44 KB**. Không phải provider latency; selective fixture fully seen nên section rỗng.

Giới hạn: chưa field approval/independent model quality, chưa multi-candidate context hoặc short refs, chưa đo RSS/native tokenizer allocations. Frozen transport compatibility là blocker ngoài scope của full historical replay. [REPORT.md](REPORT.md) có dữ liệu và lệnh tái hiện; [đề xuất Q2.3b](Q2_3B_INTEGRATION_PROPOSAL.md) chỉ là tài liệu, chưa triển khai. **Dừng Q2.3a.**
