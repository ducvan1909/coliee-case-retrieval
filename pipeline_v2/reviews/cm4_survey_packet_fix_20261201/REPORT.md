# Hậu kiểm A/B và sửa lỗi chuyển survey packet — 01/12/2026

Arm B đã failure vì lỗi bookkeeping trong phần multi-span do Codex triển khai. Model trả lời request 13 thành công; host không thực thi được action vì context replay khác manifest đã freeze. Đã xác nhận độc lập bằng code cùng hash với bundle thật và tái hiện local trước sửa. Đã sửa local, không sửa lịch sử run, không gọi Modal, không mở khóa owner/grants và chưa triển khai đường continuation.

## 1. Kết quả A/B có thể kết luận

Đã đọc báo cáo AG tại `C:/Users/ducva/.gemini/antigravity/brain/63910777-413a-494d-aace-9c87f4b3e4dd/cm4_survey_ab_report.md` và đối chiếu trực tiếp saved results/evaluation trong repo. [audit_results.json](audit_results.json) xác minh hashes result/terminal review với provenance; nguyên văn A xác nhận 35 proposition/signal anchors của A và 18 của B. Đây là kiểm nguồn, không adjudicate tính đúng pháp lý của quyết định. Không có full ledger/manifest request 13 từ cloud để replay nguyên run tại local; phần đó trong báo cáo AG chưa được Main tự restore.

| Chỉ số | A | B | Cách hiểu |
| --- | --- | --- | --- |
| Status | partial, error null | failure, HarnessError | B hỏng host, không phải câu trả lời model bị reject vì schema/token cap. |
| Requests toàn run | 397 | 13 | Không so số này thành mức tiết kiệm, vì B chưa tới retrieval. |
| Requests survey | 38 | 13 | B chỉ assessed 37,4% source domain. |
| Input tokens survey | 212.400 | 79.473 | Cùng pha nhưng coverage khác; chưa chứng minh giảm token. |
| Assessed/source-domain bytes | 12.666/12.790 | 4.783/12.790 | A thiếu 124 byte; B thiếu 8.007 byte. Raw file có 13.312 byte, khác domain paragraph. |
| Needs approved/searched | 15 searched | 16 approved | B ưu tiên vùng nhiều viện dẫn, nhưng có khả năng tạo thêm needs/queries; cần kiểm redundancy và coverage trước kết luận. |
| Helpers embed/rerank | 15/15 | 0/0 | B chưa có retrieval, không có bằng chứng reranker hoặc retrieval của B tốt/xấu hơn. |
| Selection | 1 TP, 2 FP; F1 quan sát 0,2857 | chưa có selection | F1 quan sát 0 của B là output failure trước retrieval; không phải đánh giá chất lượng thuật toán. |

A tái hiện baseline cũ: 15 query đã hoàn tất workflow, không còn pending pairs, nhưng còn thiếu source coverage và semantic unresolved. B có 13 successful receipts/12 actions, token known; request 13 đã tốn inference nhưng action chưa được thực thi. Không gửi lại request 13 chỉ để lấy cùng câu trả lời.

Tín hiệu tích cực là các anchors nguồn thật giữ liền câu `risk s` ở [21], reporter `D.L` ở [25] và `Imm. L.R.` ở [17]. Đây là bằng chứng sửa ranh giới, chưa chứng minh attribution/needs đúng hoặc recall/F1 tăng. Giữa 13 gate chung có 5 thay đổi decision. Đặc biệt B loại câu `[11225,11334)` với lý do không có specific authority ngay trong span: lý do này lệch tiêu chí cho phép tìm nguồn dù không có citation tường minh. Tuy nhiên chưa được gọi là bỏ sót một án B, vì có thể source đó đã được need khác bao phủ.

Các hậu tố `(Emphasis added.)`/`[Emphasis added.]` không luôn chỉ là định dạng: đoạn `[9855,9918)` còn có marker viện dẫn phía sau. Cần kiểm supports/attribution có giữ phần này cho quote liên quan trước khi coi việc tách thành gate screened là vô hại. Không tự đổi splitter hay semantic policy trong bản sửa lần này.

## 2. Một nhận định trong báo cáo cần điều chỉnh

`blocked_items:16 / invalid_current_permit` không tự chứng minh 16 needs hỏng. `cm4_gpu_schedule.core.freeze` dùng `survey_policy.permit`; hàm này trả None khi còn phase survey/chưa có closure. B vẫn ở survey khi crash, nên đây là guard không cho tìm B sớm. Root cause là context mismatch, không phải nhãn permit này. Khi có continuation, chỉ kiểm permit sau closure phù hợp; không bypass để chạy retrieval từ các needs chưa được duyệt đóng survey.

Không so p50/average toàn run A với survey-only B để kết luận B chậm hơn. Provider average riêng survey khoảng 20,14 giây/request ở A và 19,90 ở B; còn khác văn bản/coverage và cold start. Các khoảng first-admission→last-receipt của những pha rải rác có thể overlap, không được cộng thành tổng wall time.

## 3. Root cause và bản sửa

Trong một lần `prepare`, hết packet cũ thì `_resume_survey_packet` tạo delta xóa `survey_packet_pending=[]`; host dùng delta đó để dựng đúng manifest. Sau đó `_next_survey_read` tạo delta cho vùng mới nhưng không có key pending. Biến `auto_query_view` bị thay bằng delta cuối, nên admission event không ghi thao tác clear trước đó. Replay admission giữ pending cũ và fail guard `context == manifest['context']` trước `action_started`.

[repro_before_canonical.json](repro_before_canonical.json) tái hiện bằng fixture cơ học, không phải ví dụ pháp lý: engine hash bằng hash engine trong sealed bundle `adb4c2465cf4a340f922b0b2`; so với manifest JSON đã ghi xuống đĩa, **key lệch duy nhất là `survey_packet_pending`**. Artifact `repro_before.json` là phép so in-memory ban đầu, còn khác tuple/list ở query record; không dùng khác biệt serialization đó làm root-cause evidence.

Đã sửa `context_manager_v2/engine.py`: cộng dồn navigation deltas theo đúng thứ tự ở context-request, packet-resume, explicit-fit, automatic-read và fallback-fit. Delta sau ghi đè các key nó chủ động thay; key clear của bước trước vẫn được ghi vào admission. Giữ nguyên context equality guard, nguồn/hash/offsets, model/schema, caps và semantic policy. Không chỉ thêm riêng key vào một producer rồi để lỗi mất delta ở producer khác.

Test mới kiểm:

- Hoàn tất 2 peers trong một batch → packet kế một window → admission/replay/restored context bằng frozen manifest → thực thi action kế tiếp và coverage đầy đủ.
- Packet hoàn tất được thay bởi packet multi mới, giữ đúng windows và decisions.
- Context drift không liên quan vẫn bị guard chặn, không ghi assessed giả.

Test trước đây có chuẩn bị window tiếp theo nhưng không thực thi action sau bước clear packet này, nên lọt lỗi. Broad regression cũng phát hiện test operator dựa vào HOME thật: sau khi live A/B có admission, test không còn isolated. Đã sửa riêng test dùng HOME tạm; không chỉnh admission hay nới production guards. Lần kiểm đầu và failure được giữ trong `validation_attempt1.*`.

Kết quả code cuối nằm ở [validation.json](validation.json)/[validation.log](validation.log), network bị cấm. Reviewer độc lập trong chat chưa khả dụng do usage limit trước đó; Main kiểm local. Không coi tests là full cloud replay hoặc semantic PASS.

Lần cuối: **158 tests, 0 failure, 0 error, 2 skip entries**, runner **82,60 giây**, 0 network connect attempts và 0 inference/deploy mới.

## 4. Hướng tiếp tục và ranh giới hiện tại

Giữ nguyên B failed result, successful receipt 13, original manifest/ledger, owners/grants và failed-run cost. Không clear global owner để gọi lại old `submit --arm B`; không reseal bundle cũ. Working tree đã đổi code nên old `run inspect` từ chối hash là đúng.

Nếu tiếp tục B, đường phù hợp là kiểm checkpoint terminal/manifest/request-result/action tail thực rồi làm continuation có provenance: sửa duy nhất lỗi navigation replay trong child, thực thi pending action 13 từ reply đã lưu trước khi cho model gọi tiếp. Trước đó phải xác nhận không có in-flight provider/unknown effect và kết quả context/coverage đúng. Không được tự sửa lại quyết định model hoặc mark vùng chưa assessed thành complete.

Budget cũ B giữ nguyên: đã tiêu 13 controller requests nên còn tối đa **1.096 requests**; 12 actions đã thực thi nên còn **1.097 action slots** trước khi thực thi pending action 13; helpers còn 23 embed/24 rerank. Tính cả 79.473 input/2.222 output đã tiêu vào tổng recovered B, không xóa chi phí failure. Hiện **chưa có bundle/plan/lệnh AG mới cho continuation**, chưa thực hiện owner transfer và không tự cấp một fresh allowance khác.

Đây là sửa host và đánh giá báo cáo, không phải nghiệm thu thành công thí nghiệm A/B. Chưa có kết quả B hoàn chỉnh để chốt tiết kiệm token, phát hiện đủ needs hoặc chất lượng COLIEE.
