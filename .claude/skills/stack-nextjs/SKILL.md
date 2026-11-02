---
name: stack-nextjs
description: Stack web frontend React 19 + Vite (SPA tĩnh; Next chỉ ở chế độ xuất tĩnh) — scaffold · convention · make · §review (forbidden patterns cho reviewer/bug-hunter). Load khi target kind=web stack=nextjs/react.
---

# stack-nextjs

> Idiom React/TS (cross-stack ở `docs/CONVENTIONS.md`; bảo mật ở `SECURITY.md`).
> Load khi BUILD/VERIFY target có frontmatter `kind: web`.

## §1 Khi load
BUILD target web (scaffold/code) · VERIFY (reviewer/bug-hunter đọc **§review**; picky đọc để đối chiếu mockup).

## §2 Scaffold
- Vào `services/web/<name>/`. Dùng CLI chính chủ: Vite (`npm create vite`) là mặc định; chọn Next thì chỉ chế độ xuất tĩnh (`output: 'export'`). TypeScript `strict: true`.
- **Web luôn là SPA tĩnh**: build ra `dist/` rồi nginx phục vụ (PROTOCOL §4). Không dùng Server Component, Server Action, Route Handler hay SSR — nginx không chạy được chúng, và khung không có đường chạy thật cho chúng.
- Layout: `pages`/`components`/`hooks`/`api`/`stores`/`router` — **cây đầy đủ: `ref-frontend-pattern §1`, nguồn DUY NHẤT**. Page KHÔNG gọi `api/` trực tiếp: query/mutation đặt ở `hooks/` (page chỉ gọi hook).
- **Design token**: nếu ADR chọn ui-kit (khuyến nghị **Ant Design 5**) → map `docs/DESIGN-SYSTEM.md §2` vào theme (`ConfigProvider`), dùng component library thật. Nếu **Tailwind** → map token vào `theme.extend.colors/spacing/borderRadius` trong `tailwind.config` — **CẤM dùng palette mặc định** (`blue-600`...): primary trên màn phải là token §2, không phải màu Tailwind gốc. Nếu plain-CSS → copy token vào `:root`, dùng `var(--...)`. Map **trước màn đầu tiên** — theme config là việc của scaffold, không phải "để sau".

## §3 Convention (React/TS — bắt buộc)
- **Data layer**: API client tách `api/` theo target; **KHÔNG `fetch`/`axios` rải rác trong component**. Type từ `arch/<backend> §3 API` (hoặc codegen). Server-state qua **React Query/SWR** (query key tập trung); không tự chế cache.
- **Hằng số**: "hằng số" = giá trị cố định viết thẳng trong code (chuỗi · số · path), không đổi khi chạy. Phân loại rồi đặt đúng chỗ:

  | Loại | Nhận biết | Đặt ở |
  |---|---|---|
  | **Tập giá trị đóng** | role · status · type — khớp enum ở `arch/<backend> §3` | **union type** ở `types/` (hoặc generated); field khai kiểu union, KHÔNG `string`. Đã khai union thì `role === 'HR'` được TS kiểm (gõ sai = lỗi compile) → hợp lệ |
  | **Hằng số dùng chung** | route path · query key · storage key — khoá mà nơi khai và nơi dùng phải khớp | `constants/` (`ROUTES`, `queryKeys`, `STORAGE_KEYS`). Một giá trị — một nơi khai |
  | **Tham số nghiệp vụ** | con số DECISIONS chốt mà FE cũng validate (dung lượng file tối đa, độ dài tối đa) | `constants/` một nơi, comment nguồn `DEC-xxxx`; giá trị theo môi trường → env |
  | **Hằng số nội bộ** | chỉ 1 file dùng: định nghĩa cột bảng · options select · regex | để ngay trong file — **đúng, không chuyển** |

- **KHÔNG business logic ở FE** (giá/điểm/điều kiện → backend). Role-gate FE **chỉ UX**, backend enforce.
- **Component nhỏ**: UI render + emit event; container/page fetch + orchestrate. Không mutate props/state (immutable).
- **UX states**: mỗi màn fetch đủ **loading · empty · error · success**; KHÔNG action im lặng; **confirm** destructive bằng **modal trong app** (ui-kit), KHÔNG `window.alert/confirm/prompt`; lỗi field hiện **gần field** (toast không thay).
- **Form**: validate khai báo, không `if` tay rải rác — form của ui-kit (antd `Form`) dùng **`rules`** của nó; form không thuộc ui-kit dùng schema Zod/Yup. FE validate chỉ UX (server vẫn validate); chống double-submit (disable khi pending).
- **Auth**: token theo auth design (**KHÔNG localStorage** — httpOnly/in-memory); logout `queryClient.clear()`.
- **a11y**: semantic HTML (`button`/`a`/`label`/`input`); icon button có `aria-label`; màu không là tín hiệu duy nhất. axe 0 critical.
- **Mã màn/khối** (hợp đồng với mockup — `picky` diff theo đây): gốc mỗi trang/modal/tab gắn `data-screen="<Mã màn SCREEN-MAP>"`; mỗi khối gắn `data-ds="<mã khối>"` đúng như mockup. Thiếu mã = picky không so được = finding.
- **Styling**: token/theme cho màu/spacing/typography — **không hardcode hex/px** (guard_ds chặn ở mockup; code: Stylelint `ref-frontend-config` chặn ở `npm run lint`). Component đủ `:hover`/`:focus-visible`/`disabled`.
- **Test**: Vitest + RTL + **MSW** (mock network boundary); assert theo hành vi (role/label/text); dữ liệu mock có kiểu theo contract `arch §3` (mock lệch hệ thật = test xanh giả). Coverage ≥ **60%**. Mẫu: **`ref-frontend-test`**.

## §4 make (điền thân vào `services/web/<name>/Makefile` — root Makefile dispatch tới)
```
dev     : npm run dev                 # trỏ backend thật
check   : npm run typecheck && npm run lint && npm run build && npm run test
test    : npm run test
```
Ba lệnh còn lại của hợp đồng 6 lệnh cũng phải có thân: `migrate` (web không có migration: in một dòng rồi thoát 0), `deploy` (chỉ chạy qua `/ship`) và `doctor` (curl health của nginx container).

## §review  (reviewer/bug-hunter soi TỪNG DÒNG — forbidden patterns React/TS)
| Cấm | Hậu quả thật | Thay bằng |
|---|---|---|
| Component UI gọi `fetch`/`axios` trực tiếp | Đổi API sửa hai chục chỗ; không mock được | `api/` → `hooks/` → component |
| `any` / `@ts-ignore` để qua typecheck | Mất tác dụng TS đúng chỗ API đổi hình | Type từ spec/codegen; `unknown` + zod parse |
| Coi validate client / ẩn nút theo role là chốt chặn | `curl` thẳng API là qua | BE enforce; FE chỉ UX |
| Tính giá/điểm/điều kiện nghiệp vụ ở FE | Hai nơi tính lệch số; sửa JS đổi kết quả | Lấy kết quả từ BE |
| Hiện lỗi thô (stack/SQL/`error.message` server) ra UI | Lộ nội bộ; user không biết làm gì | Map error code → thông báo theo `ux` |
| Token trong `localStorage`/`sessionStorage` | 1 lỗ XSS là mất phiên | httpOnly cookie / in-memory |
| `dangerouslySetInnerHTML` dữ liệu chưa sanitize | XSS | Render text; buộc HTML thì sanitize |
| Secret trong `VITE_*`/`NEXT_PUBLIC_*` | Nằm nguyên trong bundle ai cũng tải | Giữ ở server |
| Redirect theo `?next=`/`?redirect=` không kiểm | Open redirect lừa đăng nhập | Chỉ nhận path nội bộ |
| Chỉ render nhánh success | API lỗi = màn trắng; user bấm lại, gửi 2 lần | Đủ loading · empty · error · success |
| Submit không chống bấm 2 lần | Tạo bản ghi trùng | Disable khi pending + idempotency key |
| `className` không có stylesheet; hardcode hex/px | UI không định dạng, lệch token | Token `:root`/theme ui-kit |
| Định nghĩa lại type API bằng tay | Lệch contract sau vài ngày | Type từ spec/codegen |
| `useEffect` fetch dependency array sai | Gọi API vô hạn, dội tải BE | Server-state lib |
| Đăng xuất không xoá cache server-state | Người sau thấy dữ liệu người trước | `queryClient.clear()` khi logout |
| `window.alert` / `confirm` / `prompt` trong code sản phẩm | Hộp gốc chặn trang: persona và QC (công cụ tự động) đứng im tới khi có người bấm — ca thật 70 phút; không tuỳ biến được, a11y kém | Modal trong app (antd `Modal.confirm`…); chặn rời trang khi chưa lưu = router blocker + modal |
| `beforeunload` gắn cả khi form không có gì chưa lưu, hoặc không gỡ sau khi lưu / huỷ | Hộp gốc hiện oan khi đóng tab / F5; tự động hoá đứng im | Chỉ gắn khi form đang sửa dở (dirty), gỡ ngay khi lưu / huỷ |
| SSR / Server Action / Route Handler (`'use server'`, `getServerSideProps`, `app/api`) | Web chạy sau nginx chỉ phục vụ file tĩnh: lên hệ thật là 404/500 mà `make check` không bắt được | SPA tĩnh: gọi backend qua `api/`; phần cần server thì để ở backend hoặc BFF |

## §done
typecheck/build/lint/test pass, coverage ≥60%, a11y clean; đủ loading/empty/error/success; không `console.log`/`any`/`alert`/`confirm`; API type khớp contract; không business logic quan trọng ở FE; file chỉ trong `services/web/{name}/`.
