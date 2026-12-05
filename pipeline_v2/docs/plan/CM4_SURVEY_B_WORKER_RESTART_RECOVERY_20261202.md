# Khôi phục B sau worker restart và xử lý effect82

Ngày: 02/12/2026. Trạng thái: kế hoạch kỹ thuật sau hậu kiểm; **chưa triển khai nhánh này/chưa có bundle mới cho AG submit**.

Cập nhật: **generic same-input restart đã triển khai và nghiệm thu local cho run/bundle mới**, xem [REPORT](../../reviews/cm4_worker_restart_20261202/REPORT.md). Phần source-attestation/reconcile effect82 và adapter cứu riêng gen412 trong kế hoạch này vẫn chưa triển khai/đạt gate; không coi patch mới là quyền auto-adopt run cũ hoặc lệnh submit mới.

Đầu vào: [REPORT](../../reviews/cm4_sbr2_incident_20261201/REPORT.md), code `survey_b_resume_service.py`, `survey_b_resume.py`, runtime/worker, `effects.py`, DeltaCheckpoints và cache bridge. Kế hoạch này bổ sung khả năng phục hồi runtime; giữ các tối ưu survey đã duyệt, model/reranker/prompt/ngân sách/phases hiện hành. Không cần tiền xử lý ngữ nghĩa mới.

## So với hiện tại, cụ thể thêm gì

| Hạng mục | Hiện tại | Cần bổ sung | Cần làm/điều kiện thêm |
|---|---|---|---|
| Worker cùng input bị thay thế | Target có state thì báo lỗi; one-shot fence không có đường re-entry | Phân biệt worker restart của đúng invocation với một submit mới; restore checkpoint của chính target | Bind runtime input/invocation identity, config/bundle/manifest và owner; xác minh không còn writer cạnh tranh. Không chỉ so run ID |
| Nối tiếp B sau parent call đã fail | Adapter chỉ seed prefix trước request13 | Adapter checkpoint continuation lấy nguồn từ B continuation thực, pin source tip + full prefix | Không sửa adapter request13 thành một nhánh mở lỏng; lưu lineage gen44→B-resume→child mới |
| Effect đang unknown | Chặn provider tiếp theo | Reconcile bằng same-call evidence, nhập receipt có provenance hoặc giữ unknown | Thu raw capture/call graph/logs; thiếu submission không cho resend |
| Cache/helper đã trả tiền | B request13 bắt đầu với helper rỗng | Restore cache, waves, helper journals và receipts đúng bindings | Kiểm hash/source/corpus/index/config; chứng minh cache hit không gọi lại 18+18 helpers |
| Quota/cost | Cap và prefix request13 được carry | Carry state hiện tại, cả admissions, token reservations, retry/unknown và helper counters | Cumulative floor + new delta; không reset quota, không doublecount receipts |
| State đã terminal nhưng mất trả về parent | Chưa có nhánh re-entry cho target hiện hữu | Nếu terminal result đã durable và hợp lệ, trả lại result đã lưu | Kiểm result/seal/lineage/accounting; release chỉ idempotent với đúng marker, không mở model |
| Báo cáo cuối | Chưa có result/evaluation B | Evaluate và compare sau terminal thật, giữ failure/unknown trong lineage | Tách survey gain, helper tăng, tổng chi phí và semantic quality; không lấy interrupted run làm tiết kiệm |

## 1. Chốt nguồn trước khi chuẩn bị continuation

Không mặc định remote vẫn dừng ở gen412. Mốc AG báo: ordinal412, SHA `5582bbdfb85905e751feb5e3ca9d812a5f2ad40603035196ee542e9ce78c44a7`, seq379; run `cpu-survey-053591-B-resume-20261201-01`, bundle SHA `982e108606aa4f65c34ffdb7f173f0cedea4fdaddddb9d60a32a185667e3aeeb`.

Đọc lại saved parent call/input attempts/task termination và owner/fences. Export generations/seals/blob inventory đầy đủ của tip thực, kiểm parent chain, hashes, binding và tip không đổi trước/sau; restore vào namespace local mới. Nếu đã có exporter AG đáng tin cậy, tái dùng các blob khớp hash; không tải lại hoặc ghi đè sealed objects.

Đầu ra: `source-attestation.json`, inventory/hash, restored work + M3, projection audit và unresolved effects. Sampler `read_snapshot.py` chỉ hỗ trợ chẩn đoán nhanh, không đạt gate full-chain. Main hiện chưa chạy được remote sampler do approval review hết usage; không tự đổi đường gọi để vượt bước duyệt.

Tiêu chí đạt: exact event prefix; source/raw refs/offsets/hash nguyên vẹn; actual requests/actions/phases khớp projection; 95 admitted/94 replied/94 actions chỉ được dùng sau khi xác minh. Nếu tip tăng thì pin tip mới và tính lại, không đè contract gen412.

## 2. Giải quyết đúng request95/effect82

Nối `work/effects/000082-36df2f1ed7924a18/` với `work/native/raw_requests/<request95>/`, admitted payload, output/schema/model bindings, call graph và provider receipt. Lưu bằng chứng nguồn, SHA và timestamps; không dựa riêng vào timestamp để đoán danh tính call.

| Bằng chứng tìm được | Hành vi cho phép | Điều không được suy ra |
|---|---|---|
| Provider call ID khớp invocation/payload | Tiếp tục poll/lấy cùng call; giữ reservation | Không spawn bản sao vì parent CPU call đã fail |
| Raw provider result đầy đủ + binding/schema hợp lệ, ledger chưa nhận | Import receipt có provenance một lần; giữ usage/finish reason rồi xử lý pending action theo guard | Không tự execute JSON bị cắt hoặc không validate |
| Ledger đã có receipt, action chưa bắt đầu | Execute đúng pending action, kiểm context rồi checkpoint | Không gọi lại model để xin cùng action |
| Action started chưa có completed | Kiểm operation journal và hiệu ứng thật; dùng replay/idempotence riêng của action nếu chứng minh được | Không coi action luôn an toàn để chạy lại, nhất là search/commit |
| Có chứng cứ pre-effect đủ mạnh theo quy trình được kiểm | Giữ historical unknown/reservation và dùng nhánh pre-effect recovery hợp lệ | Thiếu call ID/không thấy một call trong graph không tự là chứng cứ |
| Không đủ bằng chứng | Giữ unresolved và quota reserve; export đầy đủ để xử lý tiếp | Không zero-cost, xóa unknown, xả owner hoặc gửi lại mặc định |

Gate này phải đóng trước provider execution của successor. Không tuyên bố exactly-once qua khoảng `spawn → persist call ID` khi backend chưa có khả năng chứng minh tương ứng.

Phải triển khai **bản ghi resolution append-only** riêng, bind effect ordinal + payload hash + request ID + source prefix/tip + proof hashes + prior-state hash. Không sửa/xóa `attempt.json` hoặc tạo `returned.json` giả. Hai nhánh tối thiểu:

- `same_call_returned`: gắn call ID và hash raw result đầy đủ; validate model/schema/finish reason như luồng thường; nhập recovered receipt một lần, sau đó settle reservation theo receipt bằng logic budget hiện hành. Raw usage lỗi/truncated vẫn được ghi nhưng không sinh action từ JSON chưa hợp lệ.
- `verified_no_effect`: yêu cầu attestation đủ mạnh của đúng attempt, ghi event kết thúc pending admission bằng lý do pre-effect và không tạo model reply/action giả. Original admission vẫn tiêu một request slot; **giữ original token reservation theo chính sách bảo thủ, không credit lại để tăng allowance**. New request, nếu được phép, có ID/admission riêng và chỉ dùng allowance còn lại. Chứng cứ hiện tại của effect82 chưa đạt nhánh này.

Replay dùng cùng resolution identity phải no-op nếu nội dung khớp; proof/receipt khác phải bị từ chối. Projection phân biệt `historical_unknown` với `operational_unresolved`: chỉ resolution đã verify mới cho effect không còn chặn thực thi. `EffectJournal.assert_clean`, pending admission recovery, token accounting và terminal/owner-release checks đều phải hiểu chuyển trạng thái này; không chỉ bỏ guard hoặc kiểm `returned.json` có/không. Terminal báo riêng unknown chưa resolve, resolution, reserved allowance giữ lại và cost đã biết; không che phần chi phí thực sự còn chưa biết bằng một cờ operational sạch.

## 3. Phục hồi toàn state và kế toán, không chỉ native ledger

Khôi phục verified session/embedding SQLite theo logical identity portable hiện hành; waves, attempts, paid cache entries, effect journal, immutable refs, source/query manifests, review state và progress guard history. Xác minh Qdrant snapshot/corpus/index/endpoint/config pins, không reingest hoặc đổi model.

Prefix gen44 và reply13 đã được import trong B-resume: child mới mang toàn event prefix hiện tại; không seed lại request13 hoặc áp repair event lần hai. Các source contracts phải link thành lineage, không cộng original prefix hai lần vào totals.

Nếu actual source khớp báo cáo: max cap controller1109, 95 admitted → **1014 new admissions** còn lại; actions tính riêng. Helpers23/24 và18/18 completed → **5/6 request slots** còn lại. Journal reserved input/output/token budget vẫn là nguồn quyết định; reported tokens/padded tokens không thay reservation. Unknown95 giữ một admitted slot và mức reserve hiện có.

Gate local cấm network: restore full chain → real Engine projection → recover receipt/pending action phù hợp → durable checkpoint → tokenizer preview trong caps hiện hành → restored cache/provider guard. Không thêm test GPU/inference chỉ để kiểm restore.

## 4. Thiết kế restart đúng input và chặn submit mới

Không chỉ thay `if target.exists(): raise` bằng `restore()`.

1. Fresh invocation hợp lệ claim đúng source-tip successor fence một lần. **Giá trị của atomic initial claim phải chứa ngay trusted invocation identity và toàn binding**; không claim rỗng rồi lưu identity bằng bước rời. Định nghĩa rõ init state khi crash sau claim/trước checkpoint đầu và cách re-entry đúng invocation hoàn tất init mà không claim lại hoặc mở provider sớm. Không xóa fences cũ hoặc thay global campaign owner để mở fresh run.
2. Khi target tồn tại, xác minh config/bundle/source-contract/target/input identity và quyền writer hiện tại. Chỉ run ID giống là không đủ. Invocation khác phải bị chặn; chính invocation được nền tảng reschedule mới có thể vào nhánh restore theo bằng chứng runtime.
3. Restore latest **sealed** checkpoint vào scratch mới. File/generation chưa publication đầy đủ không được dùng. Cần writer fencing/epoch được enforce ở đường ghi và provider effects, hoặc chứng cứ lifecycle đủ mạnh rằng old attempt đã terminal và không thể quay lại; một snapshot “không thấy active” không đủ. Kiểm/test worker cũ ngủ rồi thức lại phải không được ghi hoặc tạo effect mới. Cơ chế epoch check rồi spawn rời rạc còn race phải được phân tích, không gọi nó là exactly-once. Nếu backend không có primitive/termination proof đủ mạnh thì chưa mở auto-reentry/provider. Không dùng kiểm tra Dict non-atomic như một bảo đảm compare-and-swap.
4. Terminal result hợp lệ đã tồn tại: trả kết quả đã lưu, không chạy model; terminal marker/owner release phải chịu được lặp sau crash.
5. Chưa terminal: reconcile effect/pending/action state theo bước2; restore cache/budget; ghi checkpoint boundary mới rồi mới cho provider tiếp tục.
6. Giữ lỗi/reservations và forensic evidence nếu không thể reconcile. Thông báo phải nói đang thiếu chứng cứ nào, không khuyên collect một parent đã terminal failure như thể nó sẽ tự chạy tiếp.

Với parent call hiện tại đã fail, không giả làm chính input đó bằng một submit mới. Chuẩn bị **child mới pin checkpoint** dưới owner B đang giữ và per-source-tip fence mới, sau khi đạt gates; old submission/fences/results giữ nguyên.

## 5. Phân công file và kiểm thử bắt buộc

| Vai trò | Phạm vi | Đầu ra/nghiệm thu |
|---|---|---|
| Main | Contract/architecture, actual-source evidence và acceptance; docs/operator plan | Chốt state machine, unknown route và accounting trước seal; không tự deploy/inference |
| implementer | Adapter/service phục hồi checkpoint mới; runtime/worker/cache wiring và operator liên quan khi cần | Ownership file rõ trước giao; không revert thay đổi người khác; không sửa source sealed snapshots hay branch seed13 ngoài integration cần thiết |
| tester_advanced | Read-only production, tests ở thư mục review/test riêng; actual-prefix replay và crash/state review | Không overlap files implementer; kiểm bản cuối sau triển khai, báo lệnh tái hiện và evidence |

Test phải chứng minh các trường hợp sau bằng fake provider + durable checkpoints, không chỉ mock trả success:

- Mất worker trước spawn; sau spawn nhưng trước persisted ID; đã lưu ID nhưng chưa return; đã có raw return nhưng chưa ledger receipt.
- Đã có receipt/action pending; crash trong action; action committed nhưng response chưa tới parent.
- Re-entry đúng invocation; invocation khác cùng run; cùng invocation nhưng config/tip khác; writer cũ vẫn active; grant/owner bị đổi; incomplete publication.
- Crash ngay sau atomic claim trước checkpoint/init; worker cũ thức lại sau khi writer mới đã nhận quyền; check→spawn race theo primitive thực tế; resolution replay khớp và resolution/proof xung đột.
- Completed terminal trả lại đúng saved result, không provider call, không double-release owner.
- Replay request13/repair event không lặp; imported source prefix không doublecount.
- Helper cache đã trả tiền dùng lại không inference; thiếu/mismatch journals/cache bị phát hiện; helper/controller/token caps không reset kể cả unknown.
- Context equality, source hashes/offsets/refs, phase A→B, schema/finish reason guard và payload/output caps giữ nguyên.

Tiêu chí phủ nhận đạt: local test pass nhưng chưa xác minh actual source; samecall restore pass nhưng bỏ unknown; hoặc cap đúng requests nhưng mất token reservation.

## 6. Bàn giao AG sau khi đạt gates

Chỉ seal bundle/plan mới khi actual-prefix gate và independent final review đạt. AG_RUN mới phải chứa exact hashes, operator commands, một successor submission và collect chính saved call; không dùng lại `cache/sbr2` submit hay thay nội dung sealed bundle982e… . Chỉ cập nhật CPU khi integration cần, không đổi GPU/model/reranker/chunk/phases.

Chưa có lệnh submit mới trong tài liệu này vì adapter gen412 và effect82 gate chưa đạt. Sau terminal thật mới evaluate/compare lineage B với A; báo cả original failure, continuation và unknown usage/cost, provider/transport/CPU latency. Nếu external evidence không đủ resolve effect82, báo rõ phần chưa biết và không trình bày kết quả partial thành hoàn thành hoặc tiết kiệm.
