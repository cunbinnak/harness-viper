#!/usr/bin/env python3
"""capture_proof.py — HARNESS sinh bằng chứng RUNTIME → tracking/wave-N/proof.json.

Chạy `make check` + curl health endpoint. gate.py đọc proof (MÁY-sinh) thay vì tin checkbox STATE
→ chống fake tiến độ (State=running / tick tay chưa đủ; app phải thật xanh + trả 2xx).

proof.json CHỈ file này ghi (Python I/O, không qua Write tool); `guard_proof` chặn Write/Edit tool đụng
→ agent không giả được (chống "test xanh nhờ H2" / "dev-done ≠ runnable").
Ghi kèm commit code mới nhất của `services/` + còn sửa dở không → gate đòi proof đúng commit hiện tại
(sửa code sau lần chụp = proof cũ, phải chụp lại).

Health PER-TARGET tự suy: đọc ROADMAP §1 cột Target (name+kind) + `docker compose ps` (health Docker tự chấm
per service; service-name = target-name theo convention infra-local-dev/ref-*-config) → không cần gõ URL/port.
Thiếu/không-healthy target container hoá (backend/bff/web) nào = proof đỏ. Mobile (emulator) không proof qua docker.
Desktop: chạy `make -C services/desktop/<name> doctor` (bản đóng gói `--smoke`, exit 0 = healthy).

Usage: python scripts/capture_proof.py [--wave N] [--compose deployment/local/docker-compose.yml]
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def state_wave() -> str:
    try:
        m = re.search(r"Wave\s*:\s*(\d+)", (ROOT / "STATE.md").read_text(encoding="utf-8"))
        return m.group(1) if m else ""
    except OSError:
        return ""


def run_check() -> dict:
    """`make check` theo hợp đồng 6 lệnh. Thiếu make → ĐỎ kèm cách cài, KHÔNG tự chạy lệnh thay (xanh giả)."""
    try:
        p = subprocess.run(["make", "check"], cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=1800)
        return {"ok": p.returncode == 0, "code": p.returncode, "tail": (p.stdout + p.stderr)[-400:]}
    except FileNotFoundError:
        return {"ok": False, "code": -1, "tail": "không có `make` — cài theo README §Yêu cầu máy "
                "(Windows: Git for Windows + `winget install ezwinports.make`, chạy trong Git Bash)"}
    except Exception as e:
        return {"ok": False, "code": -1, "tail": str(e)[:200]}


def _read(rel: str) -> str:
    try:
        return (ROOT / rel).read_text(encoding="utf-8")
    except OSError:
        return ""


def wave_targets(wave: str) -> list[tuple[str, str]]:
    """ROADMAP §1 cột Target của dòng `wave` → [(name, kind)]. Ô: `name (kind), name (kind)`."""
    text = re.sub(r"<!--.*?-->", "", _read("docs/ROADMAP.md"), flags=re.DOTALL)
    # neo vào DÒNG TIÊU ĐỀ `## §1 …` như gate.section() — "§1" nằm trong câu dẫn ("INTERVIEW §1 dòng 52") từng làm khớp nhầm (DEC-0039 dự án thật)
    m = re.search(r"^#{1,4}\s*§1.*?$(.*?)(?=^#{1,4}\s|\Z)", text, flags=re.M | re.S)
    block = m.group(1) if m else ""
    rows = []
    for line in block.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if all(set(c) <= {"-", ":", " "} for c in cells):
            continue
        rows.append(cells)
    if not rows:
        return []
    tcol = next((i for i, h in enumerate(rows[0]) if "Target" in h), None)
    if tcol is None:
        return []
    for cells in rows[1:]:
        if cells and cells[0] == str(wave) and tcol < len(cells):
            return [(n, k.lower()) for n, k in re.findall(r"([\w.\-]+)\s*\(\s*(\w+)\s*\)", cells[tcol])]
    return []


def docker_health(compose: str) -> tuple[dict, str | None]:
    """{service: {'state','health'}} từ `docker compose ps --format json` (NDJSON hoặc mảng)."""
    cf = ROOT / compose
    if not cf.exists():
        return {}, f"không thấy {compose}"
    try:
        p = subprocess.run(["docker", "compose", "-f", str(cf), "ps", "--format", "json"],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=60)
    except FileNotFoundError:
        return {}, "docker không có trên PATH — bật Docker Desktop / cài docker"
    except Exception as e:
        return {}, str(e)[:150]
    if p.returncode != 0:
        return {}, (p.stderr or p.stdout)[-200:] or f"docker compose ps rc={p.returncode}"
    out = p.stdout.strip()
    entries = []
    if out.startswith("["):
        try:
            entries = json.loads(out)
        except ValueError:
            entries = []
    else:
        for line in out.splitlines():
            line = line.strip()
            if line:
                try:
                    entries.append(json.loads(line))
                except ValueError:
                    continue
    m = {}
    for e in entries:
        svc = e.get("Service") or e.get("Name") or ""
        if svc:
            m[svc] = {"state": e.get("State", ""), "health": e.get("Health", "")}
    return m, None


def desktop_health(name: str) -> dict:
    """Desktop: `make -C services/desktop/<name> doctor` — bản đóng gói chạy `--smoke`, exit 0 = khoẻ."""
    d = ROOT / "services" / "desktop" / name
    if not (d / "Makefile").exists():
        return {"state": "missing", "health": "", "healthy": False, "note": f"không thấy services/desktop/{name}/Makefile"}
    env = {k: v for k, v in os.environ.items() if k != "ELECTRON_RUN_AS_NODE"}   # VS Code đặt sẵn → Electron chạy như Node
    try:
        p = subprocess.run(["make", "-s", "-C", str(d), "doctor"], cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=600, env=env)
    except FileNotFoundError:
        return {"state": "missing", "health": "", "healthy": False, "note": "không có `make` — cài theo README §Yêu cầu máy"}
    except Exception as e:
        return {"state": "error", "health": "", "healthy": False, "note": str(e)[:150]}
    ok = p.returncode == 0
    return {"state": "smoke", "health": "pass" if ok else f"fail rc={p.returncode}", "healthy": ok,
            "note": (p.stdout + p.stderr)[-200:]}


def build_targets(wave: str, compose: str) -> tuple[list[dict], str | None]:
    """Mỗi target ROADMAP → entry tagged {target, kind, state, health, healthy}."""
    targets = wave_targets(wave)
    hmap, err = docker_health(compose)
    out = []
    for name, kind in targets:
        if kind == "mobile":
            out.append({"target": name, "kind": kind, "healthy": None,
                        "note": "emulator — không proof qua docker (dựa ô tick STATE)"})
            continue
        if kind == "desktop":   # app cài trên máy — không Docker
            out.append({"target": name, "kind": kind, **desktop_health(name)})
            continue
        info = hmap.get(name)
        if info is None:
            out.append({"target": name, "kind": kind, "state": "missing", "health": "", "healthy": False,
                        "note": err or "service không thấy trong `docker compose ps` (chưa up? hoặc tên service ≠ tên target)"})
        else:
            out.append({"target": name, "kind": kind, "state": info["state"],
                        "health": info["health"] or "(no healthcheck)",
                        "healthy": info["health"].lower() == "healthy"})
    return out, err


def code_state() -> dict:
    """Code đang chụp: commit mới nhất chạm services/ + còn sửa chưa commit không."""
    def git(*a: str) -> str:
        try:
            return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=30).stdout.strip()
        except Exception:
            return ""
    return {"commit": git("log", "-1", "--format=%H", "--", "services"),
            "dirty": bool(git("status", "--porcelain", "--", "services"))}


# ---------------------------------------------- nợ convention TOÀN code (chỉ đếm) ---
# Review soi diff (nhanh) nên nợ cũ không ai soi lại → đếm vi phạm convention đo được trên TOÀN code mỗi lần chụp,
# gate so với proof lúc đóng wave trước: số đếm TĂNG = nợ phình (review-<kind> §3 cùng các mẫu này).
# Mẫu bám thư mục chuẩn của khung + annotation + cách dùng — KHÔNG bám gốc package / alias của dự án.
_RX = {
    "fqcn": re.compile(r'(^|[^\w."/])[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+\.[A-Z]\w*'),
    "var": re.compile(r'(^|[;({ ])\s*(final )?var [a-z]\w* *[=:]'),
    "map_tay": re.compile(r'\.set[A-Z]\w*\(\w+\.(get|is)[A-Z]'),
    "so_literal": re.compile(r'"[A-Z][A-Z0-9_]+"\.equals\(|\.equals\("[A-Z][A-Z0-9_]+"\)|case "[A-Z][A-Z0-9_]+"'),
    "web_px": re.compile(r'[^-a-z][0-9]{2,}px'),
    "web_hex": re.compile(r'#[0-9a-fA-F]{3,8}\b'),
    "web_api_import": re.compile(r'from [\'"][^\'"]*/(api)/(?!errors[\'"])'),
    "web_query": re.compile(r'\buse(Query|Mutation|InfiniteQuery)\('),
}
_SKIP_LINE = re.compile(r'^\s*(import |package |//|\*|/\*)')


def _files(base: Path, exts: tuple[str, ...]) -> list[Path]:
    return [p for p in base.rglob("*") if p.is_file() and p.suffix in exts and ".test." not in p.name
            and "node_modules" not in p.parts] if base.exists() else []


def convention_debt() -> dict:
    """{target: {chỉ số: số đếm}} cho backend Java (services/boundaries/*) và web (services/web/*)."""
    out: dict[str, dict[str, int]] = {}
    for svc in sorted((ROOT / "services" / "boundaries").glob("*/")):
        src = svc / "src" / "main" / "java"
        files = _files(src, (".java",))
        if not files:
            continue
        c = dict.fromkeys(("fqcn", "var", "map_tay", "so_literal", "entity_sai_cho", "job_sai_cho",
                           "repo_sai_cho", "enum_sai_cho", "service_khong_interface"), 0)
        mappers = 0
        for f in files:
            text = f.read_text(encoding="utf-8", errors="ignore")
            rel = f.as_posix()
            for ln in text.splitlines():
                if _SKIP_LINE.match(ln):
                    continue
                for k in ("fqcn", "var", "map_tay", "so_literal"):
                    if _RX[k].search(ln):
                        c[k] += 1
            mappers += len(re.findall(r'^@Mapper\b', text, flags=re.M))
            if re.search(r'^@Entity\b', text, flags=re.M) and "/entities/" not in rel:
                c["entity_sai_cho"] += 1
            if "@Scheduled" in text and "/scheduler/" not in rel:
                c["job_sai_cho"] += 1
            if re.search(r'extends (Jpa|Crud|PagingAndSorting)Repository', text) and "/repository/" not in rel:
                c["repo_sai_cho"] += 1
            if re.search(r'^public enum ', text, flags=re.M) and not re.search(r'/(enums|exception)/', rel):
                c["enum_sai_cho"] += 1
            if re.search(r'^@Service\b', text, flags=re.M) and not re.search(r'class \w+ implements ', text):
                c["service_khong_interface"] += 1
        c["mapper"] = mappers   # để đọc tỉ lệ map_tay / mapper — không phải nợ
        out[svc.name] = c
    for svc in sorted((ROOT / "services" / "web").glob("*/")):
        src = svc / "src"
        if not src.exists():
            continue
        c = dict.fromkeys(("web_api_import", "web_query_trong_page", "web_px", "web_hex"), 0)
        for f in _files(src, (".ts", ".tsx", ".css", ".scss")):
            rel = f.relative_to(src).as_posix()
            text = f.read_text(encoding="utf-8", errors="ignore")
            in_ui = rel.startswith(("pages/", "components/"))
            is_style = f.suffix in (".css", ".scss")
            token_file = re.search(r'tokens?\.(css|scss|ts)$', rel) is not None
            for ln in text.splitlines():
                if in_ui and _RX["web_api_import"].search(ln):
                    c["web_api_import"] += 1
                if rel.startswith("pages/") and _RX["web_query"].search(ln):
                    c["web_query_trong_page"] += 1
                if is_style and not token_file and not ln.strip().startswith("--") and _RX["web_px"].search(ln):
                    c["web_px"] += 1
                if not token_file and not ln.strip().startswith(("--", "//", "/*", "*")) and _RX["web_hex"].search(ln):
                    c["web_hex"] += 1
        out[svc.name] = c
    return out


_LIVE = re.compile(r"localhost|127\.0\.0\.1|docker(-| )compose[^\n]*exec|docker exec|https?://[\w.-]+:\d+")


def touches_live(cmd: list[str]) -> bool:
    """Lệnh thử có chạm hệ đang chạy không: dòng lệnh hoặc file script nó gọi chứa địa chỉ local / docker exec.
    Xét lúc ghi vì script thử là file tạm (luật #9 dọn ngay)."""
    texts = [" ".join(cmd)]
    for a in cmd:
        f = (ROOT / a) if not Path(a).is_absolute() else Path(a)
        if f.is_file() and f.stat().st_size < 200_000:
            texts.append(f.read_text(encoding="utf-8", errors="ignore"))
    return any(_LIVE.search(x) for x in texts)


def upsert_flow(proof: dict, entry: dict) -> dict:
    """Ghi lượt tự kiểm luồng (/build Bước 7) vào proof — cùng tên luồng thì thay lượt cũ."""
    proof["flows"] = [f for f in proof.get("flows", []) if f.get("flow") != entry["flow"]] + [entry]
    return proof


def run_flow(wave: str, name: str, feats: str, cmd: list[str]) -> int:
    """Chạy THẬT lệnh thử luồng (curl / script gửi tin bot … vào hệ đang chạy) → ghi kết quả vào proof.json."""
    if not cmd:
        print("Thiếu lệnh thử sau `--` (vd: -- curl -fsS http://localhost:8080/...)", file=sys.stderr)
        return 1
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
                           env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})   # Windows: in tiếng Việt không chết cp1252
        rc, out = p.returncode, (p.stdout + p.stderr).strip()
    except Exception as e:
        rc, out = 127, str(e)
    entry = {"flow": name, "feats": [f.strip() for f in feats.split(",") if f.strip()], "cmd": " ".join(cmd),
             "rc": rc, "live": touches_live(cmd), "tail": out[-400:], "at": datetime.datetime.now().isoformat(timespec="seconds"), **code_state()}
    path = ROOT / "tracking" / f"wave-{wave}" / "proof.json"
    try:
        proof = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        proof = {"wave": int(wave)}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(upsert_flow(proof, entry), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[flow wave {wave}] {name} ({', '.join(entry['feats']) or 'không gắn FEAT'}): "
          f"{'✓ thông' if rc == 0 else f'✗ rc={rc}'}" + ("  ! services/ còn sửa chưa commit — gate không tính" if entry["dirty"] else "")
          + ("" if entry["live"] else "  ! lệnh không chạm hệ đang chạy (localhost / docker exec) — gate không tính"))
    if rc:
        print("  " + entry["tail"][-300:].replace(chr(10), chr(10) + "  "))
    return 0 if rc == 0 else 1


def main(argv: list[str]) -> int:
    rest = argv[argv.index("--") + 1:] if "--" in argv else []
    argv = argv[:argv.index("--")] if "--" in argv else argv
    ap = argparse.ArgumentParser()
    ap.add_argument("--wave", default=None)
    ap.add_argument("--compose", default="deployment/local/docker-compose.yml")
    ap.add_argument("--flow", default=None, help="/build Bước 7: tên luồng tự kiểm — lệnh thử đặt sau `--`")
    ap.add_argument("--feat", default="", help="FEAT luồng này đi qua, cách nhau dấu phẩy")
    args = ap.parse_args(argv[1:])

    wave = args.wave or state_wave()
    if not wave.isdigit():
        print(f"Wave không rõ ({wave!r}) — cần đang mở wave. Không sinh proof.", file=sys.stderr)
        return 1
    if args.flow:
        return run_flow(wave, args.flow, args.feat, rest)

    check = run_check()
    targets, derr = build_targets(wave, args.compose)
    code = code_state()
    try:   # test tích hợp theo AC (gate BUILD kiểm) — ghi vào proof để đọc được số file + AC còn thiếu ngay trong bằng chứng
        sys.path.insert(0, str(ROOT / "scripts"))
        import gate as _gate
        it_gaps, it_files = _gate.integration_ac_gaps(wave)
        integration = {"files": it_files, "ac_missing": it_gaps, "h2": _gate.h2_in_tests()}
    except Exception as e:   # không chặn việc chụp proof
        integration = {"error": str(e)[:200]}
    out = ROOT / "tracking" / f"wave-{wave}" / "proof.json"
    try:   # giữ các lượt tự kiểm luồng (Bước 7) — chụp lại proof không xoá chúng
        flows = json.loads(out.read_text(encoding="utf-8")).get("flows", [])
    except Exception:
        flows = []
    proof = {
        "wave": int(wave),
        "check": check,
        "integration": integration,
        "code": code,         # commit mới nhất chạm services/ + còn sửa dở không — gate đòi đúng commit hiện tại
        "targets": targets,   # per-target tagged: {target, kind, health, healthy} — gate đối chiếu ROADMAP
        "convention_debt": convention_debt(),   # nợ convention TOÀN code — gate so với proof đóng wave trước (không được tăng)
        "flows": flows,       # lượt tự kiểm luồng trên hệ đang chạy (capture_proof --flow) — gate BUILD đòi phủ FEAT in-scope
        "note": "HARNESS capture_proof.py — agent KHÔNG được ghi (guard_proof chặn Write/Edit).",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding="utf-8")

    cont = [t for t in targets if t["kind"] in ("backend", "bff", "web", "desktop")]
    ok = check["ok"] and not code["dirty"] and bool(targets) and all(t["healthy"] for t in cont)
    tsum = ", ".join(f"{t['target']}:{'✓' if t.get('healthy') else ('n/a' if t.get('healthy') is None else '✗')}" for t in targets) or "(không đọc được target từ ROADMAP)"
    print(f"[proof wave {wave}] make check: {'✓' if check['ok'] else '✗ (' + str(check['code']) + ')'} · targets: {tsum}"
          + (f" · test tích hợp: {integration['files']} file, AC thiếu: {len(integration['ac_missing'])}" if "files" in integration else ""))
    if code["dirty"]:
        print("  ! services/ còn sửa chưa commit — commit rồi chụp lại (gate đòi proof trên code đã commit)")
    if derr:
        print(f"  ! docker: {derr}")
    print(f"→ {out.relative_to(ROOT)}  ({'SẴN SÀNG cho VERIFY' if ok else 'CHƯA xanh — gate BUILD sẽ đỏ'})")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
