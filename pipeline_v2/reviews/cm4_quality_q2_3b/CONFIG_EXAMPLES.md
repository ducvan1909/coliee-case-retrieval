# Q2.3b — cấu hình API nền, mặc định OFF

Đây là cấu hình constructor `Engine` trong `pipeline_v2.experiments.context_manager_v2.engine`, không phải lệnh prepare campaign. Các ví dụ chỉ mô tả kwargs cần ghép với identity/tools/source reader/InputPolicy đã được xác minh của caller.

```python
# Khuyến nghị cho đối chứng hiện hành: không truyền key.
engine = Engine(...)

# Tương đương đường mặc định: không dựng Case Profile, không thêm payload/config.
engine = Engine(..., compact_case_profile={
    "version": "cm4-compact-case-profile-v1", "mode": "OFF",
})

# Chỉ neutral citation explicit + decision date explicit/inferred có uncertainty.
engine = Engine(..., input_policy=existing_verified_input_policy,
    compact_case_profile={
        "version": "cm4-compact-case-profile-v1", "mode": "CORE",
    })

# Thêm judges explicit; không coi là hội đồng đầy đủ hoặc tiêu chí loại án.
engine = Engine(..., input_policy=existing_verified_input_policy,
    compact_case_profile={
        "version": "cm4-compact-case-profile-v1", "mode": "CORE_WITH_JUDGES",
    })
```

Không có key lồng tự do. Thiếu version, mode lạ, version lạ hoặc extra key đều bị từ chối. `None`/thiếu key và explicit OFF được chuẩn hóa về cùng đường tắt. ON được ghi vào config host `cm23.compact_case_profile`; restoration với policy khác bị kiểm bằng cơ chế config/code binding hiện hành. Không đổi thuộc tính engine bằng tay để đổi mode trên run thật. Test fixture thay thuộc tính chỉ để tạo đối chứng local.

ON chỉ có hiệu lực khi đang Review (`assessment`/`identity_check`) với need và candidate case hiện hành, nguồn host được phép và InputPolicy có tokenizer/frozen transport tương thích. Thiếu điều kiện thì giữ baseline. Policy không mở quyền đọc, không tìm corpus và không thêm request.

Selector dùng tín hiệu lexical có giới hạn từ need hiện hành. Chỉ eligible chưa đủ để gửi; không có tín hiệu phù hợp thì bỏ. CORE_WITH_JUDGES không tự gửi judges cho mọi need. Trường suppressed/conflicting/không hợp lệ bị bỏ nguyên trường. Case name, court, reporter citations, decision year và mọi P1 tiếp tục ở host. Dòng gợi ý không phát ref hoặc ID kỹ thuật. Inferred date giữ cảnh báo; full source line đã visible chỉ dedup observation explicit.

Sau fit baseline, chỉ thêm dòng profile vào phần trống. Bất kỳ lỗi projection/binding/frozen invariant/preservation/cap nào đều bỏ toàn profile, giữ baseline. Các reason enum chỉ ở host qua `engine.last_case_profile_outcome`; không serialize exception hoặc chi tiết metadata nội bộ. Không thêm cache dùng chung giữa run; Engine dựng profile theo nguồn hiện hành mỗi preparation ON cần dữ kiện.

Không tự sửa campaign CLI, pins, frozen spec hay manifest cũ để bật thử nghiệm. Chỉ có API nền được bàn giao ở mốc này. Việc chọn query case, cấu hình campaign mới/continuation và vận hành vẫn cần nhiệm vụ riêng cho AG. 704 attempts lịch sử vẫn UNKNOWN ở transport fingerprint.

Lệnh kiểm offline, từ worktree `codex/review-quality`:

```powershell
$py = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
$audit = 'pipeline_v2/reviews/cm4_quality_q2_3b'
& $py -B "$audit/off_differential.py" --main-root E:/Git/coliee-case-retrieval
& $py -B "$audit/benchmark.py" --main-root E:/Git/coliee-case-retrieval --repeats 5
& $py -B -m unittest -v pipeline_v2.experiments.context_manager_v2.tests.test_compact_profile_integration
```

Các script chỉ dùng nguồn tổng hợp và mock fixed search. Tokenizer đọc asset local từ model config, remote/session bị chặn; không provider/inference/retrieval mới hoặc campaign thật.
