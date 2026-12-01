---
name: ref-python-test
description: "Pattern test cho MAIN viết ở BUILD — backend Python (pytest · TestClient · DB thật cùng engine với production · testcontainers-python cho Postgres · fake hệ ngoài khớp contract · đồng hồ tiêm được đọc APP_CLOCK_FIXED · pytest-cov 80%). Load khi BUILD target kind=backend stack=python."
---

# Reference: Python Test (MAIN viết ở BUILD)

> **Lưới an toàn của người làm** — chạy bằng `make test`, không thay TC nghiệm thu của `test-writer`. Viết CÙNG LÚC code (`/build` Bước 5).
> Idiom + forbidden: `stack-python`. Gate BUILD grep mã `FEAT-x AC-n` trong `tests/integration/`.

## 1. Tầng test + đặt ở đâu
| Tầng | Thư mục | Chạy gì | Không làm |
|---|---|---|---|
| **unit** | `tests/unit/` | 1 service/hàm thuần, repository + hệ ngoài thay bằng fake; đồng hồ `FakeClock` | không DB, không app |
| **integration** | `tests/integration/` | HTTP → api → service → repository → **DB thật**. **Mỗi AC in-scope ≥1 test ở đây, nhắc `FEAT-x AC-n` trong tên/docstring** · **mỗi luồng nghiệp vụ của wave 1 file `test_<luồng>_flow.py` đi trọn đầu→cuối** | không mock repository nội bộ |
| **migration** | `tests/integration/` | ≥1 test chạy `alembic upgrade head` trên DB trống rồi so với model (`alembic check` hoặc autogenerate rỗng) — bắt schema drift | — |

Ưu tiên (vỡ thì đau nhất): luật nghiệp vụ ở service (BR · bảng chính sách — hạn chót, hạn mức, trùng) → chuyển trạng thái → phân quyền + chủ sở hữu/tenant → validate → idempotency.

## 2. Đặt tên + cấu trúc
- Tên nói **hành vi + điều kiện**: `test_chan_dang_ky_sau_han_chot_17h` — không `test_1`, `test_create`.
- Thân theo Given / When / Then (comment 3 khối). Một test = một hành vi.
- Assert **kết quả nghiệp vụ + mã lỗi + envelope** (`CONVENTIONS §3`) và **đọc lại DB** sau API ghi; không assert chi tiết cài đặt.
- `pyproject.toml`: `[tool.pytest.ini_options] pythonpath = ["src"]`, `testpaths = ["tests"]`, `filterwarnings` chỉ cho cảnh báo đã hiểu (ghi lý do).

## 3. Thời gian — đồng hồ tiêm được
```python
# src/<pkg>/common/clock.py
class Clock(Protocol):
    def now(self) -> datetime: ...

class SystemClock:
    def now(self) -> datetime: return datetime.now(UTC)

class FixedClock:
    def __init__(self, at: datetime): self.at = at
    def now(self) -> datetime: return self.at

def clock_from_env(settings) -> Clock:          # APP_CLOCK_FIXED chỉ có hiệu lực ở APP_ENV=local
    fixed = os.environ.get("APP_CLOCK_FIXED", "")
    if settings.app_env == "local" and fixed:
        return FixedClock(datetime.fromisoformat(fixed))
    return SystemClock()
```
- Service nhận `clock` qua constructor/dependency; unit test truyền `FixedClock(datetime.fromisoformat("2026-10-15T17:00:01+07:00"))` → thử đủ 3 điểm biên.
- QC test hạn chót trên hệ thật bằng `scripts/qa_iso.py --mode frozen` (đặt `APP_CLOCK_FIXED`, giữ đúng tên biến) — compose phải khai `APP_CLOCK_FIXED: ${APP_CLOCK_FIXED:-}`, DB đọc qua biến URL `postgresql…://…/<db>` (qa_iso chỉ clone DB Postgres, cả hai mode — DB SQLite: qa_iso chưa hỗ trợ, QC đi vế "set field ngày trực tiếp" của `specialist-testing` hàng Thời gian).

## 4. Integration — DB thật, cùng engine với production
```python
# tests/conftest.py
@pytest.fixture(scope="session")
def db_url():
    with PostgresContainer("postgres:16-alpine", driver="psycopg") as pg:   # testcontainers-python; image/driver theo TECHSTACK
        yield pg.get_connection_url()

@pytest.fixture
def client(db_url, tmp_path):
    app = create_app(Settings(database_url=db_url, app_env="test"), clock=FixedClock(T0), gateway=FakeGateway())
    with TestClient(app) as c:          # `with` để lifespan (migration, kết nối) chạy thật
        yield c
```
- **Production dùng SQLite** (ADR chọn) → test dùng **file SQLite trong `tmp_path`** đúng các PRAGMA của production (WAL, foreign_keys), không `:memory:`. Production Postgres → **không** dùng SQLite trong test.
- Code nền async (dispatcher, worker) gọi từ test qua `client.portal.call(...)` — gọi thẳng ngoài loop của app sẽ `RuntimeError: no running event loop`.
- **Hệ ngoài**: fake có kiểu khớp contract (`arch §3`) tiêm qua `create_app(**deps)` · HTTP client thì `httpx.MockTransport` (hoặc respx) tại base-url cấu hình — assert đã gọi đúng path/body. Tiến trình con (CLI ngoài) → script giả trong `tests/`, in UTF-8.
- Dữ liệu: mỗi test tự tạo qua factory (`make_employee(dept="IT")`), DB dọn theo test (truncate / DB mới mỗi test) — **độc lập thứ tự**.
- Phân quyền: 2 user A/B (khác phòng/tenant) — B gọi id của A → 403/404 đúng `arch §3`.
- Idempotency: gửi cùng `Idempotency-Key` 2 lần → 1 bản ghi, response lần 2 giống lần 1.

## 5. Coverage + chạy
`uv run pytest --cov=<pkg> --cov-fail-under=80` nằm trong `make check`. Coverage là sàn, không phải mục tiêu: test chỉ để tăng % (assert rỗng, gọi hàm không kiểm kết quả) = cấm.

## 6. Cấm
SQLite/DB nhúng khi production là Postgres · mock repository/service nội bộ trong integration · `time.sleep` (dùng chờ có điều kiện) · `datetime.now()` trong code nghiệp vụ · test phụ thuộc thứ tự · `@pytest.mark.skip` không lý do · sửa test cho xanh khi code sai.
