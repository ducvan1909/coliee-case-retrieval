# Max điểm và hợp thứ hạng theo nhu cầu — 25/11/2026

Đã chạy offline từ đủ 116 checkpoint của run reason-dual trên `021095.txt`, không retrieval/rerank/generation mới. Gold đã lộ từ trước: đây là discovery diagnostic, không phải kiểm định mù hoặc kết quả holdout. Không thay policy sau khi xem bảng dưới.

## Kết quả cùng tổng K

Xếp toàn bộ án có passage đã rerank, **không chỉ hợp top 5 từng permit**. Trong từng nhu cầu, điểm án là max passage. MAX lấy max toàn cục. Need-RRF cộng `1/(60+rank)` theo 57 nhóm nhu cầu đã khử trùng cơ học. Rank bằng nhau nhận cùng competition rank; tie cuối theo case ID tăng dần.

| Đường | Tổng hợp | K | Gold đúng / 5 | Precision | Recall | F1 | TP min–max tại biên hòa |
|---|---|---:|---:|---:|---:|---:|---:|
| single | global_max | 5 | 0/5 | 0.00% | 0.00% | 0.00% | 0–0 |
| single | global_max | 10 | 0/5 | 0.00% | 0.00% | 0.00% | 0–0 |
| single | global_max | 20 | 0/5 | 0.00% | 0.00% | 0.00% | 0–1 |
| single | need_rrf | 5 | 1/5 | 20.00% | 20.00% | 20.00% | 1–1 |
| single | need_rrf | 10 | 1/5 | 10.00% | 20.00% | 13.33% | 1–1 |
| single | need_rrf | 20 | 1/5 | 5.00% | 20.00% | 8.00% | 1–1 |
| dual | global_max | 5 | 1/5 | 20.00% | 20.00% | 20.00% | 0–1 |
| dual | global_max | 10 | 1/5 | 10.00% | 20.00% | 13.33% | 1–1 |
| dual | global_max | 20 | 1/5 | 5.00% | 20.00% | 8.00% | 1–1 |
| dual | need_rrf | 5 | 1/5 | 20.00% | 20.00% | 20.00% | 1–1 |
| dual | need_rrf | 10 | 1/5 | 10.00% | 20.00% | 13.33% | 1–1 |
| dual | need_rrf | 20 | 1/5 | 5.00% | 20.00% | 8.00% | 1–1 |

RRF giúp single từ 0 lên 1 gold ở các mức K, và đưa `011064.txt` từ vị trí 62 lên 2. Với dual, nó đưa gold này từ vị trí 5 lên 1 nhưng **không tăng số gold trong top 5/10/20**. Top 5 MAX dual có thể là 0 hoặc 1 gold tùy phá hòa (năm án cùng điểm tranh một slot); RRF dual không hòa điểm ở biên top 5, nên 1 gold tại đó không phụ thuộc tie-break.

Các gold khác không được cứu trong top 20. Không tăng K tới đúng vị trí gold hoặc dò hằng số RRF theo nhãn của án này.

## Vị trí toàn cục của 5 gold

Vị trí dưới đây là ordinal position sau tie-break đã khóa, không phải competition rank khi có hòa.

| Gold | Single MAX | Single RRF | Dual MAX | Dual RRF |
|---|---:|---:|---:|---:|
| 011064.txt | 62 | 2 | 5 | 1 |
| 028933.txt | 58 | 431 | 117 | 218 |
| 070847.txt | 490 | 479 | 350 | 322 |
| 073900.txt | 21 | 45 | 42 | 99 |
| 087624.txt | 91 | 41 | 97 | 24 |

## Top 5 từ hợp thứ hạng

| Đường | Án | Điểm RRF | Số nhóm có đóng góp | Trong gold |
|---|---|---:|---:|---|
| single | 064690.txt | 0.268986 | 23 | Không |
| single | 011064.txt | 0.254977 | 19 | Có |
| single | 050502.txt | 0.236657 | 18 | Không |
| single | 001976.txt | 0.230423 | 19 | Không |
| single | 067386.txt | 0.228305 | 17 | Không |
| dual | 011064.txt | 0.467539 | 33 | Có |
| dual | 012856.txt | 0.397939 | 30 | Không |
| dual | 064690.txt | 0.300884 | 24 | Không |
| dual | 038540.txt | 0.295805 | 20 | Không |
| dual | 067386.txt | 0.293682 | 22 | Không |

Dual RRF đưa `012856.txt` ngoài gold lên vị trí 2 do nhận đóng góp từ 30 nhóm. `011064.txt` nhận 33 nhóm và đứng đầu. Nhiều phiếu có thể phản ánh một án lặp lại nhiều quy tắc liên quan, chưa chứng minh A viện dẫn chính án đó.

## Audit nguyên văn các false positive đứng đầu

Chọn cố định false positive cao nhất cho từng mode/method trước khi đọc raw; bốn kết quả tương ứng ba B duy nhất. [Evidence đầy đủ](false_positive_audit.json) lưu A primary, context, reason, locked query, B passage/context/opening, full source SHA256, text SHA256 và byte offsets. Đây là audit thủ công trên nguồn, không phải nhãn gold mới.

### 012856.txt

A primary `[9172, 9418]`; B hit `[18129, 18597]` (line 81); B source SHA256 `c3b9d2ad35a47c32afc5a291b866e491f4155a7fb16faf0d1353348deb528d9e`.

Nguyên B hit: [12] Rule 312 of the Federal Courts Rules, SOR/98-106 gives the Court a discretionary power to allow parties to file supplementary evidence.  <FRAGMENT_SUPPRESSED>  [2002] F.C.J. No. 1112 (F.C.A.) (QL), Justice John M. Evans wrote that applications for judicial review were summary proceedings that should be determined without undue delay, and that the discretion of the Court to permit the filing of additional material should be exercised with great circumspection.

B header identifies Federal Court, Teitelbaum J, August 17, 2006. In outer [22], B agrees with Justice Beaudry and reproduces numbered material whose [12] cites Justice John M. Evans, [2002] F.C.J. No. 1112 (F.C.A.). A [21] asks for a Federal Court of Appeal source. The strongest hit is nested authority text, while B own header identifies a different court/judge. This is concrete quotation/source-identity confusion for the inspected need, not a whole-A absence proof.

### 060567.txt

A primary `[7829, 7999]`; B hit `[3785, 4181]` (line 41); B source SHA256 `4a334ec5ee9b1c7735122fd49cf902c80ecbb01ca85fbd49377134fc45b6a622`.

Nguyên B hit: [9]

Discretionary orders of prothonotaries ought not to be disturbed on appeal unless they are wrong, in the sense that the exercise of the discretion was based upon a wrong principle or misapprehension of the facts, or they raised questions vital to the final issue of the matter, in which case the reviewing judge ought to exercise his discretion de novo. (

 <FRAGMENT_SUPPRESSED>  (F.C.A.)).

Winning B [9] states the same rule and ends with a masked (F.C.A.) citation. B opening describes Blanchard J reviewing a motion about the Mattel opponent name. The passage itself cites an appellate source; matching its words does not identify B as that source.

### 064690.txt

A primary `[7829, 7999]`; B hit `[48658, 48904]` (line 499); B source SHA256 `7a36b51b8a5310d7755bffb210683fbdb80c713c8b23cfbdebe5b392bda5e971`.

Nguyên B hit: [57]

The result is that this Court will not review Prothonotary Tabib's order de novo. Novopharm must show Prothonotary Tabib's order was clearly wrong, i.e. her discretion was based upon a wrong principle or upon a misapprehension of the facts.

Winning B [57] applies the clearly-wrong rule to Prothonotary Tabib and Novopharm. A context [18] attributes the quoted test to a Federal Court of Appeal source. The observed passage is a matching rule/application, without a bridge identifying B as that source.

Audit chỉ đọc winning passage, context lân cận và opening, không chứng minh B vắng ở mọi vị trí của A. Trong ví dụ `012856.txt`, header tự định danh Federal Court/Teitelbaum trong khi hit trích nguồn Evans thuộc FCA; đây là bằng chứng cụ thể về quotation/source-identity đối với need đang xét. Không dùng audit để tự loại/rerank lại rồi báo như thí nghiệm ban đầu.

## Integrity, chi phí và tái hiện

- 58 permit → 57 nhóm: đúng một cặp trùng locked source query được gom; root Cote có grouped member không nằm trong 58 nên không giảm thêm. Không gom theo reason trùng hoặc cùng chủ đề.
- Dùng mọi passage đã chấm trong pool; pool/scored union mỗi mode đều có đủ 5 gold ID, không suy semantic citation từ coverage này.
- Config và rankings được seal trước explicit score mở labels, nhưng gold của case đã được biết từ trước. Không tuyên bố blind.
- Original freeze verified trước/sau build/audit; source hashes/spans audit verified. Runtime code, prepared plans, receipts và historical reports không sửa.
- New provider calls: **0**. Historical inference/usage nằm trong `run-final/rankings.json.original_usage_separate`, không trộn vào offline execution.
- Offline build 5.507s; score 1.220s, không phải GPU/inference benchmark.
- Intermediate `run-v1` build thành công nhưng score bị guard chặn do script hash đổi trước khi mở gold. Giữ nguyên; `run-final` dùng script cuối đã khóa.
- Kiểm mới 11/11 PASS, gồm build không mở gold, seal drift, exact grouping, max/all-passage, competition ties, dedup một vote và real frozen input. Tester tính lại độc lập các ranking/metrics.

```powershell
.venv/Scripts/python.exe -m unittest discover -s pipeline_v2/reviews/cm4_no_review_aggregation_20261125/tests -p "test_*.py" -v
.venv/Scripts/python.exe -m pipeline_v2.reviews.cm4_no_review_aggregation_20261125.aggregate build --run-dir cache/cm4-no-review-021095-reason-dual-aitestvip1-20261125 --input-freeze pipeline_v2/reviews/cm4_no_review_20261125/eval-20261125-182822088-freeze.json --out-dir pipeline_v2/reviews/cm4_no_review_aggregation_20261125/run-NEW
.venv/Scripts/python.exe -m pipeline_v2.reviews.cm4_no_review_aggregation_20261125.aggregate score --out-dir pipeline_v2/reviews/cm4_no_review_aggregation_20261125/run-NEW
```

Output directory phải mới; không ghi đè run-final. [Protocol](PROTOCOL.md), [metrics](run-final/metrics.json), [rankings](run-final/rankings.json), [validation](validation.json).

## Kết luận trong phạm vi phép thử

Hợp thứ hạng giảm phụ thuộc một điểm reranker cực cao và đưa một gold lên đầu, nhưng **chưa giải quyết việc chọn đủ các nguồn khác hoặc nhầm án trích lại nguồn**. Không đủ bằng chứng chọn nó làm policy tốt nhất. Giữ hai phương pháp làm đối chứng; không đổi production, model, chunk hoặc cutoff từ kết quả một case đã lộ gold. Muốn xác nhận chất lượng, cần khóa policy rồi đánh giá trên cohort khác theo exposure/split đã quy định.
