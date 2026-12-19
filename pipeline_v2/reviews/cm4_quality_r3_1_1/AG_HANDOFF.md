# AG handoff — R3.1.1

Dùng checkout tại commit R3.1.1 bàn giao. Giữ manifest, evaluation_output, CHECKSUMS và mọi bytes nguồn nguyên trạng. Không bỏ BOM, không cập nhật digest để hợp thức hóa file đã biến đổi. Reader BOM chỉ áp dụng evaluation ở hai lệnh; parser manifest/bundle/receipt/lock dùng chung không bị thay đổi.

```powershell
$r311Python = '<REPO_ENV>/Scripts/python.exe'
$r311Module = 'pipeline_v2.experiments.cm4_r31_shortlist'
& $r311Python -X utf8 -B -m $r311Module reconstruct --manifest '<ORIGINAL_R31_MANIFEST.json>' --output '<NEW_RECONSTRUCTION_DIRECTORY>'
& $r311Python -X utf8 -B -m $r311Module refs-audit --evaluation '<ORIGINAL_EVALUATION_OUTPUT.json>' --output '<NEW_REFS_AUDIT_DIRECTORY>'
```

Manifest files map phải chứa SHA của evaluation bytes gốc, gồm BOM nếu có. Giữ evaluation trong manifest khi reconstruct; không truyền --evaluation riêng cho lệnh này. Kiểm đủ bốn output, expected ordered refs và provenance. Exit0 là hoàn tất thao tác (kiểm mode/readiness),2 là INVALID,3 là refs mismatch. DoubleBOM/invalidUTF8/duplicatekeys/digest hoặc binding sai không được tự sửa hay retry bằng file đã chuẩn hóa.

Schema/linkage và giới hạn Review vẫn theo ../cm4_quality_r3_1/AG_HANDOFF.md. Refs-only không là score replay. Không tái dùng verdict, không tạo campaign hoặc inference. AG kiểm CLI trên source đã khóa và lưu stdout/stderr/output ở ngoài measurement. Xem ../../docs/CM4_AG_MONITORING.md. Codex không chạy các lệnh này trên dữ liệu thật trong đợt sửa.
