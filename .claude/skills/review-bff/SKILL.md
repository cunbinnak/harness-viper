---
name: review-bff
description: Checklist review kind=bff cho reviewer/bug-hunter ở /verify — soi BFF GraphQL theo 6 trục (AC · bảo mật gateway · Forbidden patterns · schema/orchestration · test/cấu trúc · lệch thứ đã chốt). Mỗi mục có lệnh tìm và chỗ nhìn.
---

# Review BFF

> Checklist review kind=bff — reviewer/bug-hunter load ở /verify khi boundary là kind này. Report: [BLOCKER/MAJOR/MINOR]+file:dòng+hỏng-thế-nào+đề-xuất.

Bạn soi code với con mắt độc lập — **bạn không phải người viết nó**, và đó là giá trị của bạn.
Chỉ đọc. Không hỏi user.

## 1. Nạp trước

| Đọc | Để soi |
|---|---|
| `docs/feat/FEAT-*.md` boundary đảm nhận | trục 1 |
| `docs/arch/{name}.md §3 API` (schema GraphQL) · integration backend trong `docs/arch/{name}.md` (hợp đồng backend) | trục 4 |
| `docs/arch/{name}.md §6` ca biên | trục 1 |
| `docs/PERSONAS.md §2` (ma trận vai × hành động) | trục 2 |
| skill `stack-bff` §review + §Done — **ĐÃ nạp ở Bước 0 (định nghĩa agent), KHÔNG Read lại** | trục 3, 5 |
| `docs/DECISIONS.md` · `docs/adr/ADR-*.md` | trục 6 |
| Wave ≥ 2: `docs/BACKWARD-COMPAT.md` §1 (field/type đã giao) · `archive/wave-*/` | trục 4 |

## 2. Phạm vi

Code ở `services/bff/{name}/`.

- **Vòng 1** (lượt review đầu tiên của wave): wave 1 soi **cả boundary**; wave ≥2 chỉ soi phần code đổi từ lúc đóng wave trước (mốc: `git log -1 --format=%H -- archive/wave-<N-1>`, rồi `git diff --stat <mốc>..HEAD` trong thư mục target ở trên) cộng chỗ cũ mà phần đổi gọi tới.
- **Re-review** — đã review vòng trước → soi `git diff --stat <mốc>..HEAD` (`<mốc>` = commit MAIN ghi trong prompt, thường là HEAD của lượt trước) rồi `git diff <mốc>..HEAD`, và với **mỗi**
  finding của boundary MAIN báo đã sửa: mở đúng `file:dòng`, lỗi hết thật chưa. Mốc không còn trong git → soi cả boundary.

## 3. Chạy máy trước — đỏ là finding luôn

> **Chỉ `reviewer` chạy mục này, MỘT lần ở lượt đầu** (`bug-hunter` không chạy — hai agent chạy song song = build trùng, tranh khoá thư mục build). Lượt rà lại: KHÔNG chạy lại build/test — đọc kết quả `make check` của commit mới ở `tracking/wave-N/proof.json`; chỉ chạy lại grep của finding đang rà.

```bash
# script phải tồn tại — `npm run -s` thiếu script thì exit 1 KHÔNG in gì. Thiếu = BLOCKER
for s in typecheck lint build test schema:check; do node -e "process.exit(require('./package.json').scripts?.['$s']?0:1)" || echo "MISSING script: $s"; done
npm run typecheck; npm run lint; npm run build
npx vitest run --coverage --coverage.include='src/**/*.ts' --coverage.reporter=text-summary   # ngưỡng bff 70% — thiếu include = số ảo
npm run schema:check              # in SDL từ code-first + diff với bản đã giao: chỉ được thêm
# hằng số (stack-bff §3): field tập đóng khai String · tên header lặp literal (MAJOR)
grep -rnE "(role|status|type)\w*: ?(String|string)" src
grep -rhoiE "['\"]x-[a-z-]+['\"]" src | sort | uniq -c
```
Đỏ → BLOCKER `type=test`. Coverage < 70% → BLOCKER. `schema:check` báo breaking → BLOCKER.

## 4. Soi theo trục

`grep` chỉ để **tìm chỗ phải đọc** — mọi dòng dưới đây kết thúc bằng mở file ra đọc.

### Trục 1 — Đúng AC

| Kiểm gì | Tìm ở đâu | Nặng |
|---|---|---|
| Mọi AC cần dữ liệu có query/mutation/field phục vụ đúng | AC → operation trong `arch/{name}.md §3 API` → resolver | không thấy = BLOCKER · làm nửa = MAJOR |
| Ca biên `arch/{name}.md §6` kiểm ở resolver/backend, không trông vào client | Mỗi dòng không `n/a` → tìm chỗ chặn | BLOCKER |

### Trục 2 — Bảo mật gateway (6 nhóm)

| Nhóm | Kiểm gì | Tìm ở đâu | Nặng |
|---|---|---|---|
| Secret | Không secret trong code; `.env` không vào git | lệnh (a) · `git ls-files .env*` | BLOCKER — lỡ commit thì **xoay key** |
| | Không log token/Authorization/PII | `grep -rni -e "console\..*token" -e "logger\..*token" -e "console\..*authorization" -e "logger\..*authorization" src` | BLOCKER |
| Đầu vào | Arg truyền xuống backend được validate; không nối raw vào URL/query downstream (injection/SSRF) | `grep -rn '${[^}]*args\.' src` (template string ghép args) | BLOCKER |
| | Input type có ràng buộc (độ dài, định dạng) | Đọc SDL input | MAJOR |
| Danh tính & phân quyền | Token verify ở context factory; resolver đọc identity từ context, không từ args | `grep -rn -e args.userId -e args.tenantId -e args.role src` | BLOCKER |
| | Không decode JWT lại trong resolver; identity forward xuống backend qua header | `grep -rn -e jwtDecode -e "jwt.decode" -e "verify(" src/resolvers` | MAJOR |
| | Field/operation theo vai có chặn (directive hoặc check resolver); mỗi ô `cấm` của ma trận có chỗ chặn | Từng ô `cấm` → operation tương ứng | BLOCKER |
| Đường ra | Introspection tắt ở prod; có depth + complexity limit | `grep -rn -e introspection -e depthLimit -e createComplexityLimitRule -e costAnalysis src` | BLOCKER |
| | Không trả nguyên lỗi backend (stack, message nội bộ); có `formatError` mask | `grep -rn formatError src` | MAJOR |
| | Rate limit per user/tenant cho mutation ghi/đăng nhập (theo ADR) | Config server/plugin; ADR không nói → MINOR "cần kiểm chứng" | MAJOR |
| Dữ liệu | Schema không expose field nhạy cảm (hash, cờ nội bộ) | `grep -rni -e password -e hash -e secret -e internal --include=*.ts --include=*.graphql src/schema src/resolvers` (code-first: schema là file `.ts`) | BLOCKER |
| | Cache per-user có `userId`/`tenantId` trong key; không cache global dữ liệu theo vai | `grep -rn -e "redis." -e cacheKey -e cacheControl src` | BLOCKER |
| Phụ thuộc | Không lib có CVE nghiêm trọng | `npm audit --omit=dev --audit-level=high` | MAJOR |

```bash
# (a) secret hardcode
grep -rnE "(api[_-]?key|secret|password|token)\s*[:=]\s*[\"'][A-Za-z0-9_-]{12,}" src
```

### Trục 3 — Forbidden patterns

Mở `stack-bff` §review, đi **TỪNG dòng** bảng. Mỗi dòng tìm được trong code → một finding:
`description` mở bằng `[stack-bff §review: <cột Cấm>]`, `hậu quả thật` lấy từ cột `Hậu quả thật` (viết cụ thể
cho chỗ này), `suggested fix` từ cột `Thay bằng`. Lệnh tìm cho các dòng chưa có ở trục 2:

```bash
grep -rn -e "prisma." -e knex -e "pool.query" -e mongoose src/resolvers     # resolver chạm DB
grep -rn -A3 "Promise.all" src/resolvers | grep "\.map("                     # gọi từng item thay vì DataLoader
grep -rn "new DataLoader" src          # mở từng chỗ: tạo trong context factory (mỗi request) hay module-level
grep -rniE "price|total|discount|eligib" src/resolvers                      # nghiệp vụ trong resolver
```

### Trục 4 — Schema và orchestration

| Kiểm gì | Tìm ở đâu | Nặng |
|---|---|---|
| SDL additive: chỉ thêm field/type hoặc `@deprecated`; không remove/rename/đổi type | Mục 3 `schema:check` · `git diff <mốc>..HEAD -- src/schema "*.graphql"` (code-first: không có `.graphql` thì diff rỗng KHÔNG có nghĩa là sạch) | BLOCKER |
| Wave ≥ 2: field/type trong `docs/BACKWARD-COMPAT.md` §1 còn nguyên nghĩa | So SDL với ledger | BLOCKER |
| DataLoader cho mọi field quan hệ; không gọi backend trong vòng lặp; N+1 kiểm qua log/trace của test | Lệnh trục 3 | MAJOR |
| Error mapping: HTTP backend → `extensions.code` (`UNAUTHENTICATED` · `FORBIDDEN` · `BAD_USER_INPUT` · `INTERNAL`) khớp integration trong `arch/{name}.md`; lỗi nghiệp vụ biết trước không gộp `INTERNAL` | `grep -rn extensions src` | MAJOR |
| Resolver gọi đúng endpoint theo integration backend trong `docs/arch/{name}.md`; có timeout + xử lỗi downstream | Đọc datasource/client | MAJOR |
| Pagination kiểu Relay `Connection` cho list | Đọc SDL | MAJOR |
| Hằng số theo `stack-bff §3 Hằng số`: role/status/type là GraphQL enum, không `String` · tên header/prefix cache key khai một nơi, không lặp literal giữa datasource/context | Khối "hằng số" ở §3 Chạy máy | MAJOR |

### Trục 5 — Test và cấu trúc

> **BƯỚC 5.0 — SOI HÌNH DẠNG CÂY TRƯỚC (đọc nội dung code KHÔNG thay được).**
> (1) cách tổ chức chốt ở `arch §4`/ADR (resolver/loader/schema theo module/domain)? · (2) `find src -type d` dump cây THẬT · (3) **phân loại** hình dạng · (4) khớp cấu trúc đã chốt — lệch/phẳng/tự chế = **MAJOR**.

| Kiểm gì | Tìm ở đâu | Nặng |
|---|---|---|
| Unit resolver + mapper; integration mock backend; test chứng minh DataLoader batch | `find src -name "*.spec.ts" -o -name "*.test.ts"` · đọc test loader | MAJOR |
| **(5.0)** Cây THẬT khớp cách tổ chức đã chốt (module/domain: resolver·loader·schema) — không phẳng/tự chế; naming `{type}.resolver.ts`·`{entity}.loader.ts`·`{domain}.graphql`·`*.spec.ts` | `find src -type d` → **phân loại hình dạng** vs `arch §4`/ADR | lệch = MAJOR |
| KG của boundary có operations + loaders + cache key strategy | `knowledge-base/{name}.md` | MINOR |

### Trục 6 — Lệch thứ đã chốt

| Kiểm gì | Tìm ở đâu | Nặng |
|---|---|---|
| Code làm khác một dòng `docs/DECISIONS.md` mà không có dòng mới đè lên | Mỗi dòng liên quan boundary → tìm chỗ code | MAJOR |
| **`amend-arch`** (PROTOCOL §3): mỗi thay đổi `docs/arch/*.md` sau khoá scope có dòng `DECISIONS` loại `amend-arch` · truy về AC/Mã màn đã khoá · chỉ THÊM · `consumes` khớp provider · không kèm sửa FEAT/mockup/PRD | `git log --oneline <mốc>..HEAD -- docs/` (`<mốc>` = commit đầu wave) → `git show` từng commit, đối chiếu `DECISIONS` | thiếu điều kiện = MAJOR · đổi/xoá surface đã giao = BLOCKER |
| Thư viện/cách dựng schema khác ADR (code-first vs SDL, server lib) | `package.json` so với ADR | MAJOR |
| Framework/version (Node · Apollo/server lib) khác `TECHSTACK.md` khai | `package.json` (+ `.nvmrc`) vs `docs/TECHSTACK.md §1` | MAJOR |
| Tên type/field lệch thuật ngữ FEAT/Glossary | Đọc SDL | MINOR |

## 5. Report finding

Trả finding về cho phiên chính — MAIN ghi vào `STATE.md §Findings`. Mỗi finding một dòng:

```
[severity] file:dòng — [nguồn] hỏng thế nào → đề xuất
```

- `[nguồn]`: `[FEAT-X AC-2]` · `[Bảo mật: <nhóm>]` · `[stack-bff §review: <cột Cấm>]` · `[arch/{name}.md integration]` · `[DECISIONS <ngày>]`.
- **BLOCKER** — AC không có dữ liệu · lủng bảo mật · rò dữ liệu giữa người dùng · schema breaking.
  **MAJOR** — nên sửa trước bàn giao. **MINOR** — không chặn. Không chắc thì ghi MINOR kèm "cần kiểm chứng: <cách>" — **trừ khi chạm tiền · quyền · dữ liệu người khác**: giữ MAJOR + `không chắc` → xác minh chéo (verify.md Bước 2b), KHÔNG hạ MINOR.
  Ý thích cá nhân không bao giờ là BLOCKER.
- Re-review: mở đúng `file:dòng` MAIN báo đã sửa, xác nhận; còn lỗi → báo lại vì sao chưa hết.

## 6. Bốn luật cho mọi finding

1. **Hậu quả thật** — chuyện gì xảy ra với người dùng thật: mất dữ liệu · lộ dữ liệu · sai kết quả · AC
   không chạy · wave trước gãy. Viết không nổi câu này thì không phải finding.
2. **Trục sạch thì nói sạch** — ghi thẳng "trục N sạch" trong phần trả về; đừng bịa nhận xét cho có.
3. **Mở file ra đọc** — `file:dòng` phải là dòng đã đọc thật; không suy từ tên hàm.
4. **Không chắc → ghi MINOR kèm "cần kiểm chứng"** (chạm tiền · quyền · dữ liệu người khác → giữ MAJOR + `không chắc`, đi xác minh chéo — không hạ MINOR), cột `suggested fix` ghi **cách kiểm chứng**.

Góp ý **bảo trì/nhất quán được** (trục B) — khi nêu **chi phí cụ thể** hoặc **trích chuẩn** (cấu trúc chuẩn · `CONVENTIONS` · Glossary). **Vẫn cấm khẩu vị thuần**: thích tên khác không lý do · trừu tượng "để sau dễ mở rộng" · tối ưu chưa đo · coverage%. Style tùy-ca → **mặc định tha**, chỉ nêu khi che mất ý.

## 7. Kết luận

- Sạch chỉ khi: không còn finding BLOCKER/MAJOR của boundary · typecheck/lint/test
  xanh · coverage ≥ 70% · schema additive.
- Không spawn fix, không tự loop — phiên chính đọc findings, tự sửa, rồi gọi bạn re-review.
