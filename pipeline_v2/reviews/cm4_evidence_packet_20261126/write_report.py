"""Publish only verified local acceptance results and small handoff pointers."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.context_manager_v2.engine import code_binding


def read(name):
    return json.loads((OUT / name).read_text('utf-8'))


def main():
    validation = read('validation.json')
    if not validation['passed'] or validation['code_binding'] != code_binding():
        print('Final validation has not completed on current binding; no acceptance published.')
        return
    bench = read('benchmark_summary.json')
    assert all(bench[k] for k in ('all_median_gates_pass', 'all_p95_gates_pass', 'all_token_gates_pass'))
    coverage = read('received_coverage_validation.json')
    profile = read('final_packet_profile.json')
    assert coverage['passed'] and profile['passed']
    rows = []
    for sample in bench['results']:
        old = sample['paired']
        token_delta = old['samples'][0]['current_tokens'] - old['samples'][0]['baseline_tokens']
        rows.append(f"| {sample['label']} | {len(old['samples'])} | {old['baseline_median_ms']:.2f} → {sample['median_ms']:.2f} | {old['baseline_p95_ms']:.2f} → {sample['p95_ms']:.2f} | +{token_delta} |")
    count = validation['tests']
    report = f'''# CM4 evidence packet: local acceptance — 26/11/2026

Đã triển khai đúng ba phần giữ evidence theo role, kiểm trước khóa và exact fit. **{count}/{count} kiểm local PASS**, source binding ổn định; không inference/deploy/commit/push. [Validation và binding](validation.json), [log](validation.log), [diff riêng của công việc](CURRENT_CHANGE.patch).

## Hành vi mới

- Optional `retain_evidence={{a_refs,b_identity_refs,b_rule_refs}}` đi cùng action đọc/chuyển vùng hiện có; đây là snapshot thay selection. Omit giữ nguyên, [] bỏ role refs có chủ đích. Không thêm lượt pin/verifier bắt buộc.
- Draft chỉ chứa canonical refs, pair/source binding và nghĩa vụ đọc. Caps cố định 8/role,16 unique refs,8 active scopes; resolved request history không append vô hạn. Reopen tiêu thụ saved draft, final dọn working draft.
- Packet cuối hợp interval overlap/containment/tiếp giáp của cùng case/hash, không lấp gap, không khử text giống nhau ở source/offset khác. Một display ref có thể phục vụ nhiều role; host lineage giữ original refs, fingerprints và provenance. Original raw/hash/offset không đổi.
- Bytes chỉ được tính received sau receipt xác nhận; admission/pending/unknown không hoàn tất scope. Một derived union ref chỉ được dùng kết luận sau response của packet thực chứa nó. Đọc còn thiếu phải tiếp tục hoặc release có lý do; thiếu fact sau đọc không bị giả thành khác quyết định.
- `request_identity_check` giữ selection và trả draft feedback `packet_unfit` nếu quá cap; không bỏ citation/pin để fit. Frozen packet không fit do feedback/profile mới được trả về draft bằng admission transition durable `cm_review_packet_reset`; preview không đổi context/ledger.
- Direct `not_select` trong identity mode có disposition rõ. `different_decision` đòi current A và B self-identity refs; không dùng A hoặc body quote giả làm B identity. Lượt cuối vẫn chỉ `conclude_candidate`, final union model-select giữ nguyên.

## Encoding thay đổi và giữ nguyên

| Thành phần | Thay đổi |
|---|---|
| `passage_session.review_evidence` mới | Version/binding/revision, ba role arrays, bounded read requests/readiness; không raw text/payload/history |
| `identity_packet` | Thay bản sao `rows` trong context bằng selected originals + display intervals/lineage/packet fingerprint. Manifest/admission vẫn có excerpts đầy đủ để audit |
| Action đọc/chuyển vùng | Optional retention/readiness/release. Mô tả dùng chung một lần trong prompt; response schema vẫn kiểm đủ |
| Direct negative | Thêm explicit disposition trong identity-enabled review; nhánh legacy không identity giữ contract cũ |
| Runtime projection | `received_coverage` là exact union gồm whitespace; giữ raw delivered history cũ để tương thích. Không tuyên bố toàn history memory đã bounded |
| Không đổi | Corpus bytes/hashes/offsets, parser/prefix900/attribution±1200, model/reranker/shortlist, input/output caps, survey, semantic authority judgment, final selection policy |

Production files: `context_manager_v2/evidence_packet.py` mới; `passage_review.py`, `engine.py`, `model_view.py`, `runtime_snapshot.py`. Versions: engine v32, passage review v5, evidence packet v1. Không sửa transport/deployment trong công việc này; các dirty edits có trước được giữ.

## Token và host performance

Đường fit chung project payload/schema bằng cùng alias mapping, compact bằng profile thực và freeze/count instructions/header/chat template bằng tokenizer Qwen pin local. Input phải <= cap đang cấu hình; production InputPolicy còn kiểm input+output với model context cap. Counter-only legacy fixture không tự chứng minh cap model không được cung cấp.

Final fixture thực: **{profile['exact_input_tokens']} input tokens**, profile `identity_only`, 10 prepare. Mỗi prepare chỉ **1 projection + 1 exact count**; transport integrity recheck tách riêng và giữ nguyên. Test cap−1/đúng cap/cap+1, stale profile/schema/feedback/counter, unfit cache và pure prepare đều được kiểm. [Stage profile](final_packet_profile.json).

Benchmark paired dùng cùng immutable state/SQLite prefix, captured baseline Engine.prepare/_pack_payload/passage_review/model_view, pinned preliminary+final counters. Assert cùng byte spans/text ở mỗi mẫu. Cold prefix copy/replay ngoài timed prepare, có ghi riêng; không gọi GPU. Baseline standalone và paired khớp token từng mẫu. Không dùng thời gian này để hứa end-to-end/GPU speedup.

| State | Mẫu | Median host ms cũ → mới | p95 ms cũ → mới | Chênh input token |
|---|---:|---:|---:|---:|
{chr(10).join(rows)}

Ngưỡng trước đo: median/p95 không tăng quá max(10% baseline,5ms); metadata tăng <=128 exact input tokens với cùng evidence; không overflow/eviction/truncation. Các gate đạt trên bộ mẫu này. [Summary và mọi samples](benchmark_summary.json).

Giữ cả các phép đo ban đầu: `baseline_benchmark.json`/`current_benchmark.json` có preliminary synthetic fixture counter nên chỉ là diagnostic, không dùng nghiệm thu production host path. `baseline_exact_benchmark.json` sửa cả hai counter thật. Paired pass đầu có một current-early330.363ms làm p95 trên10 mẫu fail; đo xác nhận40 mẫu, đảo thứ tự mỗi cặp, không loại sample, không đổi threshold. Kết quả early trong bảng là confirmation; kết quả pass đầu vẫn trong `current_paired_benchmark.json`, confirmation trong `current_paired_confirm.json`. Các phép đo trước có chạy cùng test khác nên không trình bày là isolated hardware guarantee.

Runtime incremental coverage đối chiếu độc lập **{coverage['admissions']} admissions/{coverage['receipts']} receipts**, {coverage['sources']} sources: raw {coverage['raw_received_intervals']} intervals → {coverage['merged_intervals']} union intervals, parity sau mỗi receipt. Test unknown riêng và whitespace/random intervals/10000 repeated spans/coverage fetch một lần-source. [Coverage validation](received_coverage_validation.json).

## Kiểm thử và giới hạn

Final scope gồm draft retention/caps, >3 extras qua restart, gap UTF-8/CRLF/provenance, source tamper, received-vs-admitted, derived-ref delivery, initial/frozen unfit, atomic thaw/replay/action, direct negative wrong-side, exact pinned boundary, cache, runtime isolation, progress guard và bốn integration native replay. Q22/Q49/Q47 dùng nguồn thật để kiểm union/hash/provenance; supplemental offline không được ghi thành delivery trong run lịch sử. Không tự tìm Reed/headnote trong ba phần này.

Baseline captured sources kiểm33/33 PASS; final **{count}/{count} PASS**. Reviewer độc lập read-only tìm và giúp tái hiện alias/purpose-role/direct-negative/thaw/coverage bugs trước nghiệm thu; Main đã đưa các đường này thành regression. [Review và giới hạn](independent_review.json).

0 provider calls mới. Scripted controller actions/token fixtures không phải inference hoặc chi phí provider; telemetry lịch sử giữ riêng, không cộng nhầm. Không biết mức giảm lỗi semantic/F1 sau sửa. Xgrammar deployment chưa kiểm remote, nên không gọi local JSONschema PASS là remote grammar PASS; empty identity menu dùng items:string/maxItems0 tránh empty enum không cần thiết.

Code binding đã đổi. Lần chạy model tiếp cần prepare namespace mới từ import gốc hợp lệ; không resume hoặc sửa namespace seal cũ. AG/người dùng vẫn chịu phần inference/deploy. Không tự thay model hoặc cap để làm packet quá lớn thành fit.

## Tái hiện

```powershell
.\\.venv\\Scripts\\python.exe -B pipeline_v2/reviews/cm4_evidence_packet_20261126/run_validation.py
.\\.venv\\Scripts\\python.exe -B pipeline_v2/reviews/cm4_evidence_packet_20261126/validate_received_coverage.py
.\\.venv\\Scripts\\python.exe -B pipeline_v2/reviews/cm4_evidence_packet_20261126/profile_final_packet.py
.\\.venv\\Scripts\\python.exe -B pipeline_v2/reviews/cm4_evidence_packet_20261126/benchmark_packet.py --variant current --labels minimal early middle late --repeats 40 --paired --tag rerun
```

Historical source DB chỉ mở read-only; prefix DB benchmark ở temp mới. Không overwrite snapshot/sealed report cũ. Full tests và cold replay có thể mất vài phút; không phải provider queue.
'''
    (OUT / 'REPORT.md').write_text(report, encoding='utf-8')
    checkpoint = f'''## Nghiệm thu local — 26/11/2026

Đã triển khai ba phần trong kế hoạch. **{count}/{count} local PASS**, native replay/resume/unknown-no-resend và exact pinned-token fit đã kiểm; source binding cuối ổn định. [Report](../../reviews/cm4_evidence_packet_20261126/REPORT.md), [validation](../../reviews/cm4_evidence_packet_20261126/validation.json), [benchmark](../../reviews/cm4_evidence_packet_20261126/benchmark_summary.json).

Giữ refs 8/role–16 unique–8 scopes, display interval dedup giữ lineage, receipt-based readiness, ref-only frozen spec và durable return-to-draft nếu unfit; không thêm lượt model bắt buộc. Cùng raw evidence tăng33–44 input tokens trên benchmark. Gate host/token đạt trên samples; first-pass early p95 fail và confirmation40 samples đều giữ trong report. Không inference/deploy, không semantic/F1 claim. Không triển khai lại parser/prefix/cửa sổ đọc. Code binding đổi: prepare namespace mới trước run model tiếp; không resume namespace lịch sử đã seal.

'''
    plan = ROOT / 'pipeline_v2/docs/plan/CM4_EVIDENCE_PACKET_RETENTION_READINESS_FIT_20261126.md'
    text = plan.read_text('utf-8')
    text = text.replace('Ngày: 26/11/2026. Trạng thái: **kế hoạch triển khai; chưa sửa production, chưa có kết quả kiểm thử hoặc benchmark cho thiết kế này**.',
                        f'Ngày: 26/11/2026. Trạng thái: **đã triển khai, {count}/{count} local PASS; đã đo token/host, chưa inference/deploy hoặc semantic/F1**.')
    if '## Nghiệm thu local — 26/11/2026' not in text:
        pos = text.index('## 1.')
        text = text[:pos] + checkpoint + text[pos:]
    plan.write_text(text, encoding='utf-8')
    for relative in ('CODEX_HANDOFF.md', 'pipeline_v2/docs/PROGRESS.md'):
        path = ROOT / relative
        text = path.read_text('utf-8')
        if '## Hiện hành — 26/11/2026, giữ evidence và fit packet CM4' in text:
            continue
        report_prefix = 'pipeline_v2/reviews/' if relative == 'CODEX_HANDOFF.md' else '../reviews/'
        plan_prefix = 'pipeline_v2/docs/plan/' if relative == 'CODEX_HANDOFF.md' else 'plan/'
        summary = f'''## Hiện hành — 26/11/2026, giữ evidence và fit packet CM4

Đã triển khai đúng ba phần: bounded role refs thay last3 support refs, receipt-based readiness trước khóa/direct negative, interval dedup giữ original lineage và fit đúng rendered request. Frozen context không raw rows; actual unfit quay draft bằng admission transition replay được, không âm thầm bỏ selected evidence. **{count}/{count} local PASS** trên code binding cuối; integration native select/not_select/union/permit/resume/unknown-no-resend giữ đúng. [Report]({report_prefix}cm4_evidence_packet_20261126/REPORT.md), [validation]({report_prefix}cm4_evidence_packet_20261126/validation.json), [kế hoạch]({plan_prefix}CM4_EVIDENCE_PACKET_RETENTION_READINESS_FIT_20261126.md).

Pinned tokenizer benchmark cùng raw evidence tăng33–44 input tokens, gate<=128 và median/p95 overhead đạt trên samples; early p95 first-pass fail và confirmation40 mẫu có đủ trong report. Final prepare một exact count, không sáu frozen probes. Receipt coverage833/833 khớp independent union. Không inference/deploy/semantic/F1/commit/push. Không đổi model/retrieval/top-k/prefix900/attribution±1200. Code binding đổi: prepare namespace mới cho run model tiếp; không resume namespace seal cũ.

'''
        first, rest = text.split('\n', 1)
        path.write_text(first + '\n\n' + summary + rest.lstrip('\n'), encoding='utf-8')
    index = ROOT / 'pipeline_v2/docs/plan/README.md'
    text = index.read_text('utf-8')
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith('Kế hoạch mới 26/11/2026: [CM4 — giữ evidence'):
            lines[i] = f'Đã triển khai local 26/11/2026: [CM4 — giữ evidence theo vai trò, kiểm trước khóa và fit packet cuối](CM4_EVIDENCE_PACKET_RETENTION_READINESS_FIT_20261126.md). **{count}/{count} PASS**, có interval dedup/provenance, receipt-based readiness, exact rendered-input fit và benchmark token/host. [Report](../../reviews/cm4_evidence_packet_20261126/REPORT.md). Chưa inference/deploy/semantic/F1; không đổi retrieval/model/cửa sổ đọc.'
    index.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f'Published verified {count}-test acceptance report and updated plan, index, progress, handoff.')


if __name__ == '__main__':
    main()
