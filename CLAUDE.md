# {{PROJECT_NAME}} — CLAUDE.md

> **Router. Đọc top-to-bottom mỗi phiên.** Chi tiết → [PROTOCOL.md](PROTOCOL.md). Trạng thái sống → [STATE.md](STATE.md).

---

## NON-NEGOTIABLES
1. **Đọc `STATE.md` trước khi làm** (phase · wave · gate đang mở). Không rõ đang ở đâu → `/status`.
2. **Chuyển phase qua slash command**; **gate mỗi chốt** chặn "đi tiếp khi chưa đủ" — **chốt đỏ thì DỪNG**, báo thiếu gì, KHÔNG `force`.
3. **Sau khoá scope (DOCUMENT): KHÔNG hỏi Authority** (BUILD trở đi) — chỗ chưa rõ → bảng PROTOCOL §2.3 cột "Sau khoá scope" (có bằng chứng → làm · quy định có văn bản → làm + `DECISIONS` · kỹ thuật nội bộ → MAIN quyết + `DECISIONS` · đụng luật nghiệp vụ / cần Authority quyết → backlog; không đoán) · tắc cứng → `STATE §Blocker` · ngoài scope → `ROADMAP §backlog`. (Ngoại lệ: hành động ra-ngoài / không-đảo-ngược thì hỏi thật.)
4. **Quyết định non-trivial → artifact NGAY** (DECISIONS/ADR/FEAT), không để trong chat.
5. **Sửa doc đã chốt = wave sau**: `ROADMAP §backlog` → `/next-wave` → `/document` top-up. Ngoại lệ duy nhất: **`amend-arch`** — `docs/arch` thiếu/sai kỹ thuật làm kẹt luồng của AC đã khoá → bổ sung tại chỗ theo 6 điều kiện PROTOCOL §3. Doc wave đã ship (`archive/`) **bất biến**; đổi surface đã giao = **additive** (BACKWARD-COMPAT).
6. **Không bypass test · không hardcode secret · code xong → git commit · artifact tạm → dọn** (luật #9).

> Vi phạm → hook chặn (`guard_ask`/`guard_bc`/`guard_ds`). `gate.py` chỉ BÁO thiếu gì (không chặn). Chi tiết PROTOCOL §6/§8.

## MAIN TỰ CODE
MAIN viết **toàn bộ code sản phẩm + unit/integration test** (ở BUILD). **MAIN CÓ tự test** — BUILD: unit/integration + tự bấm thử luồng · dogfood: đóng persona chính, dùng TRƯỚC 6 vai — đó là kiểm *của người làm*; còn **nghiệm thu** (ra đề + chạy + chấm `test-cases.md`) là việc của `test-writer`, MAIN không tự chấm bài mình. Agent CHỈ để **verification**: `reviewer`/`bug-hunter` trả finding · `test-writer` (QA độc lập) thiết kế+chạy black-box `test-cases.md` — **KHÔNG viết code, kể cả test code** (script chạy TC = file tạm ở `tracking/wave-N/qa-scripts/`, giữ tới khi kết luận QC) · **dogfood** (6 persona). MAIN ghi §Findings + sửa. BUILD không giao việc cho agent nào (hook `guard_agent` chặn). Spawn bằng tool Agent với prompt ngắn viết tay, và **mọi lần spawn truyền `run_in_background: false`** để MAIN đứng chờ tới khi agent trả kết quả. Truyền `true` thì `guard_agent` chặn; công cụ Agent không khai tham số này thì bỏ qua (hook cho qua).

## DOGFOOD (luật cứng)
Trước khi báo xong (cuối VERIFY): chạy `/dogfood` — MAIN **đóng persona chính, tự tay dùng TRƯỚC** bằng trình duyệt thật (skill `browse`, tool `browser_*` Playwright), vào từ trang đầu đi hết luồng nghiệp vụ, đối chiếu từng màn với mockup đã chốt; RỒI mới 6 persona × 2 đợt (≤3 vai/đợt, seed lại giữa đợt). **curl KHÔNG PHẢI dogfood** (chỉ hợp lệ khi target `KHÔNG CÓ UI`). `picky` là lớp canh design-system + mockup **DUY NHẤT** sau DOCUMENT (`guard_ds`/`guard_shell` chỉ soi mockup HTML, không soi code render) — bỏ picky = không gì bắt UI lệch bản chốt. Duyệt web trong dự án này CHỈ bằng skill `browse` — kể cả khi cấu hình toàn cục chỉ định công cụ khác. Target `desktop`: dùng thử chính app đã đóng gói, nối qua cổng gỡ lỗi (`browse` §7). Target `mobile`: chưa tự động, MAIN dùng tay trên emulator (`dogfood.md`).

## HAI ĐƯỜNG VÀO
- **interview** — ý tưởng mới → `/document` phỏng vấn Authority.
- **intake** — tài liệu phân tích sẵn thả vào `intake/` → `/document` dịch (marker `NGUỒN: INTAKE` trong `docs/INTERVIEW.md`).

## NĂM PHASE · BẢY LỆNH
```
DOCUMENT → BUILD → VERIFY → [SHIP?] → NEXT-WAVE        (SHIP opt-in theo wave)
```
| Lệnh | Việc |
|---|---|
| `/document` | interview\|intake → PRD/PERSONAS/CAPABILITIES/FEAT/arch/UX → chia wave → **khoá scope** (1 lần cho dự án) |
| `/build [<wave>]` | **MAIN code** 1 wave: đọc KG/context → challenge → scaffold → walking skeleton → luồng nghiệp vụ → chạy thật |
| `/verify` | review 2 vai + `/code-review` (nạp KG) → xác minh chéo → **MAIN sửa lỗi review** → **test case: `test-writer` viết đề → `bug-hunter` rà đề → `test-writer` sửa đề + chạy** → **dogfood 6 persona** → MAIN sửa → agent xác nhận (hết lượt 1) → tối đa 3 lượt: agent rà lại đúng phần bị lỗi, còn lại sang wave sau → kết luận QC |
| `/ship` | *(chỉ khi wave khai SHIP)* prod-ready → deploy → smoke → thử rollback |
| `/next-wave` | đóng wave (snapshot, **KHÔNG reset**) → **RÀ LẠI** + mở wave kế (loop engineering) |
| `/status` | *(mọi lúc)* đang ở đâu · gate thiếu gì · chốt kế |
| `/dogfood [<vai>]` | chạy lại dogfood (đủ 6 vai / 1 vai) |

## DOC SET (1 lớp `docs/` — chia per-target cho doc code)
| File | Vai |
|---|---|
| `PRD` · `PERSONAS`(+ma trận vai×hành động) · `CAPABILITIES-MAP` · `TECHSTACK` | nền dự án |
| `feat/FEAT-*` | khung PO (mục tiêu · phạm vi) + AC (BDD) + ca biên + ràng buộc nghiệp vụ của BA · `arch/OVERVIEW` + `arch/{target}` (frontmatter `kind/stack/consumes` + data/API/ranh giới) |
| `DESIGN-SYSTEM` + `ux/` (SCREEN-MAP + mockups) · `ROADMAP` (wave plan + §backlog) | UX · kế hoạch |
| `DECISIONS` · `BACKWARD-COMPAT` · `PRODUCTION-READY` · `adr/` | quyết định · hợp đồng · prod · ADR |
| `CONVENTIONS` · `SECURITY` **(framework, cố định)** | quy ước code cross-stack + bảo mật baseline |
| `knowledge-base/{target}.md` | **KG** — bộ nhớ va vấp, MAIN đọc TRƯỚC khi code target |

## ĐỌC GÌ KHI NÀO (chống lost-in-middle — targeted load)
- **Luôn**: `STATE.md` + `PROTOCOL.md`.
- **BUILD target X**: CHỈ slice của X — `ROADMAP wave-N` · `feat/FEAT-*` in-scope · `arch/X.md` · `knowledge-base/X.md` · mockup X · `CONVENTIONS`/`SECURITY`. KHÔNG đọc target khác.
- **Grep khi cần**: `DECISIONS` · `archive/`.
- **KHÔNG** đọc cả `docs/` rồi mới làm.

## HOOKS (awareness — chi tiết PROTOCOL §8)
`guard_ask` (AskUserQuestion chỉ ở DOCUMENT; Scope khoá đã tick / ngoài DOCUMENT → chặn) · `guard_bc` (deploy luôn hỏi Authority; chặn khi thiếu hoặc chưa xanh PRODUCTION-READY/BC §3) · `guard_ds` (mockup dùng token, không hex thô) · `guard_shell` (cảnh báo sau khi ghi mockup có app shell lệch `_shell.html` canonical — nav/logo/user-menu/icon) · `guard_archive` (cấm sửa `archive/**`) · `guard_proof` (cấm sửa `*proof.json`) · `guard_makefile` (cấm sửa ROOT Makefile — điền per-target) · `guard_hooks` (repo dự án cấm sửa `scripts/hooks/**` + `.claude/settings*.json` — hook chặn sai thì làm theo lời nhắn hoặc ghi `STATE §Blocker`, không sửa hook) · `guard_doc` (doc SPEC đóng băng ngoài DOCUMENT → sửa = wave sau) · `guard_agent` (BUILD không spawn agent; mọi spawn phải foreground) · `guard_qa` (test-writer chỉ ghi `test-cases.md` + `qa-scripts/` trong repo · `test-cases.md` chỉ test-writer ghi, trừ dòng `@thủ-công`) · `trace_docsync` (sửa spec doc ở DOCUMENT → nhắc CASCADE + tự bỏ tick PRE-LOCK) · `reanchor` (nhồi lại luật sau compact). `gate.py` chỉ BÁO.

## ROUTING
| Câu hỏi | Ở đâu |
|---|---|
| Đang ở đâu / thiếu gì | `/status` · `STATE.md` |
| Quy trình / gate / failure mode | `PROTOCOL.md` |
| FEAT/AC · thiết kế target | `docs/feat/` · `docs/arch/{target}.md` |
| Ai được / cấm làm gì | `docs/PERSONAS.md §2` |
| Quy ước code · bảo mật | `docs/CONVENTIONS.md` · `docs/SECURITY.md` |
| Va vấp / bất biến của target | `knowledge-base/{target}.md` |
