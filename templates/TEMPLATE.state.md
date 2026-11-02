# STATE — {{PROJECT_NAME}}

> Trạng thái sống. Người + agent cùng đọc/ghi. Đổi phase hoặc tick gate là cập nhật NGAY.
> Định nghĩa CHUẨN của phase + gate ở [PROTOCOL.md](PROTOCOL.md) — lệch nhau thì sửa chỗ này cho khớp.
> **Khung** (heading · chữ ô gate · trường đầu) = `templates/TEMPLATE.state.md` — `gate.py` soi khớp. Bằng chứng/ghi chú viết **dòng con dưới ô** hoặc vào log, KHÔNG sửa chữ ô, KHÔNG thêm đuôi vào heading.

```
Phase hiện tại  : DOCUMENT
Wave            : —            (DOCUMENT xong mới chia wave)
Đường vào       : —            (interview | intake — chốt ở DOCUMENT Bước 0;
                                nguồn sự thật = marker "NGUỒN: INTAKE" trong docs/INTERVIEW.md)
Stack           : —            (chốt ở DOCUMENT → docs/TECHSTACK.md)
Phases wave này : —            (khai khi mở wave: BUILD,VERIFY[,SHIP])
Môi trường dev/QA     : —   (local docker-compose — test/dogfood reset DB tự do, KHÔNG phải production)
Môi trường production : —   (nơi người dùng thật dùng; chưa có = —; KHÔNG khai trùng dev/QA)
```

> **Wave** = một lượt BUILD→VERIFY→(SHIP). Mở wave kế bằng `/next-wave` — KHÔNG reset, chỉ
> snapshot theo wave. DOCUMENT chạy 1 lần cho cả dự án (wave sau thiếu gì thì top-up).

---

## Gate

> Bản thao tác — checkbox tick tay khi đạt. `gate.py` đọc dòng "Phase hiện tại" rồi chấm đúng phase đó.
> BUILD / VERIFY / SHIP là **WAVE-SCOPED** (của wave đang mở); `/next-wave` snapshot rồi **dựng lại**
> phần này từ template cho wave kế. DOCUMENT tick **1 lần** cho cả dự án.

### DOCUMENT — rời phase khi:
- [ ] Đường vào xác định (Bước 0):
      · (INTERVIEW) `docs/INTERVIEW.md` đủ dòng bằng chứng — từ phỏng vấn Authority
      · (INTAKE) `intake/*.md` render thật + marker `NGUỒN: INTAKE` + bảng truy vết intake→FEAT
- [ ] `docs/PRD.md`: vấn đề + đối tượng + out-of-scope + ≥1 success metric có số + **§6 Nguồn có ≥1 link research** (đã tra domain, không hỏi mù)
- [ ] `docs/INTERVIEW.md §Luồng nghiệp vụ đã xác nhận`: bảng luồng + màn nháp + bảng chính sách mọi nghiệp vụ, Authority ký, không ô `CHƯA HỎI`, bảng chính sách không ô trống (domain-ba A)
- [ ] `docs/PERSONAS.md`: persona + ma trận vai×hành động (không ô trống) — sinh từ bảng luồng
- [ ] `docs/CAPABILITIES-MAP.md`: ≥5 capability, capability→outcome→FEAT; mọi FEAT truy về 1 capability
- [ ] `docs/feat/FEAT-*.md`: mỗi FEAT có khung PO (§1 · §Ngoài phạm vi) + ≥4 AC (BDD, **gồm ca biên**) + §3 Ràng buộc nghiệp vụ điền; mỗi dòng §3 có dòng `arch §6` chặn nó
- [ ] `docs/arch/OVERVIEW.md` + `docs/arch/{name}.md`: frontmatter **`kind`/`stack`/`consumes`** + data model + luồng + API + §ranh-giới (**per target**) · `OVERVIEW §5` system design đủ 5.1–5.9 (5.7/5.8 có dòng)
- [ ] `docs/TECHSTACK.md` chốt qua lượt hỏi Authority (Bước 7) — không lựa chọn nào Authority quan tâm bị tự quyết; có UI thì lượt này gồm gu giao diện (ghi vào `INTERVIEW §1`)
- [ ] `docs/CONVENTIONS.md` + `docs/SECURITY.md` (**framework có sẵn**) — rà; chỉnh §API error-envelope/header nếu project khác default
- [ ] Design system: có UI → `docs/DESIGN-SYSTEM.md` (token; §1 ghi gu giao diện Authority đã nói ở Bước 7) + `docs/ux/SCREEN-MAP.md` (MỌI màn, cả dự án)
      khoá TRƯỚC · mockup **chỉ màn wave đang mở** (wave 1 lúc DOCUMENT; wave sau `/document` top-up), Authority
      chốt · backend-only → marker `KHÔNG CÓ UI`
- [ ] `docs/ROADMAP.md`: chia wave; mỗi wave khai **target** + **phases chạy** (BUILD,VERIFY[,SHIP])
- [ ] Challenge DOCUMENT **PASS** (≥3 câu khó, ≥1 journey-walk, trả lời CHỈ bằng tài liệu) — §Challenge log, 1 dòng/câu
- [ ] ≥2 dòng `docs/DECISIONS.md`
- [ ] **PRE-LOCK AUDIT PASS** — cách chạy + điều kiện tick: `/document` Bước 10 (khối PRE-LOCK AUDIT). Sửa spec doc sau khi tick → `trace_docsync` tự bỏ tick.
- [ ] **Scope khoá** — *tick CHỈ ngay sau khi PRE-LOCK audit của CHÍNH lời chốt này vừa chạy xong + sạch; mọi ô trên đều [x] CHƯA đủ điều kiện tick ô này* — từ đây không hỏi Authority nữa (trừ ngoại lệ "hỏi thật", xem PROTOCOL §2.2)

### BUILD (wave hiện tại) — rời phase khi:
- [ ] Đã set `Phase hiện tại: BUILD` (việc ĐẦU TIÊN khi vào phase)
- [ ] Đọc `knowledge-base/{name}.md` nếu có → áp lại §Invariants/§Gotchas (chống lặp bug cũ)
- [ ] Challenge **PASS** (trước dòng code đầu) — §Challenge log
- [ ] **Scaffold đúng ràng buộc**: `docs/TECHSTACK.md` version + `docs/adr/*` + skill `stack-<tên>`/`ref-<kind>-pattern` — cấu trúc/layer/error-shape khớp · KHÔNG tự chế cấu trúc · KHÔNG lệch version / thêm dep ngoài danh sách
- [ ] `make dev` · `make check` · `make migrate` có thân
- [ ] Walking skeleton: app+db lên · health 200 · 1 thao tác ghi→đọc DB được (dù xấu)
- [ ] Luồng nghiệp vụ end-to-end bấm được ở local (theo AC in-scope wave)
- [ ] `make check` xanh + health 2xx → **`python scripts/capture_proof.py`** sinh `proof.json` (gate đọc, MÁY-verify không tin tick)
- [ ] **Đã commit code** (ngoài commit khởi tạo) — build/test pass mà không commit = coi như CHƯA làm
- [ ] Chạy thật: `docker up`, health 200 (để VERIFY có hệ mà đánh)
- [ ] **Mọi target wave khai đã build + chạy thật** — gate đối chiếu `ROADMAP §1` cột Target ↔ `proof.json`: mỗi target backend/bff/web (docker) và desktop (`make doctor` bản đóng gói) có entry `healthy`; **thiếu/không-healthy = đỏ** (chống "khai 2 làm 1"). Mobile: tick tay (emulator)

### VERIFY (wave hiện tại) — rời phase khi:
- [ ] **auto-test**: `tracking/wave-N/test-cases.md` — mọi AC in-scope có TC **PASS**, không TC **FAIL / BLOCKED / CHƯA CHẠY** · (wave ≥2) có `Phạm vi ảnh hưởng` + TC cũ được chọn (nguồn `R`) PASS · black-box hệ đang chạy · `make test` xanh · contract-test cho consumer
- [ ] **dogfood**: 6 persona 2 đợt (DB sạch / DB có data) + tự dùng · phát hiện đã xử hoặc đã ghi §Findings
- [ ] Không còn finding BLOCKER/MAJOR open

### SHIP (chỉ khi `Phases wave này` có SHIP) — rời phase khi:
- [ ] `docs/PRODUCTION-READY.md` 4 nhóm xanh
- [ ] `docs/BACKWARD-COMPAT.md` xanh (wave ≥2) — `guard_bc` chặn deploy tới khi xanh
- [ ] `make deploy` · `make doctor` có thân · production sống · smoke pass · đã **thử** rollback

### NEXT-WAVE — rời phase khi:
- [ ] go/pivot/kill ghi `docs/DECISIONS.md` (luôn — wave có metric thì so ngưỡng ghi trước)
- [ ] `docs/ROADMAP.md §backlog` đã gộp phát sinh của wave này (amendment → wave sau)
- [ ] Snapshot STATE.md + docs của wave → `archive/wave-<N>/` (KHÔNG reset)
- [ ] Mở wave kế (xoá trắng gate BUILD/VERIFY + 3 log dưới) · hết wave → teardown

---

## Challenge log
> Meta ra câu hỏi khó dựa trên context, chấm PASS/FAIL. DOCUMENT: ≥3 câu trước khi khoá scope.
> BUILD: trước mỗi mảng việc lớn. FAIL → đọc lại context, trả lời lại, KHÔNG được code.
> (Của wave đang mở — `/next-wave` snapshot rồi xoá.)

| Ngày | Phase | Câu hỏi khó | PASS/FAIL | Ghi chú |
|---|---|---|---|---|

## Blocker
> Chặn cứng SAU KHI đã tự thử hết cách. Không hỏi giữa chừng — dồn vào đây, báo gộp cuối buổi.
> Cột "Đã thử gì" trống = chưa phải blocker.

| Ngày | Blocker | Đã thử gì | Trạng thái |
|---|---|---|---|

## Findings — review + dogfood chưa xử
> Finding từ review agent (reviewer/bug-hunter) + dogfood persona ở VERIFY. **BLOCKER/MAJOR phải xử trước khi rời VERIFY.**
> Xử lý BLOCKER/MAJOR: `fixed — <agent> xác nhận` · `bác — <agent> xác minh: <lý do>` (chỉ bên xác minh được bác, MAIN không tự bác; MAIN nghi sai → `nghi sai: <bằng chứng>` chờ agent) · `backlog — <lý do>` · `chưa đạt — <TC/vai>` (đã sửa mà còn lỗi → mở lại) · `bác nhầm — <TC/vai>` (bị bác mà TC/dogfood thấy thật). Đổi trạng thái thì **ghi đè** ô Xử lý, không nối thêm. Hai agent cùng báo → 1 dòng, Nguồn `reviewer + bug-hunter`; TC / persona gặp lại lỗi đang mở → thêm vào Nguồn dòng đó, không tạo dòng mới. Finding mẫu → 1 dòng kèm mọi chỗ + lệnh grep.
> **MINOR → để nguyên ở đây, Xử lý = `backlog`** (`/next-wave` gom vào `docs/ROADMAP.md §backlog`) — chỉ sửa trong wave khi: lệch mockup đã chốt · sửa chung một MAJOR (cùng file, vài dòng) · thực chất chạm tiền / quyền / dữ liệu / AC (→ nâng MAJOR). Ngoài scope → `docs/ROADMAP.md §backlog`. (TC FAIL nằm ở `tracking/wave-N/test-cases.md`, không lặp ở đây.)

| Ngày | Nguồn | Severity | Vấn đề | Xử lý |
|---|---|---|---|---|
