---
description: NEXT-WAVE — đóng wave (snapshot, KHÔNG reset) → rà lại + mở wave kế (loop engineering) → teardown khi hết
---
# /next-wave — Phase NEXT-WAVE

> **Lệnh này chạy khi AUTHORITY gọi — MAIN KHÔNG tự phát.** VERIFY xanh → MAIN báo kết quả rồi DỪNG chờ; đóng wave là quyết định **go/pivot/kill của Authority** (kể cả wave không khai metric). Đang chạy lệnh này mà không có lời gọi của Authority trong phiên = dừng lại, báo, chờ.
> Khép vòng: đóng wave hiện tại + mở wave kế. **KHÔNG reset gì** — chỉ snapshot theo wave (reset = mất trí nhớ giữa wave).
> **Loop engineering**: mở wave nào phải **rà lại kế hoạch wave đó đối chiếu KẾT QUẢ wave trước** (không chạy mù kế hoạch cũ).

**Việc ĐẦU TIÊN**: sửa `STATE.md` → `Phase hiện tại: NEXT-WAVE`.

## Bước 1 — Chốt kết quả wave vừa xong
- Xác nhận gate VERIFY xanh (wave khai SHIP: cả gate SHIP) — `next_wave.py` tự chạy lại và **TỪ CHỐI đóng** nếu đỏ.
  **Wave KHÔNG ĐẠT** mà Authority quyết vẫn đóng → 1 dòng `docs/DECISIONS.md` (loại `ý-Authority`, ghi rõ "KHÔNG ĐẠT" + lý do; script kiểm đúng hai điều này) · chuyển MỌI TC FAIL/BLOCKED + finding BLOCKER/MAJOR còn mở vào `ROADMAP §3` (cột Xử = `wave N+1`) · chạy script với `--accept-red=<DEC-id>`.
- Trình Authority **go / pivot / kill** — **LUÔN, không phụ thuộc metric**: wave có metric → so **số thật vs ngưỡng ghi TRƯỚC** (ở FEAT/ROADMAP), **KHÔNG chỉnh ngưỡng sau khi nhìn số**; wave không metric → vẫn phải có lời chốt của Authority mới đóng. Ghi kết quả → `docs/DECISIONS.md`.
- Gom vào `docs/ROADMAP.md §backlog` **TRƯỚC khi xoá trắng STATE** (không để mất) — mỗi dòng **mở đầu bằng mã finding / TC gốc** (gộp cùng mẫu thì ghi đủ mã; `next_wave.py` liệt kê mã `backlog` chưa có trong ROADMAP, gate NEXT-WAVE báo): amendment trong wave (luồng thiếu, scope mới) + **finding minor còn lại** ở §Findings + blocker treo + **TC `CHƯA CÓ QUY ĐỊNH`** (Authority đã quyết ở báo cáo VERIFY: thêm quy định → top-up bảng chính sách · không cần → ghi lý do).
- Ghi **bề mặt đã giao** của wave vừa đóng (API · bảng · event · format xuất) vào `docs/BACKWARD-COMPAT.md §1`. Làm ở MỌI wave, không chỉ wave có SHIP: sổ này là chỗ đối chiếu "chỉ được thêm" cho các wave sau và là đầu vào chọn regression (`specialist-testing`).
- **Rà lớp kiểm** (làm TRƯỚC Bước 2 — `next_wave.py --go` reset §Findings). Mục đích: wave sau review bắt được sớm hơn, ít lượt sửa hơn — lỗi chặn ở lớp càng sớm, VERIFY càng nhanh.
  1. **Số liệu**: chạy `python scripts/next_wave.py` (không `--go` = xem trước) → bảng theo nguồn (finding · fixed · bị bác · có từ trước · lượt sửa) + ứng viên lỗi lọt + xu hướng các wave. Đưa 1 dòng tóm tắt vào báo cáo go/pivot/kill. Một nguồn bị bác nhiều, hoặc lượt sửa tăng qua các wave → chỉnh ở bước 3 (`Đừng báo` / `Soi kỹ`).
  2. **Lỗi lọt** — CHỈ lấy thứ lớp review **không báo** mà lớp sau mới bắt (bug review đã báo rồi sửa = lớp kiểm làm đúng việc, không ghi gì): ứng viên script liệt kê (TC FAIL / chạy lại trong vòng sửa · TC cũ nguồn `R` · finding persona/dogfood BLOCKER/MAJOR) + lỗi Authority báo khi dùng thật sau SHIP. Mỗi ứng viên → mở `§Findings` của `reviewer`/`bug-hunter`: có báo chỗ này không? Có → bỏ qua. Không → lỗi lọt.
  3. **Gộp theo MẪU rồi ghi ở lớp RẺ nhất** — 1 mẫu 1 dòng, không phải 1 bug 1 dòng (10 bug cùng thiếu lọc tenant = 1 dòng); mẫu đã có trong KG → cập nhật dòng cũ (`lặp wave N`). Chọn chỗ theo thứ tự:
     (a) **máy bắt được** (lint · test chạy trong `make check` · grep) → thêm vào đó, KG KHÔNG ghi; ·
     (b) **bất biến khi code** → `knowledge-base/<target>.md §Invariants` (MAIN áp từ BUILD); ·
     (c) **chỉ người đọc code mới thấy** → `§Review-notes › Soi kỹ` (chỗ + cách soi).
     Kèm 1 dòng `§Failure-modes` có `lớp đáng bắt · đã chặn ở`. Finding bị **bác lặp lại cùng mẫu** (sai / cố ý) → `§Review-notes › Đừng báo` + lý do.
     Bài học đúng cho mọi dự án cùng stack → gắn `[chung]` ở đầu dòng KG, liệt kê trong báo cáo go/pivot/kill — **KHÔNG tự sửa `.claude/skills`** giữa dự án (người giữ khung gom vào `review-<kind>`).
  4. **Trần**: `§Review-notes` tối đa 15 dòng mỗi target (`compact.py` đếm, gate báo) — vượt thì gấp: gộp mẫu gần nhau · xoá mẫu đã có máy chặn · xoá mẫu 2 wave liền không lặp. Chi tiết từng bug vẫn nằm ở `archive/wave-N/`, KG chỉ giữ bản chắt.
  Sửa KG/test/lint ở đây → commit cùng archive ở Bước 2.
- Chạy `python scripts/compact.py` (chỉ đọc) xem `DECISIONS`, backlog và KG `§Review-notes` đã phình chưa. Nếu có thì gấp tay các dòng của wave đã đóng sang `archive/ledger/` (KG: gấp tại chỗ theo trần ở trên).

## Bước 2 — Snapshot + reset wave-scoped: **CHẠY `python scripts/next_wave.py --go`**
Script làm trọn: copy HẾT vào `archive/wave-N/` · dựng lại gate BUILD/VERIFY/SHIP/NEXT-WAVE + 3 log từ `templates/TEMPLATE.state.md` · `Wave: N+1` · `Phases wave này` từ ROADMAP §1 · từ chối nếu wave đã đóng hoặc gate VERIFY (+ SHIP nếu khai) còn đỏ (trừ `--accept-red=<DEC-id>`, Bước 1). **CẤM làm tay** (chép archive tay, sửa tay dòng `Wave`) — đóng tay từng bỏ sót reset: ô VERIFY wave cũ còn `[x]` → gate wave mới "xanh" mà chưa dogfood. Xong → **`git add archive/wave-N STATE.md && git commit`** (archive chưa commit = snapshot có thể mất). Authority nói "đóng wave" trong chat → vẫn chạy lệnh này, không tự đóng.
Nội dung snapshot `archive/wave-N/` — **chép HẾT, không chọn lọc** ("chép doc nào" là phán đoán sẽ mục): `STATE.md` (gate + logs + kết luận QC) ·
`tracking/wave-N/` · **toàn bộ `docs/`** (FEAT · arch · mockup · bảng chính sách · DECISIONS · BACKWARD-COMPAT…) — bản đã giao nằm nguyên ở đây. Từ đây **BẤT BIẾN — là hợp đồng**.
- **`archive/wave-N/` tồn tại = cờ "wave đã đóng"** → có rồi thì TỪ CHỐI đóng lại (đóng 2 lần = ghi đè, mất vết).
- **Shipped surface** (test-cases PASS + `arch §API`) = hợp đồng wave sau phải giữ → wave sau **chỉ THÊM** (additive), ghi vào `docs/BACKWARD-COMPAT.md §1` (sổ tích luỹ, **không wave nào xoá**).

## Bước 3 — Dọn rác (luật #9)
- **Còn wave** → `docker compose stop` (**giữ image + volume** để wave sau khởi động nhanh, chỉ target mới/đổi build lại).
- **Hết wave** → `docker compose down --volumes`.
- Dọn build artifact tạm + screenshot/trace Playwright còn sót.

## Bước 4 — Mở wave kế HAY teardown

**Còn wave trong `docs/ROADMAP.md`:**
1. **RÀ LẠI kế hoạch wave kế** (loop engineering — bắt buộc): đọc **đủ nguồn** — kết quả wave (test-cases + metric) + `§backlog` + finding/blocker treo →
   **định đoạt RÕ TỪNG item**: `xếp wave N+1` / `hoãn (ghi lý do)` / `bỏ (ghi lý do)` — **không item nào lửng lơ** (chống backlog trôi) →
   chỉnh ROADMAP wave kế nếu lệch (**phần bù chen vào wave kế, tính năng đã xếp lùi ra sau — không dồn ra cuối**) →
   ghi dòng `điều chỉnh khi mở` nếu có đổi → **stamp `<ngày ISO>` vào ô `Rà lại` của wave N+1** (ROADMAP §1).
   *(Gate `wave_reviewed` ở `/build` đòi ô này đã điền — còn trống = chạy mù, không cho code.)*
2. **`BACKWARD-COMPAT.md §3`** (checklist rà mỗi wave): `next_wave.py` đã bỏ tick giúp bạn để wave mới rà lại, không làm tay. **§1 (sổ hợp đồng) KHÔNG đụng** — surface wave 1 giao vẫn là hợp đồng ở wave 9.
3. Phần **wave-scoped** của `STATE.md` (gate BUILD/VERIFY/SHIP · `§Findings` · log · `Wave`) đã được `next_wave.py` reset ở Bước 2 — **không làm tay**.
4. **Amendment thành hiện thực** (đây là điểm định tuyến của "sửa doc = wave sau" — PROTOCOL §3):
   > **Nối từ mục 1 — luật cứng**: item backlog tag `nghi thiếu AC` hoặc cần mockup/màn mới, **xếp vào wave nào** (kể cả wave làm mịn UI-only) → **BẮT BUỘC `/document` top-up TRƯỚC `/build` wave đó** — không được đi nhánh "chỉ đổi thứ tự". Gate BUILD chặn bằng máy (`pending_topup` + `missing_wave_mockups`). Ghi 1 dòng ROADMAP §2 *"đường đã chọn + lý do"* cho wave kế.
   - **Chỉ đổi thứ tự / phạm vi wave** (không đổi nội dung FEAT) → đã chỉnh ROADMAP ở 4.1 → `/build <N+1>`.
   - **Wave kế có màn UI chưa dựng mockup** (SCREEN-MAP đã khai từ DOCUMENT, mockup để trống — mockup dựng theo wave) →
     `/document` top-up: dựng mockup các màn in-scope wave kế **từ token đã chốt** → **Authority chốt mockup wave đó** → `/build`.
     > **BẮT BUỘC — gate BUILD chặn bằng máy** (`missing_wave_mockups`): mọi màn UI in-scope wave kế phải có file mockup TỒN TẠI + SCREEN-MAP row trỏ đúng `.html`. Thiếu = gate đỏ, KHÔNG được `/build` — không tự ý đẩy thẳng sang BUILD/đóng wave khi mockup còn trống (đây là lỗ đã gặp: skip rà mockup, code chay theo màn không có bản chốt).
   - **Cần FEAT / arch / capability MỚI hoặc SỬA** → `/document` (top-up): re-enter DOCUMENT → sửa **docs SỐNG** (`docs/`)
     theo `§backlog` → re-challenge → **Authority duyệt lại = re-lock scope** (đóng vòng quay lại — không để scope kẹt ở trạng thái chưa khoá).
     · Docs đã ship ở `archive/` **BẤT BIẾN** — chỉ sửa `docs/` sống. · Đổi surface đã giao phải **additive** (BACKWARD-COMPAT §1).
     Xong `/document` → `/build`.

**Hết wave trong ROADMAP:**
- Teardown toàn bộ: `docker compose down --volumes` + dọn build artifact. Báo: **dự án xong**.
- Muốn tăng trưởng tiếp (feature mới) → `/document` top-up (đọc `§backlog`) mở kế hoạch wave mới.

## Bước cuối — Chốt
`python scripts/gate.py` (NEXT-WAVE) xanh — `archive/wave-N` đã commit · backlog định đoạt hết · wave kế đã stamp `Rà lại` (gate còn BÁO nếu có ứng viên lỗi lọt mà KG không đổi, hoặc `§Review-notes` vượt trần) → gợi ý `/build` (hoặc `/document` top-up theo 4.4). Hết wave → báo dự án xong.

## Ranh giới
- **KHÔNG reset `docs/`** — chỉ snapshot + xoá phần wave-scoped của STATE. Docs sống giữ nguyên (trí nhớ qua wave).
- **KHÔNG sửa tay / xoá `archive/`** — wave đã đóng bất biến; xoá = mất cờ "đã đóng".
- **KHÔNG bỏ qua RÀ LẠI** để mở wave cho nhanh — chạy mù kế hoạch cũ là đúng cái loop engineering chống.
- Chỉ được phá legacy wave trước nếu ROADMAP wave kế khai `legacy được phép phá` (nếu không → `guard_bc` chặn ở SHIP).
- KHÔNG đóng wave khi gate VERIFY còn đỏ — trừ Authority quyết (dòng DECISIONS + phần đỏ sang backlog wave kế, `--accept-red`).
