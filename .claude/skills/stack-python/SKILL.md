---
name: stack-python
description: "Stack backend Python (FastAPI + SQLAlchemy 2 + Alembic + pydantic, quản lý gói bằng uv) — scaffold · convention · make · config · §review (forbidden patterns cho reviewer/bug-hunter). Load khi target kind=backend stack=python. Version + framework thật do docs/TECHSTACK.md + ADR chốt."
---

# stack-python

> Idiom Python (cross-stack ở `docs/CONVENTIONS.md`; bảo mật ở `SECURITY.md`). Test: **`ref-python-test`**.
> Load khi BUILD/VERIFY target có frontmatter `kind: backend, stack: python`. TECHSTACK/ADR chọn khác (Django, Flask, async ORM…) → **ADR thắng**, giữ nguyên các luật tầng/biên/§review bên dưới.

## §1 Khi load
BUILD target backend (scaffold/code) · VERIFY (reviewer/bug-hunter đọc **§review**; lệnh máy = `make check` của target).

## §2 Scaffold
- Vào `services/boundaries/<name>/`. `uv init --package` (layout `src/`, build backend theo TECHSTACK) · `uv add` từng dependency theo TECHSTACK — **commit `uv.lock`**. Python đúng version TECHSTACK (`requires-python`).
- **Cây Layered** (default — Hexagonal chỉ khi có ADR):
  ```
  src/<pkg>/
    main.py            # create_app(settings=None, **deps) — factory, test tiêm phụ thuộc giả qua tham số
    config.py          # Settings đọc env (một chỗ)
    common/            # db.py (engine/session + health `SELECT 1`) · envelope.py · errors.py (ErrorCode StrEnum + BusinessError + handler) · clock.py · logging.py
                       #   · paging.py (PageQuery + paginate) · spi.py (Protocol đảo chiều phụ thuộc giữa module — khi cần)
    adapters/          # client hệ ngoài (HTTP · subprocess · SDK) cài Protocol của nơi dùng, tiêm qua create_app(**deps)
    migrations/        # Alembic (env.py + versions/)
    <domain>/          # api.py (router) · schemas.py (pydantic DTO) · service.py · repository.py · models.py (ORM)
                       #   · public.py (cửa công khai cho module khác: Protocol + DTO — khi có module khác gọi)
                       #   service.py gánh nhiều nhóm use case → service/ nhiều file theo nhóm (lifecycle.py · approval.py · queries.py…)
                       #   + rules.py (luật thuần, không I/O) — CONVENTIONS §9 "Gốc theo nghiệp vụ"
  tests/unit/ · tests/integration/ · tests/conftest.py
  ```
- **Test kiến trúc NGAY lúc scaffold** (`CONVENTIONS §9`) — `uv add --dev import-linter`, khai trong `pyproject.toml` (ruff `TID251` có sẵn):
  ```toml
  [tool.importlinter]
  root_package = "<pkg>"
  [[tool.importlinter.contracts]]          # chiều tầng trong mỗi module
  name = "api → service → repository → models"
  type = "layers"
  containers = ["<pkg>.<domain1>", "<pkg>.<domain2>"]   # mọi module nghiệp vụ
  layers = ["(api)", "(service)", "(repository)", "(models)"]
  [[tool.importlinter.contracts]]          # gọi chéo module chỉ qua public.py
  name = "module độc lập — chéo qua <module>.public"
  type = "independence"
  modules = ["<pkg>.<domain1>", "<pkg>.<domain2>"]
  ignore_imports = ["<pkg>.** -> <pkg>.*.public"]
  unmatched_ignore_imports_alerting = "none"
  [tool.ruff.lint.flake8-tidy-imports.banned-api]   # query chỉ ở repository
  "sqlalchemy.select".msg = "query chỉ ở repository"
  "sqlalchemy.update".msg = "query chỉ ở repository"
  "sqlalchemy.delete".msg = "query chỉ ở repository"
  "sqlalchemy.text".msg = "query chỉ ở repository"
  [tool.ruff.lint.per-file-ignores]        # nơi được dùng: repository · DDL trong models · migration · health DB · test
  "**/repository.py" = ["TID251"]
  "**/models.py" = ["TID251"]
  "**/migrations/**" = ["TID251"]
  "**/common/db.py" = ["TID251"]
  "tests/**" = ["TID251"]
  ```
  Bật bằng `extend-select = ["TID"]` (không ghi đè bộ luật mặc định). Module mới → thêm vào `containers` + `modules`. Dự án đang chạy đỏ hàng loạt (`CONVENTIONS §9`): chỗ bỏ qua là `ignore_imports` / `per-file-ignores`.
- **Migration Alembic + health NGAY lúc scaffold**: `/health/live` (sống) · `/health/ready` (`SELECT 1`), trả envelope.
- **Dockerfile multi-stage**: stage build `uv sync --frozen --no-dev --no-install-project` TRƯỚC khi COPY `src/` (cache lớp) → stage chạy `python:<ver>-slim`, user không phải root, **`EXPOSE <port>`** (`qa_iso` lấy cổng từ đây), CMD uvicorn `--factory`.
- **Healthcheck compose không dùng `curl`** (image slim không có): `["CMD","python","-c","import urllib.request,sys; sys.exit(urllib.request.urlopen('http://localhost:<port>/health/ready').status!=200)"]`.
- Artifact local → `deployment/local/`. `git commit`.

## §3 Convention (Python — bắt buộc)
- **Tầng**: `api.py` (nhận DTO, validate, gọi service — KHÔNG chạm session/ORM) → `service.py` (nghiệp vụ, transaction, publish) → `repository.py` (**nơi DUY NHẤT** gọi `select()` / `session.execute` / SQL). Service không viết query; repository không chứa luật nghiệp vụ.
- **DTO**: pydantic ở `schemas.py`; JSON theo `CONVENTIONS §3` (camelCase qua `alias_generator`, `populate_by_name`). **KHÔNG trả ORM model** ra response, không nhận ORM model làm request. `response_model` khai rõ kiểu.
- **Envelope + lỗi** (`CONVENTIONS §3–4`): `ErrorCode(StrEnum)` theo domain · `BusinessError(code, http_status)` raise ở service · **handler tập trung** ở `common/errors.py` (gồm `RequestValidationError` → `additionalData: [{field, code}]`) — KHÔNG `HTTPException` rải trong service, KHÔNG try/except trong router để tự dựng lỗi.
- **Hằng số**: tập đóng (role · status · type) → `StrEnum`, so bằng enum không bằng chuỗi · tham số nghiệp vụ/vận hành (TTL, hạn mức, giờ ca) → `Settings` (default ở một chỗ) · hằng nội bộ một module → `_TEN_HANG` đầu file.
- **Config + secret**: `Settings` đọc `os.environ` một lần (pydantic-settings nếu TECHSTACK có) · secret qua env hoặc `*_FILE` (Docker secrets) · **tên biến khớp đúng** `TECHSTACK §3` = compose = `.env.example` = `Settings` (lệch tên = container nhận rỗng). Profile qua `APP_ENV`, **không default `local`** (SECURITY §4) · sau reverse proxy: uvicorn `--proxy-headers --forwarded-allow-ips=<IP proxy>` (SECURITY §4).
- **DB / transaction**: SQLAlchemy 2 style `select()` · session theo request (dependency) · transaction mở/đóng ở **service** (luật transaction + danh sách: `CONVENTIONS §9`) · danh sách qua `PageQuery` + `paginate` (`common/paging.py`), không `.all()` rồi lọc bằng list comprehension.
- **Migration**: Alembic, chạy qua `make migrate` (hoặc lifespan nếu ADR chọn) · autogenerate xong **đọc lại** revision (luật additive: `CONVENTIONS §9`) · SQLite → `render_as_batch=True`.
- **Thời gian**: datetime **aware UTC** (không naive) · múi giờ nghiệp vụ bằng `zoneinfo.ZoneInfo` + dependency `tzdata` (Windows không có dữ liệu múi giờ) · SQLite không giữ tz → `TypeDecorator` UTC. **Đồng hồ tiêm được**: code nghiệp vụ nhận `Clock` (không gọi `datetime.now()` trần); `Clock` đọc `APP_CLOCK_FIXED` **chỉ khi `APP_ENV=local`** (QC test hạn chót bằng `qa_iso --mode frozen` — mẫu ở `ref-python-test §3`).
- **Async**: chọn MỘT kiểu theo ADR (sync hoặc async toàn tuyến) · trong `async def` KHÔNG gọi I/O chặn (`requests`, driver sync, `time.sleep`) — dùng client async hoặc `run_in_threadpool`.
- **Mở rộng & hệ ngoài** (`CONVENTIONS §9` dấu hiệu thiết kế lệch): dispatch theo loại → `dict[StrEnum, handler]`, không chuỗi `if typ == "…"` · hệ ngoài (HTTP · subprocess · SDK LLM) → `Protocol` + adapter ở `adapters/`, tiêm qua `create_app(**deps)` như `Clock` — service không `import httpx` / `subprocess` trực tiếp.
- **Pattern chung → Python** (`CONVENTIONS §9`): **chéo module** → module đưa ra `public.py` (`Protocol` + DTO) cho module khác; module khác chỉ import `<module>.public`, không import `service` / `repository` / `models` của nhau (gác bằng contract `independence` — §2) · **chuyển trạng thái** → `rules.py` khai `_ALLOWED: dict[Status, frozenset[Status]]` + `ensure_transition(src, dst)` raise `BusinessError(ErrorCode.INVALID_TRANSITION)` · **khoá lạc quan** → `version: Mapped[int]` + `__mapper_args__ = {"version_id_col": version}`, `StaleDataError` → handler tập trung trả 409 · **trừ số lượng** → `update(...).where(T.balance >= x).values(balance=T.balance - x)`, `rowcount == 0` → `BusinessError` · **tìm kiếm** → `common/paging.py`: `PageQuery` (pydantic: `page` · `size ≤ 100` · `sort` theo whitelist) + `paginate(stmt, q, sortable)` trả `PageResponse` — mọi list API dùng chung · **retry** → trong adapter, chỉ `httpx.TransportError` / timeout / 5xx, backoff + trần (`tenacity` chỉ khi TECHSTACK có).
- **Idempotency**: webhook · callback · job · POST mà ADR đòi `Idempotency-Key` → bảng khoá + kiểm trước khi ghi, trả lại kết quả cũ khi lặp.
- **Logging**: JSON thật (formatter `json.dumps`, không ghép chuỗi giả JSON) · middleware `X-Request-ID` → `contextvars` → mọi dòng log mang `traceId` (`CONVENTIONS §3`) · không log secret/token/PII/full body.

## §4 make (điền thân vào `services/boundaries/<name>/Makefile` — root Makefile dispatch tới)
```
dev     : uv run uvicorn <pkg>.main:create_app --factory --reload --port <port>
check   : uv sync --frozen && uv run ruff check && uv run ruff format --check && uv run lint-imports && uv run mypy src && uv run pytest --cov=<pkg> --cov-fail-under=80
test    : uv run pytest
migrate : uv run alembic upgrade head
```
`deploy` chỉ chạy qua `/ship` (chưa tới SHIP thì in lý do rồi thoát lỗi) · `doctor` gọi `/health/ready` của app đang chạy (không phải `uv --version`).

## §5 Máy dev Windows (gotcha đã gặp)
`ZoneInfoNotFoundError` → thêm `tzdata` · subprocess in tiếng Việt `UnicodeEncodeError: 'charmap'` → `PYTHONUTF8=1` / `sys.stdout.reconfigure(encoding="utf-8")` · module `pwd`, `os.chmod 600`, `getpass.getuser()` hỏng/khác trên Windows → bọc hoặc tránh trong code chạy cả hai nơi · đường dẫn có dấu cách + tiếng Việt → `pathlib`, không ghép chuỗi.

## §review  (reviewer/bug-hunter soi TỪNG DÒNG — forbidden patterns Python)
Máy đã gác trong `make check` (không grep lại): query ngoài repository (ruff `TID251`) · chiều tầng + gọi chéo module (`lint-imports`) · `except:` trần (ruff `E722`). Lệnh soi nhanh (`P=src/<pkg>`): `grep -rnE "session\.(execute|scalars?|get)\(" $P/*/api.py` (router chạm session) · `grep -rn "datetime.now()\|utcnow()\|date.today()" $P` (đồng hồ trần) · `grep -rnE "f\"(SELECT|UPDATE|DELETE|INSERT)|\.format\(.*(SELECT|WHERE)" $P` (nối chuỗi SQL) · `grep -rn "except Exception: *pass" $P` · `grep -rn "HTTPException" $P --include=service.py --include="*/service/*.py"` · SCA: `uvx pip-audit` (`SECURITY.md`).

| Cấm | Hậu quả thật | Thay bằng |
|---|---|---|
| Query (`select`/`execute`/SQL) trong service hoặc router | Luật nghiệp vụ và truy cập dữ liệu trộn — lọc tenant/chủ sở hữu bị quên ở một nhánh | Gọi hàm repository |
| Trả ORM model / nhận ORM model làm request | Lộ field nội bộ; client tự set `role`/`tenant_id`/`status` | pydantic DTO ở `schemas.py` |
| Lấy `user_id`/`tenant_id`/role từ body/query/header client | Client tự khai là người khác | Lấy từ auth dependency |
| `get(id)` không kèm chủ sở hữu/tenant | User A đổi id đọc/sửa được của B | Repository lọc theo owner/tenant |
| Nối chuỗi/f-string input vào SQL; sort theo cột client gửi | SQL injection; dò cột | Bind param; whitelist cột sort |
| `.all()` rồi lọc/cắt trang bằng Python | Nạp cả bảng mỗi request — chậm dần, có thể hết RAM | Lọc + `limit/offset` ở DB |
| Sửa revision Alembic đã chạy · `Base.metadata.create_all` ngoài test | Schema lệch giữa máy; mất kiểm soát migration | Revision mới |
| `datetime.now()` / `utcnow()` / datetime naive trong nghiệp vụ | Không test được hạn chót; lệch múi giờ | `Clock` tiêm vào · aware UTC |
| I/O chặn trong `async def` | Một request chậm chặn cả event loop | Client async / threadpool |
| Gọi HTTP chậm trong transaction · publish trước commit | Giữ connection; consumer nhận dữ liệu đã rollback | Ngoài transaction · sau commit |
| `except:` trần / nuốt lỗi / trả 200 khi lỗi | Client tưởng thành công; lỗi mất khỏi log | `BusinessError` + handler tập trung |
| `HTTPException` trong service · tự dựng JSON lỗi trong router | Mỗi chỗ một shape lỗi, FE parse lệch | `BusinessError(ErrorCode…)` |
| Webhook/job/POST có `Idempotency-Key` theo ADR mà không dedup | Retry = ghi hai lần | Bảng khoá idempotency |
| Hardcode secret/URL/timeout · tên env lệch TECHSTACK §3 | Secret vào git; container nhận giá trị rỗng | `Settings` + env · lỡ commit → xoay key |
| Log secret/token/PII · log giả JSON ghép chuỗi | Log thành kho dữ liệu nhạy cảm; công cụ log parse hỏng | Formatter JSON + mask |
| `requests`/`httpx` gọi thẳng trong service, không timeout | Treo khi đối tác chậm | Client bọc ở `adapters/`, timeout từ config |
| `pickle`/`eval`/`yaml.load` trên dữ liệu ngoài | Thực thi mã tuỳ ý | `json` · `yaml.safe_load` |
| DB nhúng khác DB thật trong test (SQLite khi prod Postgres) | Che lỗi dialect/JSONB/timezone tới lúc chạy thật | `ref-python-test §4` |

## §done
`make check` xanh (§4); file chỉ trong `services/boundaries/{name}/`; KG cập nhật.
