# Q2.1 — Whole Query Case Source Index

**Nghiệm thu CPU local · 16/12/2026, 19:50 ICT.** Tiếp tục `codex/review-quality` tại worktree `C:/Users/ducva/.codex/worktrees/review-quality/coliee-case-retrieval`, base Q1 `56c0d8e906f92a05f77e60fc8b1dab6cd16864ae`. Hướng dẫn đọc từ main commit `fb9ce12`: CM4_Q2_SOURCE_INDEX_CODEX.md và CM4_QUALITY_EXPERIMENTS_CODEX.md mục 2–5, 8, cùng overview, AGENTS, CM4_CURRENT và CASE_TERMINOLOGY. Không tạo lại branch hoặc merge main; không sửa nhánh đối chứng, Retrieval Quality hay artifact AG.

## Sản phẩm và phạm vi

Thêm module CPU độc lập `pipeline_v2/experiments/context_manager_v2/whole_case_source_index.py`; không nối runtime. [REUSE_MAP.md](REUSE_MAP.md) là bảng khả năng có sẵn/phần thiếu lập trước triển khai. Tái sử dụng `source.core.parse_source` cho full-byte partition và paragraph markers, `Utf8Map` cho strict UTF-8, hash SHA-256 theo EvidenceStore, và `BoundaryIndex` cho sentence boundaries. Không import code audit. `citation_navigation` không được dùng làm partition vì bỏ preamble trước marker và hỗ trợ marker hẹp hơn parser; `source_repr` chỉ dùng existing_domain nên không thể thay whole-source index.

API:

```python
from pipeline_v2.experiments.context_manager_v2.whole_case_source_index import build_index

index = build_index(query_case_id, source_version, expected_hash, raw_bytes)
literal = index.slice(start_byte, end_byte)
signals = index.lookup(start_byte, end_byte, kinds={'citation_marker', 'suppression'})
paragraphs = index.paragraph(18)          # Giữ mọi occurrence theo thứ tự.
second = index.paragraph(18, occurrence=2)
neighbors = index.neighborhood(start_byte, end_byte, before=1, after=1)
detached = index.to_dict()
```

ID query case theo contract repo: sáu chữ số + `.txt`. `source_version` là chuỗi không rỗng do caller cung cấp; benchmark lịch sử dùng `source_revision` từ manifest gốc. `expected_hash` bắt buộc bằng SHA-256 toàn bytes, không hash bản normalize. Nguồn phải strict UTF-8; slice/lookup/neighborhood từ chối offsets nằm giữa codepoint. Ranges nửa mở `[start,end)`; khoảng rỗng hợp lệ và không có signal lookup. `bytearray`/`memoryview` được copy sang bytes.

`WholeCaseSourceIndex` và `SourceSpan` là frozen dataclass; raw bytes/partition/signals/attributes/algorithm metadata đều bất biến qua factory. `to_dict` trả bản sao tách biệt, không chứa corpus text. ID mỗi row bind index version, query case ID, source version, full source hash, kind, offsets, method và attributes. Cùng input cho cùng output/ID; đổi version/nguồn/vị trí không âm thầm tái dùng ID. Algorithms ghi schema/profile hash parser, version BoundaryIndex và lexical index version.

Partition và signal là hai lớp riêng. Partition khôi phục toàn bộ bytes, gồm whitespace, CRLF, BOM, preamble, phần chưa phân loại và tail. Signals có thể chồng lấn: paragraph/sentence, quotation và nested delimiter depth, citation marker, attribution cue, suppression, header, footer, judgment, signature, footnote. Mỗi signal có source/version/hash/span/method/confidence. Header trước paragraph đầu là positional hint; nguồn không marker không bị ép gán header. Quote chưa đóng giữ extent bất định tới EOF; depth chỉ là độ lồng delimiter, không phải vai trò nguồn hay tòa án.

Không xuất `parse_source.metadata` thành Case Profile. Không kết luận citation identity, attribution ownership, quan hệ trực tiếp/lồng giữa các án hoặc verdict. `evidence_status=index_only_not_delivered`; tra được span không có nghĩa model đã nhận nó. Không sửa writer snapshot, prompt/schema, tools, receipt, pending, guard hoặc action. Không cache production; benchmark tái dùng object đã build để lookup.

## Benchmark và bảo toàn nguồn

[benchmark_index.py](benchmark_index.py) chỉ đọc corpus/manifest/annotation; chỉ ghi [BENCHMARK.json](BENCHMARK.json) trong thư mục báo cáo này. Mỗi invocation build **đúng một lần mỗi nguồn**; final benchmark có 7 nguồn, không repeated warm/cold builds và không production cache. CPU/process_time, wall/perf_counter, peak/retained Python allocations qua tracemalloc; serialization và 100 lượt lookup + neighborhood được đo riêng sau build. Lookup là scan tuyến tính của rows, chưa dùng interval tree.

**MEASURED:** 7/7 nguồn roundtrip chính xác; **96.919/96.919 bytes**, không gap/overlap trong partition. Tổng này gồm 15.166 bytes lịch sử và 81.753 bytes fixture. Hash trước/sau khớp, không normalize CRLF/Unicode hoặc phục hồi suppression. Nguồn rỗng được kiểm bằng unit test, không dùng mẫu số 0 để báo coverage.

| Nguồn | Bytes | CPU ms | Wall ms | Peak Python bytes | Serialized index bytes |
|---|---:|---:|---:|---:|---:|
| 024310.txt lịch sử | 1.854 | 46,875 | 53,724 | 261.822 | 18.461 |
| 053591.txt lịch sử | 13.312 | 234,375 | 226,800 | 738.834 | 91.767 |
| Fixture 32 paragraphs | 1.986 | 62,500 | 67,001 | 218.577 | 71.641 |
| Fixture 256 paragraphs | 15.807 | 578,125 | 579,487 | 1.900.941 | 562.136 |
| Fixture 1024 paragraphs | 63.448 | 2437,500 | 2472,151 | 7.611.747 | 2.249.457 |

Hai fixture còn lại: 311 bytes có cue thông thường và 201 bytes tiếng Pháp không paragraph marker; số liệu chi tiết trong JSON. Windows CPU clock có độ phân giải ~15,625 ms, có cell CPU=0 dù wall>0. Tracemalloc tăng overhead; đây là một mẫu cho mỗi nguồn, không phải median hay SLA. Peak là Python allocations tăng trong build, không phải RSS và không tính raw input đã cấp phát trước. Retained cũng không phải deep size toàn object graph. Serialized JSON chỉ metadata, chưa gồm raw bytes; overhead khoảng 9,96×/6,89× hai nguồn lịch sử và ~35× fixture nhiều đoạn ngắn. Không đề nghị inject nguyên index vào prompt hoặc suy savings từ benchmark này.

Hai source hashes khớp binding original E1 manifests, không chỉ tính hash từ file hiện tại:

- `024310.txt`: `3b86d1f7b2da73d9e7156fbdbeed3805b19b66df1007289a4b362cc9b5d3faed`.
- `053591.txt`: `3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989`.

JSON giữ source path/version, manifest path/hash, request ID gốc và output fingerprint từng index. Hash extractor đã khóa trước/sau đánh giá: `1a10dca35d72f85f77863afb89d97f06da85989c55830b55a25bfb7d4079f068`.

## Khả năng tìm vùng, tách khỏi byte coverage

Outputs của **mọi nguồn được cố định bằng fingerprint trước khi đọc annotation**. Synthetic reference chỉ được dựng sau bước này; annotation không truyền vào factory/selector và không dùng để sửa extractor sau khi đo. Không dùng gold COLIEE trong index.

**MANUALLY_VERIFIED / MEASURED:** reference literal nhỏ có 14 vùng qua 10 loại (header, footer, signature, footnote, paragraph, quotation, citation marker, attribution, suppression, judgment): **14 trúng /0 thiếu /0 thừa**. Sentence boundaries không nằm trong mẫu số region accuracy này; được test riêng qua BoundaryIndex. Ghép một–một cùng kind, IoU byte-span ≥0,5; không đòi exact offsets cho mọi heuristic. Số này chỉ mô tả fixture, không phải precision/recall corpus.

Fixture challenge tiếng Pháp, không paragraph marker: **10 vùng reference, 5 trúng /5 thiếu /0 thừa**. Có nested quotation, signature, suppression và `Selon`; thiếu `a écrit`, citation dạng `C.P.R.(3d)`, footnote dưới heading `Notes`, header không marker và footer `Fin du document`. Byte coverage vẫn 100%. Không điều chỉnh extractor theo các reference vừa chấm để làm kết quả đẹp hơn. Ngưỡng conservative làm các vùng thiếu nhãn vẫn còn nguyên trong partition và slice được; tín hiệu không đầy đủ khi thiếu mẫu từ vựng.

**REPLAYED lookup, không phải semantic recall:** CROSS_BATCH_DEPENDENCIES của audit cũ có **177 rows /42 khoảng query case duy nhất** trên hai nguồn đúng hash. 177/177 intervals được slice nguyên byte và lookup có signal overlap. Trong đó 12 cross_batch_required, 4 cross_batch_optional, 15 missing_from_survey; các scope khác ghi trong JSON. Đây là khả năng tra nguồn không phụ thuộc Survey batch, không xác minh các dependency labels là gold hoặc model sẽ tìm đúng authority. 123 in_batch_required còn lại cũng không độc lập với rows lặp theo need. Không cộng 177 thành 177 nguồn mới hoặc TP phục hồi.

Annotation text_evidence đã làm phẳng whitespace: prefix raw chỉ khớp 63/177; sau normalize whitespace **chỉ để kiểm annotation** là 177/177. Source raw, spans và index không normalize. Annotation inventory có full source hash được so với manifest trước dùng offsets. Không đưa reference/historical text vào production code.

Ca ưu tiên, offsets được tìm từ nguồn/parser, không hardcode trong extractor:

| Query case / vùng | Kết quả lookup |
|---|---|
| 024310.txt Footnote 1 | Footnote entry `[1767,1835)` trúng signal cùng vùng; giữ suppression nguyên văn |
| 053591.txt header | `[0,456)` giữ đầy đủ và có positional header hint |
| 053591.txt [18] | Một occurrence `[6705,7619)` |
| 053591.txt [21] | Một occurrence `[8591,9918)` |

Không dùng số đoạn làm citation identity; paragraph signal không bao gồm trailing whitespace nếu parser tách ra partition whitespace. Cả whitespace vẫn được bảo toàn. Header/footer/footnote có thể cùng nằm trong sentence hoặc paragraph range rộng; signals không thay nghĩa parser partition.

## Kiểm thử và nghiệm thu

Tester độc lập viết `tests/test_whole_case_source_index.py` và kiểm bản production cuối. Bộ bắt buộc gồm source_boundaries, shared_query_source_context, quality_review_routing, review_evidence_lifecycle và index mới. Bộ cuối sau edge-case check: **58 tests PASS /2 skip trong 11,200 s**, index mới **13/13 PASS**. Hai skip là fixture source_boundaries dùng đường corpus cũ trong worktree và shared-query exact historical export chưa có; test mới vẫn đọc được hai nguồn đúng hash ở checkout main. Không gán mọi lỗi là lỗi cũ: không có failure/error mới.

Coverage kiểm thử gồm CRLF/Unicode/tiếng Pháp, missing/repeated markers, footnote xa, header/footer/suppression, nested/unclosed quotation, ranh giới UTF-8 và half-open lookup, roundtrip cả vùng chưa phân loại, deterministic IDs/version, detached mutable export và lookup ngoài batch. Edge cases thêm bytearray/memoryview mutation, BOM/all-whitespace và invalid UTF-8/boolean offsets. Implementer còn chạy 200 seeded synthetic sources kiểm partition/UTF-8; đây là bổ sung, không cộng trùng thành số unit test độc lập.

Main kiểm thêm dependency `pipeline_v2.tests.test_m1_core`: **21 tests/0,366 s PASS** khi adapter fixture trong memory trỏ locator corpus về checkout main; production parser vẫn import từ worktree Q2.1. Lượt đầu chạy trực tiếp tại worktree là 21 tests với **9 FileNotFoundError** do corpus không được copy vào worktree, không phải lỗi parser/index. Sau đó chỉ đổi `test_m1_core.__file__` trong process test để các biểu thức Path(__file__) đọc đúng tài sản main có sẵn; không sửa file test, corpus hoặc production. Kết quả bổ sung được ghi riêng với 58 tests/2skip độc lập, không tuyên bố lệnh native này PASS khi thiếu asset.

Main đọc implementation, đối chiếu scope/consumer và review diff với Q1. Chỉ module mới, test mới, báo cáo Q2.1 và CM4_CURRENT thay đổi; không consumer production nào import module mới. Q1 và M2c.2 mặc định OFF giữ nguyên. Không cần chạy lại mọi suite có fixture lỗi lịch sử không liên quan tới module độc lập này. Không corpus/ledger/cache/credential được stage.

## Giới hạn và đề xuất Q2.2

Đã có nền CPU whole-source và provenance để tái dùng. Chưa nghiệm thu cue extraction trên corpus đa ngôn ngữ lớn; không phải parser ngôn ngữ tự nhiên hoặc bộ giải antecedent. Reporter regex/attribution verbs là lexical hints có thể thiếu/thừa; balanced delimiters không chứng minh quotation legal scope. Unmatched closing delimiter có thể không có signal; opening chưa đóng giữ uncertainty. Footer/signature/footnote chỉ theo các cue hỗ trợ; không ép nhãn khi không có căn cứ. Index không chứng minh model đọc được vùng này; Q4 menu/pending/legacy release vẫn ngoài phạm vi.

Q2.2 nên giữ nguyên bytes/index contract, xây adapter dùng chung nguồn query case/candidate case; mỗi field phải kèm raw span/hash/method và trạng thái unknown/suppressed/conflicting. Tách administrative date khỏi decision date, và clue về án được trích khỏi identity của nguồn hiện tại. Đánh giá field attribution trên reference độc lập trước khi có bất kỳ prompt injection/cache nào. Cần cân nhắc footprint metadata lặp và lookup scan khi tái dùng nhiều lần, nhưng Q2.1 không thêm cache production hoặc sửa source contract.

Không có blocker asset cho hai ca ưu tiên; hai skip regression được nêu trên. **0 provider/helper requests, 0 inference/deploy/campaign prepare**, không đổi pins/seal/migrate/resume. Tokens/cost remote phát sinh=0; không gọi việc chưa đọc evidence là tiết kiệm. Retrieval Quality và AG audit Passage Evidence Preservation độc lập, không chờ/đụng artifact của họ. **Dừng sau Q2.1**, chưa triển khai Q2.2/Q2.3/context injection/evidence tools/release alias.

## Lệnh tái hiện local

Từ worktree review-quality, venv repo hiện có:

```powershell
$python = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
& $python -B pipeline_v2/reviews/cm4_quality_q2_1/benchmark_index.py --main-root E:/Git/coliee-case-retrieval
$modules = @('test_whole_case_source_index','test_source_boundaries',
  'test_shared_query_source_context','test_quality_review_routing','test_review_evidence_lifecycle') |
  ForEach-Object { 'pipeline_v2.experiments.context_manager_v2.tests.' + $_ }
& $python -B -m unittest -q @modules
# Dependency parser: dùng asset có sẵn ở main qua adapter test trong memory.
@'
import unittest
from pipeline_v2.tests import test_m1_core
test_m1_core.__file__ = 'E:/Git/coliee-case-retrieval/pipeline_v2/tests/test_m1_core.py'
suite = unittest.defaultTestLoader.loadTestsFromModule(test_m1_core)
result = unittest.TextTestRunner().run(suite)
raise SystemExit(not result.wasSuccessful())
'@ | & $python -B -
```

Máy khác cần thay main root và đúng corpus/manifest lịch sử referenced bởi Q1 ROUTING.csv. Thiếu asset thì JSON báo missing hoặc test skip; hash mismatch dừng, không lấy file thay thế khác provenance. Đây là CLI benchmark/test, không phải campaign vận hành. Commit/push thực tế báo trong bàn giao chat.
