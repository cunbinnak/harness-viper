# CONVENTIONS — {{PROJECT_NAME}}

> Quy ước CHUNG **cross-stack** (backend · web · bff · mobile · desktop).
> Idiom stack cụ thể (Lombok/JPA/MapStruct · React Query/Zod…) ở `.claude/skills/stack-<tên> §3` (bảng cấm cho reviewer ở `§review`).
> Bảo mật baseline ở `SECURITY.md`. **§3 error-envelope/header là DEFAULT** — project khác thì sửa file này + ghi `DECISIONS.md`.

## §1 Phân tầng & tách bạch
- Luồng đi qua tầng rõ: giao diện/controller → **nghiệp vụ/service** → dữ liệu. Business logic ở tầng nghiệp vụ, KHÔNG ở controller / component / mapper (luật thuần của một thực thể được đặt ở entity/domain — §9).
- **KHÔNG business logic ở FE** (tính giá/điểm/điều kiện → backend; hai nơi tính là lệch). Role-gate FE chỉ để UX, backend enforce.
- Data access gom một chỗ: BE qua repository (**chỉ một tầng** chạm DB) · FE qua tầng `api/` (không `fetch`/`axios` rải rác trong component).
- Ranh giới module theo `arch/<target>.md §4`. Logic sai tầng là lỗi, không phải phong cách.

## §2 Đặt tên & hằng số
- Theo ngôn ngữ nghiệp vụ, đúng thuật ngữ PRD (PRD gọi "lịch hẹn" → `appointment`, không chỗ `booking` chỗ `schedule`).
- KHÔNG magic string/number: route · key · role · status · error-code · topic → **constants/enum**, không rải rác.
- Tiếng Anh cho identifier · tiếng Việt cho hiển thị + comment.

## §3 Contract & API (BE↔FE)
- **KHÔNG invent** field / endpoint / op / error-code ngoài `arch §3 API` — thiếu contract → **blocker**, không tự đoán.
- Type/DTO bám spec. BE: **DTO ở biên, KHÔNG phơi entity nội bộ**. FE: type từ spec/codegen, không định nghĩa tay.
- Pagination/filter/sort theo contract **server** (không tự filter client nếu server đã định nghĩa).
- Đổi surface đã giao = **additive** (`BACKWARD-COMPAT.md`).
- JSON key **camelCase**. **Envelope** (default — cài đặt ở `stack-<tên>`): thành công `{ "code": "SUCCESS", "message", "timestamp", "data" }` (list: `data` = `PageResponse`) · lỗi `{ "code": <mã nghiệp vụ>, "message", "timestamp", "additionalData" }` (lỗi validate: `additionalData` = `[{ "field", "code" }]`) — BE trả **mã**, FE hiển thị theo mã · **status** đúng trường hợp (2xx/4xx/5xx theo `ErrorCode`, không ép 400) · **header** `X-Tenant-ID` (server đối chiếu với tenant trong token, không tin header — `SECURITY §3`) · `X-Request-ID` (mã truy vết xuyên service; log mang khoá **`traceId`** — tên header/khoá khai một nơi) · **versioning** `/v1`.

## §4 Xử lý lỗi
- KHÔNG nuốt lỗi (`catch` rỗng, catch rồi trả 200). Lỗi người dùng: tiếng Việt, nói **làm gì tiếp**, KHÔNG stack trace / lỗi thô. Lỗi hệ thống: log đủ ngữ cảnh (ai · làm gì · dữ liệu nào).
- Map lỗi **TẬP TRUNG** (BE: global handler · FE: error-code → message theo `ux`). FE: lỗi field hiện **gần field**, toast không thay field error.

## §5 Trạng thái & hành động
- Mọi màn fetch data xử đủ **loading · empty · error · success**. KHÔNG action "im lặng" (click phải có phản hồi: spinner/toast/inline/navigation).
- **Idempotency**: consumer / webhook / callback / job (BE) dedup theo id · FE **chống double-submit** (disable khi pending).
- **Confirm** hành động phá huỷ (xoá / huỷ / reset) nếu có nguy cơ mất dữ liệu. Hộp xác nhận nằm trong app (component của design system), không dùng hộp gốc của trình duyệt hay hệ điều hành (`alert` / `confirm` / `prompt` / `dialog`).

## §6 Comment (agent-first)
- Giải thích **VÌ SAO**, không WHAT (tên đã nói). Làm khác lẽ thường → ref: `// BR-… / ADR-… / FEAT-… AC-… / xem DECISIONS.md <ngày>`.
- KHÔNG authorship/date (git nhớ) · không để code chết dạng comment.

## §7 Git & phụ thuộc
- Commit nhỏ, message tiếng Việt thể chủ động. **Code lệch doc → theo PROTOCOL §3** (doc đóng băng sau khoá scope; ngoại lệ `amend-arch`: bổ sung `docs/arch` CÙNG commit với code khi kẹt luồng).
- Thêm thư viện = quyết định → `DECISIONS.md` nếu động kiến trúc / khó gỡ. Ưu tiên thứ có sẵn trong framework.

## §8 Test
- Test theo **HÀNH VI** (không theo hiện thực). Bug fix → **regression test**. Coverage ngưỡng theo kind (BE ~80% · web ~60%) — chi tiết ở stack skill.
- Test tích hợp chạy trên **cùng loại DB với production** (không DB nhúng thay thế) · thời gian trong test cố định qua đồng hồ tiêm được (§9).

## §9 Backend (mọi stack backend — Java/Go/Python…)
> Phần chung: nguyên tắc + dùng khi nào (không phụ thuộc ngôn ngữ). **Cài đặt cụ thể ở `stack-<tên> §3`** (Spring thêm `ref-backend-*`); lệnh soi ở `review-backend` (Python: `stack-python §review`).
- **Gốc theo nghiệp vụ, bên trong theo tầng**: boundary chia module theo nghiệp vụ, mỗi module giữ đủ tầng (API → service → repository). Service gánh nhiều lý do để sửa → **tách theo nhóm use case** thành nhiều service cùng tầng (vd ghi `EmployeeCommandService` · đọc `EmployeeQueryService` · vòng đời `LeaveLifecycleService`) — không tách theo kỹ thuật (`helpers` / `utils` / `service2`); service con nhận nhau qua constructor, không vòng. Luật nghiệp vụ thuần dùng chung nhiều use case (tính hạn · điều kiện; chuyển trạng thái — dòng riêng dưới) → một chỗ ở domain (`RequestRules` / method của entity), không chép lặp trong từng service.
- **Dấu hiệu thiết kế lệch → cách sửa** (chẩn đoán, không phải ngưỡng số): class gánh nhiều nhóm lý do để sửa → tách theo nhóm use case (dòng trên) · chuỗi `if/elif`/`switch` theo loại/mã mà thêm loại = thêm nhánh → bảng tra loại → handler · hàm dài gộp nhiều bước, sửa lỗi nào vá thêm nhánh đó → tách thành các bước/luật có tên, chạy lần lượt · service gọi thẳng hệ ngoài (HTTP · subprocess · SDK) → qua port/adapter tiêm được, test thay bản giả · interface dùng chéo module chỉ chứa thứ bên gọi cần. **Ngược lại**: không thêm interface/factory/strategy "để sau dễ mở rộng" khi chưa có lần đổi thật cần nó.
- **Gọi chéo module** (cùng boundary): chỉ qua **cửa công khai** của module sở hữu — interface + DTO và sự kiện (tên theo `stack-<tên> §3`) — không import/inject service · repository · entity/model · enum nội bộ của module khác, không đọc bảng của nhau. Cần đảo chiều phụ thuộc (tránh vòng) → interface đặt ở phần dùng chung, module sở hữu cài. Phần dùng chung (`shared` / `common`) chỉ chứa tiện ích · hạ tầng · interface đảo chiều — không chứa nghiệp vụ riêng của module nào. Khác boundary: chỉ HTTP/event (`arch/OVERVIEW §2`).
- **Test kiến trúc trong `make check`** (mọi stack backend): máy gác chiều tầng · gọi chéo module chỉ qua cửa công khai · query chỉ ở repository — đỏ ngay ở BUILD, không chờ review đọc ra. Dự án đang chạy bật luật mà đỏ hàng loạt → vi phạm cũ vào danh sách bỏ qua của công cụ + `DECISIONS` (mốc nền + wave trả nợ), vi phạm mới vẫn đỏ. Cài đặt ở `stack-<tên>`.
- **Chuyển trạng thái**: cặp trạng thái hợp lệ khai **một chỗ** ở domain; mọi thao tác đổi trạng thái kiểm trạng thái nguồn qua đó — sai → lỗi nghiệp vụ mã riêng, không ghi đè im lặng.
- **Ghi đồng thời**: bản ghi nhiều người cùng sửa → khoá lạc quan (cột version), xung đột trả mã lỗi riêng (409) để giao diện báo tải lại · cộng/trừ số lượng (số dư, tồn) → câu `UPDATE` có điều kiện ở DB + kiểm số dòng, không đọc-tính-ghi trong code.
- **Gọi hệ ngoài & message**: timeout từ config · retry **chỉ lỗi tạm** (mạng · timeout · 5xx), có backoff + trần, chỉ cho thao tác idempotent; lỗi nghiệp vụ không retry · consumer hết lượt retry → hàng chết (DLT / bảng lỗi), không nuốt.
- **Truy vấn dữ liệu người dùng kèm chủ sở hữu/tenant lấy từ auth context** — không `findById` trần, không tin id/role/tenant client gửi (`SECURITY.md §3`).
- **Thời gian**: thời điểm lưu/truyền dạng UTC có múi giờ (không naive) · dữ liệu chỉ-ngày dùng kiểu ngày · múi giờ nghiệp vụ chỉ khi tính theo lịch/hiển thị · code nghiệp vụ nhận **đồng hồ tiêm được**, không gọi `now()` trần.
- **Migration additive** — không sửa migration đã apply; `NOT NULL` mới rollout an toàn; index cho field join/filter/sort.
- **Không N+1 / query không giới hạn** — list API phải **paginate**; lọc · sort (whitelist cột) · trang có trần đi qua **một khung tìm kiếm dùng lại** cho mọi danh sách, không viết riêng mỗi API.
- **Không external chậm trong DB transaction**; publish event **SAU commit**, không trước — event không được mất (tiền · trạng thái nơi khác dựa vào) → **outbox** (ghi cùng transaction, job gửi).
- **Phân loại hardcoded value**: constant · config/env · secret store · enum · i18n (bảng 4 loại + chỗ đặt: `stack-<tên> §3`). Secret: `SECURITY.md §1`, kể cả trong test.
