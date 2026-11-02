---
name: ref-frontend-config
description: Mẫu cấu hình FE — package.json scripts, env vars, build config, FE-specific docker.
---

# Reference: Frontend Config Patterns

> Situational ref cho stack-nextjs. Load khi BUILD web target.
> **Purpose:** Mẫu cấu hình chuẩn cho frontend — package.json, .env, build tool config (Vite/Webpack), Dockerfile FE.
> **Tuning:** Theo framework + bundler.

## package.json scripts (chuẩn)

```json
{
  "name": "{name}",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "preview": "vite preview",
    "test": "vitest run",
    "test:watch": "vitest",
    "test:coverage": "vitest run --coverage",
    "lint": "eslint src --ext .ts,.tsx && stylelint \"src/**/*.{css,scss}\"",
    "lint:fix": "eslint src --ext .ts,.tsx --fix",
    "a11y": "vitest run --testPathPattern=a11y",
    "typecheck": "tsc --noEmit"
  }
}
```

## .env.example (FE)

```env
# API base URLs (Vite uses VITE_ prefix; CRA uses REACT_APP_)
VITE_API_BASE_URL=http://localhost:8080
VITE_API_TIMEOUT_MS=10000

# Auth
VITE_TOKEN_STORAGE=memory  # memory | httpOnlyCookie (NOT localStorage)

# Feature flags (optional)
VITE_FEATURE_NEW_DASHBOARD=true

# Sentry/observability (optional)
# VITE_SENTRY_DSN=
```

## docker-compose FE service entry

```yaml
services:
  {name}:
    build:
      context: ../../services/web/{name}
      dockerfile: Dockerfile
      target: production
    image: {project_name}/{name}:latest
    ports:
      - "${FE_PORT:-3000}:80"
    environment:
      # FE thường serve qua nginx — env baked vào build, không runtime
      VITE_API_BASE_URL: ${API_BASE_URL:-http://localhost:8080}
    depends_on:
      - {be_name}
    healthcheck:
      test: ["CMD", "wget", "--quiet", "--tries=1", "--spider", "http://localhost:80/"]
      interval: 10s
      timeout: 5s
      retries: 3
```

## Dockerfile FE (multi-stage)

```dockerfile
# Stage 1: Build
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

# Stage 2: Serve via nginx
FROM nginx:alpine AS production
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
```

## tsconfig.json (chuẩn)

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "bundler",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "jsx": "react-jsx",
    "paths": {
      "@/*": ["./src/*"]
    }
  },
  "include": ["src"]
}
```

## ESLint + Prettier (gợi ý)

```json
// .eslintrc.json
{
  "extends": [
    "eslint:recommended",
    "plugin:@typescript-eslint/recommended",
    "plugin:react/recommended",
    "plugin:react-hooks/recommended",
    "plugin:jsx-a11y/recommended",
    "prettier"
  ],
  "rules": {
    "no-console": ["warn", { "allow": ["warn", "error"] }],
    "@typescript-eslint/no-unused-vars": "error"
  },
  "overrides": [
    {
      "files": ["src/pages/**", "src/components/**"],
      "rules": {
        "no-restricted-imports": ["error", { "patterns": [
          { "group": ["**/api/*", "!**/api/errors"], "message": "page/component không gọi api/ trực tiếp — qua hooks/ (ref-frontend-pattern §3)" }
        ] }],
        "no-restricted-syntax": ["error", {
          "selector": "CallExpression[callee.name=/^use(Query|Mutation|InfiniteQuery)$/]",
          "message": "query/mutation đặt ở hooks/, page/component chỉ gọi hook (stack-nextjs §3)"
        }]
      }
    }
  ]
}
```
> Luật bám **thư mục chuẩn** (`src/api`, `src/pages`, `src/components`, `src/hooks` — `ref-frontend-pattern §1`), không bám alias: `'../api/x'`, `'@/api/x'`, `'~/api/x'` đều khớp `**/api/*`. Convention đo được giao cho máy (`npm run lint` trong `make check`) → chặn từ BUILD, review không phải phán.

```json
// .stylelintrc.json — devDependencies: stylelint (không cần config preset)
{
  "rules": {
    "color-no-hex": true,
    "unit-disallowed-list": ["px", { "ignoreProperties": { "px": ["/^border/", "outline", "outline-offset", "box-shadow"] } }]
  },
  "overrides": [
    { "files": ["src/styles/tokens.css"], "rules": { "color-no-hex": null, "unit-disallowed-list": null } }
  ]
}
```
> Token màu / spacing chỉ khai ở `src/styles/tokens.css` (`:root { --space-4: 16px; … }`), mọi chỗ khác dùng `var(--…)` (stack-nextjs §3 Styling).
> **Baseline cho dự án đang chạy** (bật luật lần đầu mà đỏ hàng loạt): KHÔNG tắt luật. Ghi 1 dòng `DECISIONS` (số vi phạm lúc bật + wave trả nợ), tạm hạ rule mới về `"warn"` → `capture_proof.py` đếm vi phạm toàn code mỗi wave, gate báo khi số đếm TĂNG. Trả hết nợ → về `"error"`.

## Forbidden config patterns

- Secret / API key / token trong `VITE_*`/`NEXT_PUBLIC_*` (hay source code) — các biến này nằm NGUYÊN trong bundle client, ai cũng đọc được. Chỉ base URL + flag công khai được để trong env công khai; secret giữ ở server/BFF
- Build dev với secret production — separate `.env.production`
- Disable ESLint cho cả file (`/* eslint-disable */`) — fix root cause
- Console.log trong production build — strip qua Vite/Webpack config
- `localStorage` cho JWT/auth token — XSS risk

## Khi nào tuning

- Framework khác (Vue/Nuxt): scripts khác, build tool khác
- SSR/SSG: thêm cấu hình server-side
- Mobile (React Native): cấu trúc + scripts riêng
- Micro-frontend: module federation config

Đồng bộ với `docs/adr/` (FE stack + ui-kit) + `docs/DESIGN-SYSTEM.md §2` (token).

