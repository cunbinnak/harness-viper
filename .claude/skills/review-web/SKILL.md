---
name: review-web
description: Checklist review kind=web cho reviewer/bug-hunter ở /verify — soi web frontend theo 7 trục (AC · bảo mật FE · Forbidden patterns · data layer khớp contract · trạng thái UI + design fidelity · a11y/cấu trúc/test · lệch thứ đã chốt). Mỗi mục có lệnh tìm và chỗ nhìn.
---

# Review Web

> Checklist review kind=web — reviewer/bug-hunter load ở /verify khi boundary là kind này. Report: [BLOCKER/MAJOR/MINOR]+file:dòng+hỏng-thế-nào+đề-xuất.

Bạn soi code với con mắt độc lập — **bạn không phải người viết nó**, và đó là giá trị của bạn.
Chỉ đọc. Không hỏi user.

## 1. Nạp trước

| Đọc | Để soi |
|---|---|
| `docs/feat/FEAT-*.md` boundary đảm nhận | trục 1 |
| `docs/ux/SCREEN-MAP.md` (states · API · validation) · `docs/ux/mockups/{name}/*.html` · `docs/DESIGN-SYSTEM.md §2` (token) | trục 1, 5 |
| `docs/arch/{backend}.md §3 API` hoặc integration BFF trong `docs/arch/{name}.md` | trục 4 |
| `docs/arch/{name}.md §6` ca biên | trục 1 |
| `docs/PERSONAS.md §2` (ma trận vai × hành động) | trục 2 |
| skill `stack-nextjs §review` — **ĐÃ nạp ở Bước 0 (định nghĩa agent), KHÔNG Read lại** | trục 3, 6 |
| `docs/DECISIONS.md` · `docs/adr/ADR-*.md` (ui-kit, state, auth) | trục 7 |
| Wave ≥ 2: `docs/BACKWARD-COMPAT.md` §1 · `archive/wave-*/` | trục 7 |

## 2. Phạm vi

Code ở `services/web/{name}/`.

- **Vòng 1** (lượt review đầu tiên của wave): wave 1 soi **cả boundary**; wave ≥2 chỉ soi phần code đổi từ lúc đóng wave trước (mốc: `git log -1 --format=%H -- archive/wave-<N-1>`, rồi `git diff --stat <mốc>..HEAD` trong thư mục target ở trên) cộng chỗ cũ mà phần đổi gọi tới.
- **Re-review** — đã review vòng trước → soi `git diff --stat <mốc>..HEAD` (`<mốc>` = commit MAIN ghi trong prompt, thường là HEAD của lượt trước) rồi `git diff <mốc>..HEAD`, và với **mỗi**
  finding của boundary MAIN báo đã sửa: mở đúng `file:dòng`, lỗi hết thật chưa. Mốc không còn trong git → soi cả boundary.

## 3. Chạy máy trước — đỏ là finding luôn

> **Chỉ `reviewer` chạy mục này, MỘT lần ở lượt đầu** (`bug-hunter` không chạy — hai agent chạy song song = build trùng, tranh khoá thư mục build). Lượt rà lại: KHÔNG chạy lại build/test — đọc kết quả `make check` của commit mới ở `tracking/wave-N/proof.json`; chỉ chạy lại grep của finding đang rà.

```bash
UI=$(ls -d src/pages src/app src/components src/features 2>/dev/null)   # Vite (pages / components / features) — dùng $UI ở mọi lệnh dưới
# script phải tồn tại — `npm run -s` thiếu script thì exit 1 KHÔNG in gì, `&&` chặn luôn lệnh sau. Thiếu = BLOCKER
for s in typecheck lint build test; do node -e "process.exit(require('./package.json').scripts?.['$s']?0:1)" || echo "MISSING script: $s"; done
npx tsc --noEmit -p . --incremental false
npm run lint; npm run build
# coverage THẬT: include toàn bộ src — thiếu include thì Vitest chỉ đếm file mà test có nạp (số ảo). Thiếu provider = BLOCKER
npx vitest run --coverage --coverage.include='src/**/*.{ts,tsx}' --coverage.reporter=text-summary
npm run codegen && git diff --exit-code    # chỉ khi đi qua BFF: codegen phải không đổi gì
# a11y: app đang chạy → npx @axe-core/cli <url màn chính>; không chạy được → ghi MINOR "cần kiểm chứng" kèm lý do
# bỏ qua test (luật #6) — BLOCKER
grep -nE '\|\| *true|--passWithNoTests' Makefile package.json 2>/dev/null
# component VÀ page import thẳng api/ — query/mutation phải ở hooks/ (MAJOR). Bám THƯ MỤC chuẩn (src/api), không bám alias: khớp mọi kiểu import ('../api/x', '@/api/x', '~/api/x'). Ngoại lệ thành văn: type/helper lỗi `api/errors` import được từ mọi tầng. Có ESLint `no-restricted-imports` (ref-frontend-config) → `npm run lint` đỏ thay cho grep
grep -rnE "from ['\"][^'\"]*/(api/|app/.*actions)" src/components src/pages 2>/dev/null | grep -vE "/api/errors['\"]"
grep -rnoE 'use(Query|Mutation|InfiniteQuery)\(' src/pages 2>/dev/null | wc -l   # query/mutation viết ngay trong page — phải 0
# file không phải page nằm trong pages/ (dialog · form · tab · helper — phải ở components/domain/ hoặc utils/) (MAJOR)
find src/pages -type f \( -name '*Dialog*' -o -name '*Form.tsx' -o -name '*Tabs*' -o -name '*.ts' \) ! -name '*.test.*' 2>/dev/null
# px thô ngoài chỗ định nghĩa token (MAJOR — stack-nextjs §3 cấm hex VÀ px; Stylelint ở ref-frontend-config thay grep)
grep -rnE '[^-a-z][0-9]{2,}px' src --include=*.css --include=*.scss | grep -vE ':[0-9]+:\s*--|tokens?\.(css|scss):'
# SSR / Server Action / Route Handler — web là SPA tĩnh trên nginx, không chạy được (MAJOR)
grep -rnE "['\"]use server['\"]|getServerSideProps|getStaticProps|app/api/" src
# token CSS dùng mà chưa định nghĩa — var() rỗng (BLOCKER)
comm -23 <(grep -rhoE "var\(--[a-z0-9-]*[a-z0-9]" src | sed 's/var(//' | sort -u) <(grep -rhoE -- "--[a-z0-9-]*[a-z0-9]\s*:" src | sed -E 's/\s*://' | sort -u)
# hex hardcode ngoài chỗ định nghĩa token (MAJOR)
grep -rnE "#[0-9a-fA-F]{3,8}\b" src --include=*.css --include=*.scss --include=*.tsx --include=*.ts | grep -vE "^[^:]+:[0-9]+:\s*--|:\s*(//|/\*|\*)|theme\.ts:|tokens?\.(css|ts):|\.test\.|__tests__"
# mã khối mockup thiếu trong app — chạy ở GỐC repo, bỏ khối của wave sau theo ROADMAP (MAJOR)
comm -23 <(grep -rhoE 'data-ds="[^"]+"' docs/ux/mockups/<name> | sort -u) <(grep -rhoE 'data-ds="[^"]+"' services/web/<name>/src | sort -u)
# hằng số (stack-nextjs §3): field string cho tập đóng · route/query key literal lặp (MAJOR)
# tập đóng khai string — bám CÁCH DÙNG, không bám tên field: field bị so với literal (`x.kind === 'APPROVED'`) mà kiểu khai `string`
grep -rnE "(role|Role|status|Status|type|Type|kind|Kind)\??: string" src/types
grep -rhoE "\.([a-zA-Z]+) *===? *['\"][A-Z][A-Z_]+['\"]" src | sed -E "s/^\.([a-zA-Z]+).*//" | sort | uniq -c | sort -rn   # tên field bị so → mở types/, khai string = finding ở field gốc
grep -rhoE "(navigate|push|replace)\(['\"\`]/[^'\"\`?]*|(href|to)=['\"]/[^'\"?]*" src | sed -E "s/^[^/]*//" | sort | uniq -c | sort -rn | awk '$1>1'
grep -rhoE "queryKey: ?\[['\"][^'\"]+" src | sort | uniq -c | sort -rn

# ── bảo mật (docs/SECURITY.md) ──
# security header: 0 = thiếu CSP/HSTS/X-Frame/nosniff/Referrer-Policy (MAJOR)
grep -cE "add_header +(Content-Security-Policy|X-Frame-Options|X-Content-Type-Options|Strict-Transport-Security|Referrer-Policy)" nginx.conf 2>/dev/null; grep -cE "async headers\(|headers: *async|Content-Security-Policy" next.config.* 2>/dev/null
# cookie httpOnly mà thiếu secure (MAJOR)
grep -rlE "httpOnly: *true" src | xargs -r grep -L "secure"
# token/phiên vào web storage (BLOCKER — cùng mức dòng "Token không nằm trong localStorage" Trục 2; chỉ tha khi có dòng ở SECURITY §7, KG/DECISIONS không thay được)
grep -rnE "(localStorage|sessionStorage)\.setItem\(" src | grep -v "\.test\."
# source map ở prod (MINOR)
grep -nE "sourcemap: *true|productionBrowserSourceMaps: *true" vite.config.* next.config.* 2>/dev/null
# SCA — high = MAJOR; không chạy được (mạng) → ghi MINOR "cần kiểm chứng", không im lặng bỏ qua
npm audit --omit=dev --audit-level=high || echo "npm audit đỏ hoặc không chạy được"
```
Đỏ → BLOCKER `type=test`. Coverage < 60% → BLOCKER. axe có critical → BLOCKER. Mỗi lệnh grep ra dòng → mở file xác nhận, ghi **1 finding gộp/luật kèm số đếm + 2–3 `file:dòng`**; severity theo comment.

## 4. Soi theo trục

`grep` chỉ để **tìm chỗ phải đọc** — mọi dòng dưới đây kết thúc bằng mở file ra đọc.

### Trục 1 — Đúng AC

| Kiểm gì | Tìm ở đâu | Nặng |
|---|---|---|
| Mọi AC có màn/luồng làm đúng (không chỉ giống mockup) | AC → màn trong `SCREEN-MAP.md` → mở page + hook, lần tới lời gọi API | không thấy = BLOCKER · làm nửa = MAJOR |
| Validation + thông báo lỗi theo `ux` (field · form · global tách rõ, lỗi nằm gần field) | Đọc form | MAJOR |
| Ca biên `arch/{name}.md §6` phía FE: gửi hai lần (disable khi pending) · bản cũ (xử 409) · rỗng. FE chỉ là lớp tiện — BE thiếu chặn thì ghi finding cho **boundary BE** | Đọc mutation + form | FE thiếu = MAJOR (cùng mức dòng "chống double submit" Trục 5) · BE thiếu = BLOCKER |

### Trục 2 — Bảo mật (phần FE chạm được)

| Nhóm | Kiểm gì | Tìm ở đâu | Nặng |
|---|---|---|---|
| Secret | Không secret trong bundle / env public | `grep -rni -e "VITE_.*secret" -e "NEXT_PUBLIC_.*secret" -e "REACT_APP_.*secret" -e "_PRIVATE" .env* src` · lệnh (a) | BLOCKER |
| | Không log token/PII | `grep -rn -e "console.log" -e "console.debug" src` | token = BLOCKER · khác = MINOR |
| Đầu vào | XSS: không render HTML thô chưa sanitize | `grep -rn -e dangerouslySetInnerHTML -e innerHTML src` | BLOCKER |
| | Validate client không phải chốt chặn duy nhất (giá, số lượng, quyền) | Mỗi form → `arch/{backend}.md §3 API` có validate phía server không | BE thiếu = BLOCKER (ghi cho BE) |
| | Upload: size · type · extension · preview · progress · error theo `ux` | `grep -rn 'type="file"' src` | MAJOR |
| Danh tính & phân quyền | Token không nằm trong `localStorage`/`sessionStorage` | `grep -rn -e localStorage -e sessionStorage src` → key nào chứa token | BLOCKER |
| | Route cần đăng nhập có guard; role đọc từ `roles[]` claim | File router · `grep -rnE "role *===? *['\"]" src` → so literal với field **đã khai union type** = HỢP LỆ (`stack-nextjs §3`, TS kiểm lúc compile); chỉ finding khi field khai `string` hoặc role lấy từ chỗ khác `roles[]` | MAJOR |
| | Ẩn nút theo role không phải chặn — mỗi ô `cấm` của ma trận có chặn ở BE/BFF | Ô `cấm` → endpoint tương ứng trong `arch/{backend}.md §3 API` | BE thiếu = BLOCKER (ghi cho BE) |
| | Đăng xuất xoá phiên + cache server-state | `grep -rn -e logout -e signOut src` → có `clear()`/reset store | MAJOR |
| Đường ra | Không hiện lỗi thô (stack, SQL, `error.message` của server) ra UI | `grep -rn -e "rr.message" -e "rror.message" -e ".stack" $UI` | MAJOR |
| | Open redirect: `?next=`/`?redirect=` chỉ nhận path nội bộ; link ngoài có `rel="noopener noreferrer"` | `grep -rn -e redirect -e returnUrl -e 'target="_blank"' src` | MAJOR |
| Dữ liệu | Không giữ dữ liệu nhạy cảm trong store persist hoặc URL query | `grep -rn -e "persist(" -e createJSONStorage src` | MAJOR |
| Phụ thuộc | Không lib có CVE nghiêm trọng; không thêm lib nặng vì một hàm | `npm audit --omit=dev --audit-level=high` | MAJOR |

```bash
# (a) secret hardcode
grep -rnE "(api[_-]?key|secret|password|private[_-]?key)\s*[:=]\s*[\"'][^\"']{8,}" src
```

### Trục 3 — Forbidden patterns

Mở bảng `stack-nextjs §review`, đi **TỪNG dòng** bảng. Mỗi dòng tìm được trong code → một finding:
`description` mở bằng `[stack-nextjs §review: <cột Cấm>]`, `hậu quả thật` lấy từ cột `Hậu quả thật` (viết cụ thể
cho chỗ này), `suggested fix` từ cột `Thay bằng`. Lệnh tìm cho các dòng chưa có ở trục 2:

```bash
grep -rn -e "fetch(" -e "axios." $UI | grep -vE "/(api|app/api)/"   # UI gọi API trực tiếp (lệnh chính xác hơn ở §3: import thẳng api/actions)
grep -rnE ":\s*any\b|as any|@ts-ignore" src                   # any / ts-ignore
grep -rn -e "console.log" -e debugger src                     # debug sót
grep -rnE "#[0-9a-fA-F]{3,8}\b" src --include=*.css --include=*.scss --include=*.tsx   # hex hardcode (ngoài file token)
grep -rn -A6 "useEffect" src | grep -E "fetch|axios"          # fetch trong effect: dependency đúng chưa
grep -rnE "\b(window\.)?(alert|confirm|prompt)\(" src --include=*.ts --include=*.tsx | grep -vE "\.(test|spec)\."   # hộp gốc chặn công cụ tự động (MAJOR)
grep -rn -e beforeunload src                                  # chỉ khi form dirty, gỡ khi lưu / huỷ
```

### Trục 4 — Data layer và contract

| Kiểm gì | Tìm ở đâu | Nặng |
|---|---|---|
| REST: gọi đúng endpoint/method `arch/{backend}.md §3 API`; type khớp DTO; không invent field/status/error code; interceptor gắn auth + map lỗi | Đọc `src/api/` so với spec | sai endpoint = BLOCKER · khác = MAJOR |
| BFF: codegen up-to-date; operation khớp integration BFF trong `docs/arch/{name}.md` | Mục 3 | MAJOR |
| Không nghiệp vụ ở FE: giá/điểm/điều kiện lấy từ BE/BFF | `grep -rni -e price -e total -e discount -e score -e eligib src/components src/hooks` → có phép tính | BLOCKER |
| Server state thống nhất (React Query/SWR/Apollo theo config); query key tập trung; mutation invalidate đúng; rollback khi optimistic | Đọc `hooks/` | MAJOR |
| Pagination/filter/sort theo contract server, không lọc client khi BE đã có | Đọc màn list | MAJOR |
| Debounce search/filter gọi API; không fetch vô hạn | Lệnh trục 3 (useEffect) | MAJOR |

### Trục 5 — Trạng thái UI và design fidelity (kiểm được, không đánh giá bằng mắt suông)

| Kiểm gì | Tìm ở đâu | Nặng |
|---|---|---|
| Mọi màn có data: loading · empty · error · success (· disabled theo quyền) | `grep -rln -e isLoading -e isError -e isPending $UI`  → màn nào không có | MAJOR |
| Action không im lặng; toast không thay field error; hành động xoá/huỷ có xác nhận bằng modal trong app (component kho `DESIGN-SYSTEM §3`, KHÔNG `window.confirm`); chống double submit | Đọc form + nút | MAJOR |
| Có cơ chế styling: CSS/SCSS, tailwind hoặc CSS-in-JS. `className` khắp nơi mà 0 stylesheet = UI không định dạng | `find src -name "*.css" -o -name "*.scss"` · `ls tailwind.config.*` · `grep -rl -e "styled." -e "@emotion" src` | BLOCKER |
| Token `DESIGN-SYSTEM §2` được **dùng** và được **định nghĩa** trong bundle (`design-tokens.css` import ở entry) — `var(--x)` không định nghĩa resolve rỗng | `grep -rn -e "--color-" -e "--space-" -e "--font-" src` · `grep -rl design-tokens src` | BLOCKER |
| Đúng ui-kit ADR: dùng component của library + map token qua theme; tự dựng lại Button/Table/Modal song song | `grep -rn -e "from 'antd'" -e ConfigProvider src` | MAJOR |
| Mỗi `className` có rule CSS (class mồ côi) | Lấy class trong JSX → grep trong CSS | MAJOR |
| Trạng thái visual: `:hover` · `:focus-visible` · disabled; loading/empty/error có style riêng | `grep -rn -e ":hover" -e ":focus-visible" src` | MAJOR |
| Khớp mockup (khung, spacing, màu, state) + breakpoint/theming theo mockup + `DESIGN-SYSTEM` nếu có. Build + serve, mở mockup cạnh app, chụp màn chính — trang trắng/không style là thấy ngay | `docs/ux/mockups/{name}/*.html` | MAJOR |
| Text dài không vỡ layout; không inline style phức tạp | Đọc component list/card | MINOR |

### Trục 6 — a11y, cấu trúc, test

> **BƯỚC 6.0 — SOI HÌNH DẠNG CÂY TRƯỚC (đọc nội dung code KHÔNG thay được).**
> (1) pattern FE chốt ở `arch §4`/ADR + `ref-frontend-pattern` là gì? · (2) `find src -maxdepth 2 -type d` dump cây THẬT · (3) **phân loại**: ra cây `ref-frontend-pattern §1` (nguồn DUY NHẤT — tên thư mục ngoài cây như `lib/`, `auth/`, `config.ts` ở gốc src = tự đặt, trừ khi ADR ghi) · hoặc feature-based **khi ADR chốt kèm cây cụ thể** (không có cây trong ADR = không được coi là feature-based) hay **phẳng/tự chế** (mọi thứ 1 folder · tên tự đặt)? · (4) cây THẬT phải khớp pattern đã chốt — lệch = **BLOCKER**. Chưa làm 6.0 mà kết luận "cấu trúc ổn" = chưa soi cấu trúc.

| Kiểm gì | Tìm ở đâu | Nặng |
|---|---|---|
| a11y: contrast · label · role · focus order; semantic HTML; icon button có `aria-label`; modal focus trap + Escape; màu không là tín hiệu duy nhất | axe (mục 3) · `grep -rn "<div[^>]*onClick" src` | critical = BLOCKER · khác = MAJOR |
| **(6.0)** Cây THẬT khớp pattern đã chốt (`ref-frontend-pattern` §1 Vite `pages`·`components`·`hooks`·`api`·`stores`·`router` · hoặc feature-based) — không phẳng/tự chế | `find src -maxdepth 2 -type d` → **phân loại hình dạng** vs `arch §4`/ADR | lệch = BLOCKER |
| Không file/folder thừa: component/hook mồ côi, scaffold mẫu, import chết | `npx knip` nếu có; không có → grep tên export không ai import | MAJOR |
| Hằng số đặt đúng chỗ theo bảng 4 loại ở `stack-nextjs §3 Hằng số`: **(a)** role/status/type khai `string` thay union type — kể cả khi union đã có mà không dùng (ghi finding ở **field gốc**, không liệt kê từng chỗ so) · **(b)** route path / query key viết literal lặp ở nhiều file thay vì `constants/`. Hằng số nội bộ 1 file dùng = **đúng, KHÔNG ghi finding**. Format ngày/tiền dùng helper chung; text qua i18n nếu project có | Khối "hằng số" ở §3 Chạy máy | (a) (b) MAJOR · format/i18n MINOR |
| Test (`ref-frontend-test`): hành vi người dùng (query theo role/label/text, không className/testId); mock ở network (MSW/MockedProvider) — **dữ liệu mock có kiểu contract, path/mã lỗi đúng `arch §3`, `onUnhandledRequest: 'error'`** (mock lệch hệ thật = test xanh giả); mỗi màn chính có success · loading · error · submit lỗi · permission; không snapshot lớn; sửa bug có regression test | `grep -rn -e getByTestId -e toMatchSnapshot src` | MAJOR |

### Trục 7 — Lệch thứ đã chốt

| Kiểm gì | Tìm ở đâu | Nặng |
|---|---|---|
| Code làm khác một dòng `docs/DECISIONS.md` mà không có dòng mới đè lên | Mỗi dòng liên quan boundary → tìm chỗ code | MAJOR |
| **`amend-arch`** (PROTOCOL §3): mỗi thay đổi `docs/arch/*.md` sau khoá scope có dòng `DECISIONS` loại `amend-arch` · truy về AC/Mã màn đã khoá · chỉ THÊM · `consumes` khớp provider · không kèm sửa FEAT/mockup/PRD | `git log --oneline <mốc>..HEAD -- docs/` (`<mốc>` = commit đầu wave) → `git show` từng commit, đối chiếu `DECISIONS` | thiếu điều kiện = MAJOR · đổi/xoá surface đã giao = BLOCKER |
| Ui-kit / state lib / cách lưu token khác ADR | `package.json` so với ADR | MAJOR |
| Framework/version khác `TECHSTACK.md` khai (vd khai React 19 → code `19.x`; đúng Next/Vite đã chốt) | `package.json` vs `docs/TECHSTACK.md §1` | MAJOR |
| Wave ≥ 2: route/URL đã giao vẫn mở được (deep link cũ), không đổi nghĩa màn | Router so với `archive/wave-*/` | BLOCKER |
| Thuật ngữ trên UI lệch FEAT/Glossary | Đọc label | MINOR |

## 5. Report finding

Trả finding về cho phiên chính — MAIN ghi vào `STATE.md §Findings`. Mỗi finding một dòng:

```
[severity] file:dòng — [nguồn] hỏng thế nào → đề xuất
```

- `[nguồn]`: `[FEAT-X AC-2]` · `[Bảo mật: <nhóm>]` · `[stack-nextjs Forbidden: <cột Cấm>]` · `[DESIGN-SYSTEM §2 token]` · `[mockup <màn>]` · `[DECISIONS <ngày>]`.
- **BLOCKER** — AC không chạy · lủng bảo mật · UI không định dạng · lệch cấu trúc · phá surface đã giao.
  **MAJOR** — nên sửa trước bàn giao. **MINOR** — không chặn. Không chắc thì ghi MINOR kèm "cần kiểm chứng: <cách>" — **trừ khi chạm tiền · quyền · dữ liệu người khác**: giữ MAJOR + `không chắc` → xác minh chéo (verify.md Bước 2b), KHÔNG hạ MINOR.
  Ý thích cá nhân không bao giờ là BLOCKER.
- Re-review: mở đúng `file:dòng` MAIN báo đã sửa, xác nhận; còn lỗi → báo lại vì sao chưa hết.

## 6. Bốn luật cho mọi finding

1. **Hậu quả thật** — chuyện gì xảy ra với người dùng thật: mất dữ liệu · lộ dữ liệu · sai kết quả · AC
   không chạy · wave trước gãy. Viết không nổi câu này thì không phải finding.
2. **Trục sạch thì nói sạch** — ghi thẳng "trục N sạch" trong phần trả về; đừng bịa nhận xét cho có.
3. **Mở file ra đọc** — `file:dòng` phải là dòng đã đọc thật; không suy từ tên hàm.
4. **Không chắc → ghi MINOR kèm "cần kiểm chứng"** (chạm tiền · quyền · dữ liệu người khác → giữ MAJOR + `không chắc`, đi xác minh chéo — không hạ MINOR), cột `suggested fix` ghi **cách kiểm chứng**.

Góp ý **bảo trì/nhất quán được** (trục B) — khi nêu **chi phí cụ thể** hoặc **trích chuẩn** (cấu trúc chuẩn · `CONVENTIONS` · `DESIGN-SYSTEM`/Glossary). **Vẫn cấm khẩu vị thuần**: thích tên khác không lý do · trừu tượng "để sau dễ mở rộng" · tối ưu chưa đo · coverage%. Style tùy-ca → **mặc định tha**, chỉ nêu khi che mất ý.

## 7. Kết luận

- Sạch chỉ khi: không còn finding BLOCKER/MAJOR của boundary · typecheck/lint/build/test
  xanh · coverage ≥ 60% · axe 0 critical.
- Không spawn fix, không tự loop — phiên chính đọc findings, tự sửa, rồi gọi bạn re-review.
