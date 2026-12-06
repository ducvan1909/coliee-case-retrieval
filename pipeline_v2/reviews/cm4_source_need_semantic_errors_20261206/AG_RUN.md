# AG: lỗi decision ngữ nghĩa trên query case khác

Đọc AG_PROMPT.md, REPORT.md, READY.json và COST_BUDGET.json; không sửa/reseal sau khi thấy output. Đây là gói mới, không chạy lại source-need policy run cũ.

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_source_need_semantic_errors_20261206.run_ag --dry-run
```

Dry-run exit0 mới execute; giữ Qwen3.8/functionpins. Owneractive dừng, khôngclear.

```powershell
.\.venv\Scripts\python.exe -B -u -m pipeline_v2.reviews.cm4_source_need_semantic_errors_20261206.run_ag
```

Run `source-need-semantic-errors-qwen38-20261206-01`;24generation+1inspection,0retry/embedding/reranker/deploy/stage2. KhôngtoolcontextBM25/dense; khôngfullcase.

Gián đoạn chỉcollectsavedcalls, khôngnewadmission:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_source_need_semantic_errors_20261206.run_ag --collect-only
```

Sau khi thu đủ chạy localreport/nativehostevaluation rồi chấm bằngsource theoAG_PROMPT:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_source_need_semantic_errors_20261206.run_ag --evaluate-only
```

Những phép đo khôngcótronggói: contextresolution sauread, originalhistorygrouping, retrievalrecall/F1. Baselinekhôngtáihiệnlỗilịchsử thì ghi vậy; không coi treatmentsearch làfix mặcđịnh. Journal ở `cache/cm4-source-need-decision/source-need-semantic-errors-qwen38-20261206-01/`. Lưu full logs/raw/receipts/report, chấm thủ công và trảCodex; noautomaticretry/resubmit/ownerreset. Áp dụng CM4_AG_MONITORING.md.
