# P1.1a — Kiểm tra tương thích đầu vào trước khi AG đo

**Kết luận: BLOCKED_FOR_HISTORICAL_USE tại `223c1b61ab350d3e7f4f2dba7a68c2b5aeb07f04`.** Công cụ đã đạt kiểm fixture/mock, nhưng chưa có đường CLI từ artifact production đến một replay tương thích. Cần builder **và adapter runtime offline**; chỉ gom file và điền `replay.json` không giải quyết các bất tương thích dưới đây. Đây là kết luận về giao diện và đầu vào, không phải audit hiệu năng hay kết quả replay lịch sử.

Ngày kiểm: 24/12/2026, khoảng 17:22 giờ Việt Nam. Nhánh `codex/p11-context-profiling`, tiếp tục từ đúng commit bàn giao. Main và tester_advanced đọc độc lập code/schema. Không tạo bundle lịch sử, không dựng Engine, không chạy prepare/profiling, không gọi inference/retrieval/deploy, không sửa production hoặc B2.

## 1. Phạm vi bằng chứng đã đọc

- README, AG_HANDOFF, `replay.schema.json`, `replay.py`, `measurement.py`, CLI tại commit trên; constructor production, transport, source tools, reducer, budget/cache hooks và guard invocation.
- Metadata `RUN.json`, `cases/0001-024310/PLAN.json` của `<PRIMARY_REPO>/cache/cm4-runs/selected10-evidencefix-20261213/`; schema SQLite và **chỉ hai event đầu** của query case này; manifest và tên khóa payload tương ứng. Không xuất nội dung án, prompt hoặc credential.
- Chỉ inventory file/thư mục PLAN/ledger/manifests/request payloads/trace/checkpoints/waves và sidecar của bốn query case đã nằm trong danh sách AG: `0001-024310`, `0002-053591`, `0003-016438`, `0004-038947`. Các thư mục artifact đó hiện diện; không thấy `-wal`/`-journal` tại lúc kiểm. Đây không phải xác minh đầy đủ checksum hay tính hoàn chỉnh mọi record.
- Một dòng checkpoint đầu và năm dòng trace đầu để xem schema. Checkpoint chỉ có `reason`, `time`; trace có liên kết ledger/prefix và guard metadata. Một request folder có `attempt.json` và `response.json`.
- Đọc `cm4_p11_context_ag_20261224/SAMPLE_LIST.json` và `BASELINE_RECONCILIATION.md` đã có. Không chọn/thay mẫu, không chạy lại audit 203 pins hoặc thống kê trace của AG. AG báo source pins khớp `a250c887cd636630c6b33bcf67c2e17d1c06d528`; dùng đó làm revision ứng viên cần builder xác minh. `git show` tại revision này xác nhận các blocker selector, budget/cache hooks, OpenRouter contract và class-sensitive tools đã tồn tại ở code lịch sử.

Ví dụ định danh đối chiếu giao diện: query case `024310.txt`, ledger seq 2 `request_admitted`, request ID `fcad4d3020c803aafefc213a54ecdb7ba173ce79885cdcee9bf162ce4a30465a`; manifest `work/native/session/manifests/fcad4d3020c803aafefc213a54ecdb7ba173ce79885cdcee9bf162ce4a30465a.json`. Không chạy lại request này. Ledger có `cm_context`, `cm_prompt_spec`, payload và manifest hash; manifest có context/schema/handles/coverage/excerpts, code/counter binding và `source_revision` là **digest prefix event**, không phải Git SHA.

## 2. Quy tắc phân loại

- **AVAILABLE**: trường/artifact được quan sát trực tiếp trong phạm vi trên. Không đồng nghĩa đã xác minh toàn bộ lịch sử.
- **DERIVABLE_WITH_PROVENANCE**: có thể ánh xạ hoặc tính xác định từ artifact gốc + code đúng revision, phải lưu nguồn, JSON pointer/seq, hash và phép biến đổi.
- **MISSING**: chưa có dữ liệu/recording hoặc chưa có contract biểu diễn cần thiết; không được tự đặt mặc định rồi công nhận tương đương.
- **INCOMPATIBLE**: dữ liệu có thể tồn tại nhưng interface/codec/semantics hiện tại không thể dùng đúng production. Builder đóng gói thuần túy không sửa được.

Phân loại bên dưới là từng thành phần hợp đồng. Khi dữ liệu và consumer có trạng thái khác nhau, chúng được tách thành hai dòng để không đánh đồng thiếu artifact với thiếu code.

## 3. Toàn bộ nhóm trường bundle bắt buộc và nguồn

| Trường/nhóm | Phân loại | Nguồn và điều kiện |
|---|---|---|
| `version`, `adapter`, `purpose` | AVAILABLE | Constants/schema của toolkit; historical phải là `recorded_engine` / `historical_replay`, không đổi sang fixture để vượt gate. |
| `source_revision` (Git SHA đầy đủ) | DERIVABLE_WITH_PROVENANCE | RUN/PLAN source pins + Git tree + lineage; RUN quan sát không có Git SHA trực tiếp. Báo cáo AG chỉ là ứng viên ánh xạ, không thay gate. Header có thể kế thừa binding cũ; không lấy tên run hoặc base tooling làm runtime SHA. |
| `runtime_files` | DERIVABLE_WITH_PROVENANCE | Toolkit đòi **mọi tracked Python dưới pipeline_v2**, trừ toolkit; RUN có 203 source pins theo closure, không phải cùng miền. Phải bổ sung inventory từ đúng Git revision/checkout, đối chiếu pins trong miền gốc; không mở rộng tuyên bố pins đã seal. |
| `events` / SQLite table `events(seq INTEGER PRIMARY KEY, record BLOB)` | AVAILABLE | Schema khớp loader; giữ nguyên record và seq. Với SQLite phải dùng bản sao đóng/checkpointed, không có WAL/journal chưa bound; công cụ không checkpoint nguồn. |
| JSON events nếu cần export | DERIVABLE_WITH_PROVENANCE | Thêm seq từ cột SQLite theo codec Ledger.read; giữ nguyên giá trị record, thứ tự và hash canonical. Không cắt payload/provenance để giảm kích thước. |
| `artifacts` (đường tương đối + SHA-256) | DERIVABLE_WITH_PROVENANCE | Inventory có file, builder mới copy/hash và gắn provenance được; không phải artifact có sẵn dạng bundle. Phải có mọi asset được adapter dùng, không chỉ manifest kế tiếp. |
| `constructor.identity`, `constructor.config`, `constructor.controller_budget` | AVAILABLE | Header `config.identity`, `config.m6.config`, `config.budget`; PLAN.settings đối chiếu. Unlimited null được codec hiện tại hỗ trợ; không ép thành cap hữu hạn. |
| `constructor.initial_observation`, `constructor.query_excerpt` | DERIVABLE_WITH_PROVENANCE | Header `initial_result`, `full_query` + codecs SourceExcerpt/ToolResult; `ref`/`source_hashes` là trường record dẫn xuất, không đưa nhầm vào dataclass. Phải kiểm normalization bằng header gốc. |
| `raw_sources` và bytes query case/candidate case | DERIVABLE_WITH_PROVENANCE | Raw query file quan sát có mặt và nằm trong PLAN.manifest.files. Tập candidate case lấy từ **prefix**/evidence và các reads adapter cần, đối chiếu từng hash/offset. Chưa kiểm toàn corpus. Không dùng excerpts thay raw bị thiếu. |
| `constructor.input_policy` kwargs | DERIVABLE_WITH_PROVENANCE | PLAN.options + đúng runner revision: catalog, instruction, survey/citation/source contracts, evidence continuity, integrity policy và default lịch sử. Header chỉ lưu fingerprint nên không đủ tự giải mã kwargs. |
| `counter.model_profile`, `tokenizer_dir`, hai asset pins | AVAILABLE | PLAN.effective_controller/settings; tokenizer.json và chat_template.jinja local hiện diện, pins có trong manifest/effective controller. Chưa rehash/load tokenizer trong đợt kiểm này. |
| `counter.instructions` | DERIVABLE_WITH_PROVENANCE | Hàm citation instructions tại đúng revision + policy chọn bởi runner; cm_prompt_spec.instructions là instruction **theo phase đã freeze**, không mặc nhiên là transport base instructions. |
| `counter.tokenizer_fingerprint`, `counter.prompt_fingerprint` | AVAILABLE | Header identity; cm_prompt_spec có tokenizer binding; PLAN chứa transport/API public settings. Phiên bản tokenizers/Jinja lịch sử không thể suy ngược từ digest; nếu môi trường không tái tạo đúng thì phải BLOCKED. |
| Consumer `counter.mode=local_qwen` / frozen prompt | **INCOMPATIBLE** | setup_counter chỉ tạo ProfiledQwenTransport; production là OpenRouter, bọc API vào prompt fingerprint, frozen version và transport fingerprint khác. Assets giống nhau không khắc phục. |
| `counter.values` nếu chọn recorded counting | **MISSING** | Final admitted token count/attempt local estimate không phải toàn bộ inputs/counts của các lần fit/map/tokenize trung gian. InputPolicy hiện còn từ chối recorded counter thay native tokenizer. Không thể điền một final count cho mọi call. |
| `constructor.tools` metadata, raw/navigation/query-tree structure | DERIVABLE_WITH_PROVENANCE | Header tools binding/initial observation, raw nguồn và navigation assets đã pin + đúng MapFirst constructor. Query tree đầy đủ không nằm trong một payload. |
| `constructor.tools.methods` per-call recordings đúng định dạng hiện tại | **MISSING** | Ledger/action results không phải transcript tất cả calls nội bộ của prepare, các fit attempts, registry và reader previews. Không được bịa các signatures/return values. |
| Consumer `RecordedObject` thay production MapFirstQueryTools | **INCOMPATIBLE** | Mất isinstance branches; raw RunState/bytes args không JSON-serializable qua fingerprint trực tiếp. Tồn tại đủ dữ liệu không làm proxy này thành native tools. |
| `selector`, `dual_search`, `hybrid_search`, callback continuation executable | **INCOMPATIBLE** | Fingerprints/config/lineage có thể derive; JSON codec không dựng được các callable/native object contracts. Hai boolean engine attributes không thay thế được callback/hook. |
| `boundaries[].prefix`, prefix_sha256, position | DERIVABLE_WITH_PROVENANCE | Resolve **full request ID** đến request_admitted.seq, cutoff trước admission; chứng minh trạng thái sạch/no pending bằng reducer cùng revision. Không ghép turn/compile bằng vị trí hoặc req-prefix nếu chưa unique. |
| `boundaries[].proof.event_sha256`, proof.manifest | DERIVABLE_WITH_PROVENANCE | Next admission và manifest gốc có mặt trong ví dụ đã kiểm; gắn hash+request ID+payload+prefix. Phải kiểm riêng từng boundary AG cung cấp. |
| `boundaries[].phase`, `mode` | DERIVABLE_WITH_PROVENANCE | Trạng thái **trước** prepare + guard/trace liên kết rõ. Không lấy nguyên context sau prepare hay tự đồng nhất results=mọi Retrieval, query=mọi Survey. Runtime labels phải đối chiếu. |
| Outcome/context/schema/refs/spans/permissions/menu để so output | AVAILABLE | Next admission + captured manifest/payload có đủ nhóm trường trong ví dụ; dùng để kiểm sau replay, không làm seed preturn. |
| Boundary cho compile không admission, unfit, generation pause | **INCOMPATIBLE** | Historical proof hiện chỉ nhận next_admission; fixture_checkpoint chỉ cho synthetic. Trace occurrence không tự cung cấp preturn snapshot. Cần contract riêng hoặc loại với lý do; không ép ghép request tiếp theo. |
| `progress_warning`, survey recovery span của lần gọi | **MISSING** | Replay không có invocation field và luôn bỏ argument. Nguồn có thể derive có điều kiện từ trace guard/payload phản hồi + đúng guard code; chưa được resolve/kiểm cho từng boundary, không mặc định None. |
| Budget/cache visibility hooks | **INCOMPATIBLE** | Dữ liệu caps/receipts/cache files có thể có, nhưng build_engine không cài các wrapper production, bỏ computation trong prepare và đổi quyền/menu/admission. |
| Cache readiness theo cutoff, STOP và trạng thái tệp ngoài ledger | **MISSING** | Final wave/result presence không chứng minh visibility ở thời điểm prefix. Cần timeline/proof chấp nhận từng result và trạng thái stop; nếu không có thì boundary không chứng nhận được. |
| In-process warm caches/guard history/OS-process residency nguyên bản | **MISSING** | Không có snapshot preturn trong checkpoint reason/time. Một warmup của toolkit là chế độ replay kiểm soát, không phải khôi phục nguyên process lịch sử. |

`seq`/prefix digest và Git revision là hai miền riêng. Bảng trên không công nhận dữ liệu mới suy ra từ gold, chất lượng pháp lý hoặc kết quả provider.

### Ánh xạ đầy đủ tham số Engine cho builder tương lai

Các trường primitive sau không được bỏ theo default hiện tại; phải dùng **giá trị lịch sử đã bind**, kể cả khi bằng default. Đây là danh mục của chữ ký Engine tại revision đã kiểm, ngoài những object/hook nêu trên.

| Tham số | Phân loại | Ánh xạ |
|---|---|---|
| `directory` | DERIVABLE_WITH_PROVENANCE | Do isolation tạo scratch/session; không trỏ Engine vào nguồn. |
| `identity`, `config`, `controller_budget` | AVAILABLE | Header như bảng trên. |
| `count_tokens`, `raw_reader` | DERIVABLE_WITH_PROVENANCE | Do adapter local đúng transport và raw pinned cung cấp; không deserialize callable tùy ý. Consumer transport hiện INCOMPATIBLE như đã nêu. |
| `tools`, `hybrid_search`, `dual_search`, `selector` | INCOMPATIBLE | Cần adapter native/allowlist riêng; không dùng JSON defaults/proxy chung. |
| `initial_observation`, `query_excerpt`, `embedding_profile` | DERIVABLE_WITH_PROVENANCE | Header typed records; profile từ manifest retrieval assets và construction đúng runner. |
| `counter_binding`, `page_size` | AVAILABLE | Header cm23; counter_binding không được tính lại bằng fingerprint Modal sai transport. |
| `execution_mode`, `run_binding`, `gate_enabled`, `selector_fingerprint` | DERIVABLE_WITH_PROVENANCE | Runner lịch sử live, original local_plan, gate enabled; header selector fingerprint/PLAN đối chiếu. Không đổi live thành offline để tránh mismatch. Live flag không cấp quyền inference. |
| `loop_guard_mode`, `deterministic_candidate_paging` | DERIVABLE_WITH_PROVENANCE | PLAN options + code/default đúng epoch; candidate_navigation=manual không được đổi thành deterministic. |
| `input_policy` | DERIVABLE_WITH_PROVENANCE | Kwargs từ PLAN/runner; class thật, transport compatibility là gate riêng. |
| `survey_completion_policy`, `decision_contract`, `source_query_contract` | DERIVABLE_WITH_PROVENANCE | Options + runner + cm23; giữ exact protocol values. |
| `survey_read_order`, `survey_pack_mode`, `survey_boundary_policy`, `survey_priority_group_size`, `survey_max_primary_windows` | DERIVABLE_WITH_PROVENANCE | PLAN.options, survey_runtime_options và header.cm23.survey_runtime. |
| `query_source_context_policy`, `evidence_continuity_policy`, `survey_batch_locality`, `retrieval_policy` | DERIVABLE_WITH_PROVENANCE | PLAN.options và header.cm23, không dùng default mới. |
| `survey_integrity_policy`, `generation_recovery_policy`, `action_contract_enabled`, `grammar_compat_enabled` | DERIVABLE_WITH_PROVENANCE | PLAN.options + header/bindings và runner defaults đúng revision. |
| `identity_check_enabled`, `survey_first` (sau constructor) | DERIVABLE_WITH_PROVENANCE | Runner gắn True; toolkit có whitelist hai thuộc tính này. |
| `_continuation_authorization`, installed budget/cache wrappers | INCOMPATIBLE | PLAN.history_source có provenance nhưng codec/cơ chế cài lại thiếu. Không serial hóa mã Python tùy ý. |

## 4. Các blocker phải xử lý trước khi AG đo

1. **OpenRouter renderer/frozen contract khác Modal.** `replay.py:314` tạo ProfiledQwenTransport; `openrouter_qwen.py:36-55` bọc prompt fingerprint và thêm OpenRouter frozen version/transport binding. Với fingerprint lịch sử đúng, setup có thể dừng ngay; thay fingerprint để qua gate sẽ làm header/InputPolicy/full manifest sai.
2. **Native tools không thể thay bằng RecordedObject.** `query_options.py:97,127`, `m6.py:374` và `engine.py:384,459`: class identity ảnh hưởng menu/fit. `replay.py:259` hash args bằng JSON trong khi registry nhận RunState; RecordedObject cũng không có callable interface cho đối tượng dùng __call__. Đây là lỗi tương thích thiết kế đầu vào, không phải thiếu một file recording đơn lẻ.
3. **Thiếu work nằm trong production prepare.** `runner.py:419-420` cài install_controller_budget; wrapper `controller_budget.py:75-84` kiểm usage và duyệt receipts/requests. `build_engine` không cài. Manifest trùng cũng không chứng minh timing tương đương nếu wrapper bị bỏ.
4. **Thiếu quyền và readiness của cache đúng thời điểm.** `cache_bridge.py:426-443` thay dual/hybrid và source_gate.visible_permits. `CacheRegistry.ready():203` xét file tồn tại và bindings/closure, không tự ràng buộc mọi file theo ledger cutoff. Nạp cả waves cuối phiên có nguy cơ nhìn thấy kết quả tương lai.
5. **Thiếu invocation/recovery.** `live.py:484-490` truyền progress_warning; `measurement.py:104` chỉ truyền admit. Continuation callback tại runner:431/446/448 được Engine:3464 dùng ở pause/error gate; selector còn phải callable (m6.py:99). Cần allowlisted binding đúng code/proof, không bỏ qua vì request cuối có vẻ ready.
6. **Revision và ranh giới phải resolve bằng provenance.** Global source pins của run continuation không thay thế toàn bộ code/header lineage của mỗi boundary; không lấy admission.cm_context làm preturn và không ghép mọi compile với request tiếp theo. Toolkit hiện không hỗ trợ historical non-admitting boundaries.

## 5. Có dựng chính xác trạng thái trước Engine.prepare được không?

**Durable state: có khả năng dựng có điều kiện, chưa được thực thi/chứng nhận ở đợt này.** Với prefix đầy đủ, nguyên vẹn, đúng reducer revision/lineage và assets, RuntimeSnapshot/RunState có thể tái tạo state/context/index từ các event **trước** request_admitted. Phải replay context-repair/import events đúng validators. Header, PLAN và captured manifest có thể kiểm bindings. PLAN.inherited_state là mốc continuation, không phải snapshot tùy ý của mọi lượt.

**Không dùng manifest.context hoặc admission.cm_context của lượt đang đo để seed.** Engine.prepare tự thay working context, fit, đọc và sinh auto view trước admission; dùng đầu ra đó làm đầu vào sẽ nhìn trước kết quả và bỏ mất công việc cần đo. Manifest là đối chứng output sau khi chuẩn bị, không phải preturn dump.

**Exact original invocation/process state: chưa đủ.** Cần warning/guard outcome, installed wrappers, callback recovery và cache visibility đúng cutoff. Engine có các cache `_source_boundary_cache`, `_survey_priority_index`, `_survey_need_index` sống qua nhiều lượt; checkpoint chỉ reason/time không lưu residency. Toolkit hiện tạo Engine mới và warmup một lần. Có thể công bố controlled reconstructed-resume/steady replay sau khi sửa adapter, nhưng không gọi đó là exact historical live steady-state timing. OS cache/process coldness tiếp tục UNKNOWN.

Đối với lượt không admission hoặc thiếu manifest/cutoff proof, phải giữ excluded/BLOCKED với lý do; không tự dùng suffix để bù bằng chứng.

## 6. Chức năng còn thiếu và phạm vi tối thiểu đề xuất

**Cần bước bổ sung, nhưng chưa triển khai trong đợt này.** Đề xuất giới hạn ở một họ nguồn local OpenRouter đúng revision đã được AG chọn, và trước tiên chỉ nhận boundary có next admission + full manifest. Không mở campaign importer tổng quát.

1. **Source readiness CLI, không dựng Engine.** Nhận source-case root, full request ID/danh sách mẫu do AG cung cấp và isolated runtime checkout. Kiểm đường dẫn, pin domains, artifact closure, typed inputs, expected wrappers/transport, sidecars và từng boundary; xuất bảng bốn trạng thái cùng file/JSON pointer/seq/hash/revision/cutoff. Phát hiện blocker trước khi copy dữ liệu lớn. Không tự chọn query case, chạy profile, prepare campaign hay seal READY.
2. **Builder dữ liệu theo boundary.** Từ nguồn chỉ đọc, resolve full request IDs, xuất canonical prefix + expected manifest/payload riêng, copy raw/navigation/tokenizer/cache artifacts cần thiết với checksum/provenance. Ghi rõ công thức ánh xạ field và source epoch. Không lấy nguyên thư mục waves tương lai; cache thiếu visibility proof thì loại boundary. Không overwrite output đã tồn tại.
3. **Offline production-context adapter là điều kiện bắt buộc.** Renderer OpenRouter local giữ exact API/prompt/tokenizer/frozen bindings, network send bị chặn. Dựng native MapFirstQueryTools/QueryTree trên local pinned source/navigation và backend read-only tối thiểu, giữ class-sensitive semantics; không instantiate runner.runtime đầy đủ hoặc mở retrieval service. Giữ native deterministic computation bên trong prepare; recordings chỉ ở external boundary được nêu rõ.
4. **Allowlist policy/hook + invocation manifest.** Resolve selector đúng symbol/pin, budget/provider-usage wrapper, cache-visible-permits và continuation authorization bằng proof đúng source; mỗi boundary có progress_warning/recovery/stop/cache visibility evidence. Không eval/import arbitrary callable từ JSON. Unsupported proof/epoch phải fail closed.
5. **Hai loại chứng nhận độc lập.** (a) durable/output/admission parity, gồm đúng wrapper và input args; (b) điều kiện timing/cache của controlled replay. Không nhận nhãn original-live-equivalent khi thiếu transient state, dù payload bằng nhau. Phân biệt bare Engine method với installed production prepare wrapper nếu báo cả hai, không cộng trùng.
6. **Fixture acceptance trước khi bàn giao AG.** Fixture phải mô phỏng chính hình dạng production: unlimited config, OpenRouter frozen transport, native MapFirst tools, selector, budget/cache hooks, non-None warning và continuation proof; negative cutoff/future cache/wrong hash/missing source. Tái hiện bằng CLI hoàn toàn, không yêu cầu AG viết script. AG mới chịu việc builder/measurement trên nguồn thật sau khi nhận code được duyệt.

Tên CLI có thể là `check-source` và `build-bundle`; **chúng chưa tồn tại ở 223c1b6**, đây chỉ là thiết kế đề xuất. Giao diện đầu vào nên dùng full request ID thay turn index; phase/mode/cutoff do evidence xác minh. Chưa cần tự động checkout, migrate, reset state, chạm nguồn, gọi Qdrant/provider hoặc phục hồi mọi cache transient. Không cam kết dựng được các mốc đã thiếu provenance.

## 7. Quyết định bàn giao

AG chưa nên bắt đầu đo lịch sử với giả định chỉ thiếu thao tác tạo replay.json. Tiếp tục chuẩn bị provenance/mẫu đã có, giữ trạng thái **blocked by input/adapter compatibility** cho profiling. Chấp nhận fixture của P1.1a vẫn giữ nguyên trong phạm vi đã báo; readiness production chưa đạt. Cần người dùng giao phạm vi builder + adapter tối thiểu ở mục 6 trước khi triển khai.

Đợt này chỉ thêm báo cáo tương thích và checksum riêng; không sửa README/AG_HANDOFF/schema/runtime/builder hay checksum gói nghiệm thu trước. Không chạy audit lịch sử thay AG hoặc tải profiling cạnh tranh với B2. Tester_advanced kết luận cùng Main bằng review code/schema; không có kết quả benchmark mới.
