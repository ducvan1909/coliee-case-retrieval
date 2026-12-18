# Schema đã lọc được tham khảo từ main

Quyết định/tài liệu: main `0ff9bace404fae5b78e9872c1197044a628c144b`. Chỉ tham khảo schema của `cm4_r27e1_b2_run_20261218/evaluation_output.json`, định dạng CHECKSUMS.sha256 và `child/results_lock.json`; không chạy CLI trên gói thật, không mở database hoặc lấy vector/gold thật làm fixture.

Projection evaluator dùng cho R3.1:

```text
evaluation_output:
  results_binding: string
  continuation_result_binding: string
  merged_complete: boolean
  per_search_query[]:
    variant: string
    run_id: string
    query_case_id: string
    search_query_id: string
    baseline_refs: string[]
    variant_refs: string[]
```

Không có need_id trong per_search_query. Full reconstruction chỉ bổ sung need từ bundle đã kiểm tính duy nhất theo run/query case/search query; refs-only giữ UNKNOWN. Các trường cohort/rank_delta/identical_control có trong báo cáo nhưng không quyết định selection. Các trường gold_binding, gold_source_sha256, cohorts/cohort_summary/per_query_case và mọi gold paths/labels/metrics không đi vào hàm chọn shortlist hoặc output delta.

Result lock có schema `{binding:string, parent_digest:string}`. Binding này là canonical selected-results mapping, không phải evaluation.results_binding đã seal cùng bundle. Công thức tại AG_HANDOFF.md được đối chiếu source `continuation.evaluate` và `evaluation.evaluate_complete_receipts`, không gọi hai evaluator hoặc continuation runtime.

CHECKSUMS.sha256 gồm các dòng SHA256 + relative path (17 mục trong gói tham chiếu); đây không phải full input inventory R3.1. AG xác minh checksum gốc, rồi đóng gói source_root immutable với files map đầy đủ cho CLI. Codex chỉ đọc metadata checksum, không xác minh hay đánh giá lại measurement thật trong đợt này.
