#!/usr/bin/env python3
"""gate.py — kiểm điều kiện rời phase. In ✓/✗ từng mục, exit 1 nếu còn thiếu.

KHÔNG chặn tool, KHÔNG sửa gì. Chỉ báo. Quyết định đi tiếp vẫn là của người.
Nguồn chuẩn của gate: PROTOCOL.md §6. Lệch nhau thì PROTOCOL thắng.

Usage:
    python scripts/gate.py                      # tự đọc phase từ STATE.md
    python scripts/gate.py DOCUMENT|BUILD|VERIFY|SHIP|NEXT-WAVE

Exit: 0 qua · 1 còn thiếu · 2 sai tham số.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "STATE.md"

# kind chạy dưới dạng container (có health qua docker) — mobile chạy emulator, không proof qua docker.
CONTAINERIZED = {"backend", "bff", "web"}
# kind có proof máy-sinh: container (docker) + desktop (bản đóng gói chạy `--smoke` qua `make doctor`).
PROVEN = CONTAINERIZED | {"desktop"}
# kind có giao diện → màn ở SCREEN-MAP phải có mockup + fidelity.
UI_KINDS = {"web", "mobile", "desktop"}
# mức tối thiểu của DOCUMENT (domain-ba D · capability-mapping): ≥5 capability, mỗi FEAT ≥4 AC (happy · validation · error · a11y).
MIN_CAPABILITIES = 5
MIN_AC_PER_FEAT = 4

# Windows console (cp1252) không in được Unicode — ép UTF-8.
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


# ---------------------------------------------------------------- readers ----

def read(rel: str) -> str:
    p = ROOT / rel
    try:
        return p.read_text(encoding="utf-8")
    except OSError:
        return ""


def read_live(rel_or_text: str, *, is_text: bool = False) -> str:
    """Bỏ HTML comment <!-- --> trước khi đếm (guidance không tính)."""
    text = rel_or_text if is_text else read(rel_or_text)
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def exists(rel: str) -> bool:
    return (ROOT / rel).exists()


def filled(rel: str) -> bool:
    """File tồn tại, có nội dung, và không còn placeholder {{...}} (ngoài comment)."""
    live = read_live(rel).strip()
    return bool(live) and "{{" not in live


def count_rows(rel: str, pattern: str) -> int:
    return len(re.findall(pattern, read_live(rel), flags=re.MULTILINE))


def section(rel: str, header: str) -> str:
    """Cắt nội dung một `## header` (tới `## ` kế tiếp)."""
    text = read_live(rel)
    m = re.search(rf"^#{{1,4}}\s*{re.escape(header)}.*?$(.*?)(?=^#{{1,4}}\s|\Z)",
                  text, flags=re.MULTILINE | re.DOTALL)
    return m.group(1) if m else ""


def table_rows(text: str) -> list[list[str]]:
    """Parse các dòng bảng markdown → list ô (bỏ header + separator)."""
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if all(set(c) <= {"-", ":", " "} for c in cells):  # separator
            continue
        rows.append(cells)
    return rows[1:] if rows else []  # bỏ header


def state_field(name: str) -> str:
    m = re.search(rf"{re.escape(name)}\s*:\s*(.+)", read("STATE.md"))
    return m.group(1).strip() if m else ""


def phase_from_state() -> str:
    return state_field("Phase hiện tại").upper().replace(" ", "-") or ""


def state_wave() -> str:
    return state_field("Wave").strip()


def scope_locked() -> bool:
    return bool(re.search(r"- \[[xX]\].*Scope khoá", read("STATE.md")))


def challenge_count(phase: str) -> int:
    """Số dòng §Challenge log của phase này có kết quả PASS (1 dòng = 1 câu hỏi)."""
    return sum(1 for cells in table_rows(section("STATE.md", "Challenge log"))
               if len(cells) >= 4 and cells[1].upper().startswith(phase[:3]) and "PASS" in cells[3].upper())


def challenge_pass(phase: str) -> bool:
    return challenge_count(phase) >= 1


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=20).stdout.strip()
    except Exception:
        return ""


def last_code_commit() -> str:
    """Commit mới nhất chạm `services/` — proof.json phải chụp đúng commit này."""
    return _git("log", "-1", "--format=%H", "--", "services")


def roadmap_wave_row(wave: str) -> list[str]:
    for cells in table_rows(section("docs/ROADMAP.md", "§1")):
        if cells and cells[0].strip() == str(wave):
            return cells
    return []


def parse_wave_targets(wave: str) -> list[tuple[str, str]]:
    """ROADMAP §1 cột Target → [(name, kind)]. Ô dạng `name (kind), name (kind)`."""
    row = roadmap_wave_row(wave)
    idx = _col_index("Target")
    if not row or idx is None or idx >= len(row):
        return []
    return [(n, k.lower()) for n, k in re.findall(r"([\w.\-]+)\s*\(\s*(\w+)\s*\)", row[idx])]


def parse_wave_feats(wave: str) -> set[str]:
    """FEAT id in-scope của wave — từ ROADMAP §1 cột AC in-scope."""
    row = roadmap_wave_row(wave)
    idx = _col_index("AC in-scope")
    if not row or idx is None or idx >= len(row):
        return set()
    return set(re.findall(r"FEAT-[\w-]+", row[idx]))


def _screen_map_rows() -> list[dict]:
    """SCREEN-MAP -> list dict theo header (mỗi bảng con tự dò header lại). Bỏ dòng tách + dòng nhóm."""
    rows, head = [], None
    for ln in read("docs/ux/SCREEN-MAP.md").splitlines():
        s = ln.strip()
        if not s.startswith("|"):
            head = None if not s else head
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if re.match(r"^[\s:|-]+$", s):
            continue
        if any(c.lower() == "mockup" for c in cells):          # dòng header
            head = [c.lower() for c in cells]
            continue
        if head and len(cells) == len(head):
            rows.append(dict(zip(head, cells)))
    return rows


def target_kind(name: str) -> str:
    """kind của target, đọc frontmatter `docs/arch/<name>.md` (rỗng nếu không đọc được)."""
    m = re.search(r"^kind\s*:\s*(\w+)", read(f"docs/arch/{name}.md"), flags=re.M) if name else None
    return m.group(1).lower() if m else ""


def wave_screens(wave: str) -> list[dict]:
    """Màn UI in-scope wave. Format mới (cột `wave` + `mã màn`): lọc theo cột Wave.
    Format cũ: tag `(Wave N)` ô Mockup > FEAT in-scope > tên màn nêu trong hàng ROADMAP."""
    feats = parse_wave_feats(wave)
    wave_text = " ".join(roadmap_wave_row(wave))
    out = []
    for r in _screen_map_rows():
        text = " ".join(r.values())
        if "wave" in r:
            in_scope = re.sub(r"\D", "", r["wave"]) == str(wave)
        else:
            tag = re.search(r"\(\s*Wave\s*(\d+)", r.get("mockup", ""), re.I)
            stems = [h[:-5] for h in re.findall(r"([\w\-]+\.html)", text)]
            in_scope = (tag.group(1) == str(wave)) if tag else (
                any(f in text for f in feats)
                or any(re.search(rf"(?<![\w-]){re.escape(s)}(?![\w-])", wave_text) for s in stems))
        kind = target_kind(r.get("target", "").strip())
        is_ui = kind in UI_KINDS if kind else bool(re.search(r"\b(web|mobile|desktop)\b", text))
        if in_scope and is_ui:
            r["_code"] = r.get("mã màn") or next(iter(r.values()), "?")
            out.append(r)
    return out


def missing_wave_mockups(wave: str) -> list[str]:
    """Màn UI in-scope wave mà ô Mockup KHÔNG trỏ tới mockup tồn tại — file, và (nếu có `#Mã`) section
    `id` đúng mã trong file. Bắt "khai màn/màn con (tab/modal/form) nhưng lười không vẽ" — lỗ lan chuỗi:
    picky không có gì để so + arch §3 không ai đòi API cho nó."""
    files = {p.name: p for p in (ROOT / "docs" / "ux" / "mockups").rglob("*.html")}
    missing = []
    for r in wave_screens(wave):
        refs = re.findall(r"([\w\-]+\.html)(?:#([\w\-]+))?", r.get("mockup", ""))
        ok = False
        for fname, anchor in refs:
            f = files.get(fname)
            html = f.read_text(encoding="utf-8", errors="ignore") if f else ""
            if f and (not anchor or re.search(r"id=[\"']" + re.escape(anchor) + r"[\"']", html)):
                ok = True
                break
        if not ok:
            missing.append(r["_code"])
    return missing


_COLOR_REF = r"`?(#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\b|--[\w-]+)`?"
_PAIR = re.compile(_COLOR_REF + r"[^`|\n#]{0,40}?\btrên\s+" + _COLOR_REF)


def _luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    chans = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        chans.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * chans[0] + 0.7152 * chans[1] + 0.0722 * chans[2]


def contrast_ratio(fg: str, bg: str) -> float:
    """Tỉ số tương phản WCAG 2.x giữa hai mã hex (#rgb / #rrggbb)."""
    a, b = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def contrast_pairs(rel: str = "docs/DESIGN-SYSTEM.md") -> tuple[list[tuple], list[str]]:
    """Đọc khối "cặp tương phản" của DESIGN-SYSTEM → [(chữ, nền, hex chữ, hex nền, tỉ số, ngưỡng)] + lỗi tra token.
    Token tra từ `:root` (`--x: #hex;` hoặc `var(--y)`) và bảng §2 (| `--x` | `#hex` |). Ghi `lớn` trong cùng vế → ngưỡng 3:1."""
    text = read_live(rel)
    tokens: dict[str, str] = {}
    for name, val in re.findall(r"(--[\w-]+)\s*:\s*([^;\n]+);", text):
        tokens.setdefault(name, val.strip())
    for name, val in re.findall(r"\|\s*`(--[\w-]+)`\s*\|\s*`?([^`|]+?)`?\s*\|", text):
        tokens.setdefault(name, val.strip())

    def resolve(ref: str, depth: int = 0) -> str | None:
        if ref.startswith("#"):
            return ref
        val = tokens.get(ref, "")
        m = re.match(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\b", val)
        if m:
            return m.group(0)
        v = re.match(r"var\(\s*(--[\w-]+)", val)
        return resolve(v.group(1), depth + 1) if v and depth < 5 else None

    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if re.search(r"cặp tương phản", ln, re.I)), None)
    if start is None:
        return [], []
    block = [lines[start]]
    for ln in lines[start + 1:]:
        if ln.lstrip().startswith("#"):
            break
        block.append(ln)
    pairs, errs = [], []
    for ln in block:
        if not _PAIR.search(ln) and re.search(r"\btrên\b", ln) and re.search(r"#[0-9a-fA-F]{3}|--[\w-]+", ln):
            errs.append(f"dòng chưa đúng dạng `<chữ>` trên `<nền>` (máy không đọc được): {ln.strip()[:70]}")
        for m in _PAIR.finditer(ln):
            fg, bg = m.group(1), m.group(2)
            clause = re.split(r"[·;]", ln[m.end():], maxsplit=1)[0]
            need = 3.0 if re.search(r"\blớn\b|large", clause, re.I) else 4.5
            hf, hb = resolve(fg), resolve(bg)
            if not hf or not hb:
                errs.append(f"{fg} trên {bg}: không tra được mã hex")
                continue
            pairs.append((fg, bg, hf, hb, contrast_ratio(hf, hb), need))
    return pairs, errs


def _check_contrast(r: "Report") -> None:
    """DESIGN-SYSTEM cặp tương phản — gate TỰ TÍNH tỉ số WCAG AA. CẢNH BÁO, không chặn: nguồn chuẩn cuối là
    file thiết kế (Figma); đây chỉ để thấy sớm cặp màu khai sai số, không ép đổi màu ở DOCUMENT."""
    if not (ROOT / "docs" / "DESIGN-SYSTEM.md").exists():
        return                                    # backend-only (KHÔNG CÓ UI) — không có design system
    pairs, errs = contrast_pairs()
    bad = [f"{fg} trên {bg} = {ratio:.2f}:1 (WCAG AA cần ≥ {need:g}:1)" for fg, bg, _, _, ratio, need in pairs if ratio < need]
    if bad or errs:
        r.note("[cảnh báo tương phản] " + "; ".join(bad + errs))
    elif pairs:
        r.note(f"tương phản: {len(pairs)} cặp đạt WCAG AA (gate tự tính)")


# phần tử mockup gọi server hoặc hiển thị dữ liệu server → phải khai `data-api` (tĩnh = "none")
API_TAGS = re.compile(r"<(?:button|form|table|select)\b[^>]*>|<a\b[^>]*\bdownload\b[^>]*>"
                      r"|<input\b[^>]*type=[\"']file[\"'][^>]*>", re.I)


def _norm_api(s: str) -> str:
    """`GET /api/v1/leave/{id}?x=1` → `GET /leave/{}` (bỏ tiền tố /api[/vN], query, tên tham số).
    Kind desktop: hợp đồng IPC — `IPC transcribe` → `IPC transcribe` (tên kênh giữ nguyên, phân biệt hoa thường)."""
    ipc = re.match(r"\s*IPC\s+([\w.:/\-]+)", s, re.I)
    if ipc:
        return f"IPC {ipc.group(1)}"
    m = re.match(r"\s*(GET|POST|PUT|PATCH|DELETE)\s+(\S+)", s, re.I)
    if not m:
        return ""
    path = re.sub(r"^/api(/v\d+)?", "", m.group(2).split("?")[0].rstrip("/"))
    path = re.sub(r"\{[^}]*\}|:\w+|(?<=/)\d+(?=/|$)", "{}", path) or "/"
    return f"{m.group(1).upper()} {path}"


def arch_endpoints() -> set[str]:
    eps = set()
    for p in (ROOT / "docs" / "arch").glob("*.md"):
        text = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"\b(GET|POST|PUT|PATCH|DELETE)\s+(/[^\s`|]*)", text):
            eps.add(_norm_api(f"{m.group(1)} {m.group(2)}"))
        for m in re.finditer(r"\bIPC\s+([\w.:/\-]+)", text):   # kind desktop: arch §3 ghi hợp đồng IPC dạng `IPC <kênh>`
            eps.add(_norm_api(f"IPC {m.group(1)}"))
    return eps


def mockup_api_gaps(wave: str) -> tuple[list[str], list[str]]:
    """Mockup của màn in-scope wave: (phần tử thiếu `data-api`, `data-api` không có trong arch §3).
    Bắt "màn có nút Tải xuống / bảng / dropdown nhưng arch §3 không có API nuôi nó"."""
    files = {p.name: p for p in (ROOT / "docs" / "ux" / "mockups").rglob("*.html")}
    names = {f for r in wave_screens(wave) for f in re.findall(r"([\w\-]+\.html)", r.get("mockup", ""))}
    eps, untagged, unknown = arch_endpoints(), [], []
    for n in sorted(names):
        if n not in files:
            continue   # thiếu file đã báo ở missing_wave_mockups
        for m in API_TAGS.finditer(files[n].read_text(encoding="utf-8", errors="ignore")):
            api = re.search(r"data-api=[\"']([^\"']*)[\"']", m.group(0))
            if not api:
                untagged.append(f"{n}: {m.group(0)[:60]}")
                continue
            for one in (a.strip() for a in api.group(1).split(";")):
                if one and one.lower() != "none" and _norm_api(one) not in eps:
                    unknown.append(f"{n}: {one}")
    return untagged, unknown


def _check_mockup_api(r: Report, wave: str) -> None:
    untagged, unknown = mockup_api_gaps(wave)
    r.check(not untagged, f"mockup wave {wave}: mọi nút/form/bảng/dropdown/tải file khai `data-api`"
            + (f" — THIẾU {len(untagged)}: {' | '.join(untagged[:3])}" if untagged else ""))
    r.check(not unknown, f"mockup wave {wave}: mọi `data-api` có endpoint trong arch §3"
            + (f" — KHÔNG CÓ {len(unknown)}: {' | '.join(unknown[:5])} (→ bổ sung arch §3)" if unknown else ""))


def fidelity_gaps(wave: str) -> tuple[list[str], list[str]]:
    """tracking/wave-N/fidelity.md (MAIN ghi từ báo cáo picky, 1 dòng/Mã màn): (mã in-scope THIẾU dòng, mã còn LỆCH)."""
    rows = table_rows(read(f"tracking/wave-{wave}/fidelity.md"))
    seen = {c[0].strip(): " ".join(c).upper() for c in rows if c}
    codes = [r["_code"] for r in wave_screens(wave)]
    absent = [c for c in codes if c not in seen]
    off = [c for c, txt in seen.items() if "LỆCH" in txt]
    return absent, off


def pending_topup(wave: str) -> list[str]:
    """ROADMAP §backlog: item xếp vào wave này mà CẦN top-up doc (tag `thiếu AC` hoặc Xử đòi `top-up`)
    nhưng cột Xử chưa ghi `đã top-up` = sắp code thứ không có spec/mockup đỡ."""
    out = []
    m = re.search(r"^#{1,4}[^\n]*Backlog[^\n]*$(.*?)(?=^#{1,4}\s|\Z)",
                  read_live("docs/ROADMAP.md"), flags=re.MULTILINE | re.DOTALL)
    for cells in table_rows(m.group(1) if m else ""):
        if len(cells) < 4:
            continue
        what, xu = cells[1], cells[-1]
        needs = "thiếu ac" in (what + xu).lower() or "top-up" in xu.lower()
        if needs and re.search(rf"\bwave\s*{re.escape(str(wave))}\b", xu, re.I) and "đã top-up" not in xu.lower():
            out.append(what[:60])
    return out


def tc_rows(text: str) -> list[dict]:
    """test-cases.md → [{tc, ac, tag, src, res, desc}] đọc theo TÊN cột (khung TEMPLATE.test-cases.md; cột cũ `kết quả` vẫn đọc được)."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip().startswith("|")]
    if not lines:
        return []
    head = [c.strip().lower() for c in lines[0].strip("|").split("|")]
    col = lambda name: next((i for i, h in enumerate(head) if h.startswith(name)), None)
    i_tc, i_ac, i_tag, i_res, i_src, i_desc = col("tc"), col("ac"), col("tag"), col("kết quả"), col("nguồn"), col("mô tả")
    i_ev = col("thực tế")
    out = []
    for row in table_rows("\n".join(lines)):
        get = lambda i: row[i].strip() if i is not None and i < len(row) else ""
        out.append({"tc": get(i_tc), "ac": get(i_ac), "tag": get(i_tag).lower(),
                    "src": get(i_src).upper().replace("`", ""),
                    "res": get(i_res).upper().replace("`", ""), "desc": get(i_desc), "ev": get(i_ev)})
    return out


def in_scope_acs(wave: str) -> list[tuple[str, str]]:
    """AC in-scope wave (ROADMAP §1 cột AC in-scope) → [(FEAT-id, số AC)]."""
    row = roadmap_wave_row(wave)
    idx = _col_index("AC in-scope")
    return parse_ac_cell(row[idx] if row and idx is not None and idx < len(row) else "")


def parse_ac_cell(cell: str, expand: bool = True) -> list[tuple[str, str]]:
    """Ô dạng `FEAT-x AC-1..3, FEAT-y AC-2,4` → [(FEAT-id, số AC)] — AC gắn đúng FEAT đứng trước nó.
    FEAT không ghi AC: expand → mọi `### AC-n` trong docs/feat/<FEAT-id>.md · không expand (ô AC của TC) → không AC nào."""
    out = []
    for part in re.split(r"(?=FEAT-)", cell):
        m = re.match(r"(FEAT-[\w-]+?)(?=[\s:,;(]|AC-|$)(.*)", part.strip(), flags=re.S)
        if not m:
            continue
        feat, rest = m.group(1), re.sub(r"(\.\.|–|-)\s*AC-", r"\1", m.group(2))   # AC-1..AC-3 → AC-1..3
        nums: list[str] = []
        for spec in re.findall(r"AC-([\d\s,.\-–]+)", rest):
            for piece in re.split(r"\s*,\s*", spec.strip(" ,")):
                rng = re.match(r"(\d+)\s*(?:\.\.|-|–)\s*(\d+)$", piece)
                if rng:
                    nums += [str(n) for n in range(int(rng.group(1)), int(rng.group(2)) + 1)]
                elif piece.isdigit():
                    nums.append(piece)
        if not nums and expand:
            nums = re.findall(r"^#{2,4}\s*AC-(\d+)", read_live(f"docs/feat/{feat}.md"), flags=re.M)
        out += [(feat, n) for n in dict.fromkeys(nums)]
    return out


def archived_tc_ids() -> set[str]:
    """Mã TC có mặt trong test-cases.md của mọi wave đã đóng (archive/wave-*)."""
    ids: set[str] = set()
    for p in (ROOT / "archive").glob("wave-*/tracking/wave-*/test-cases.md"):
        ids |= {x["tc"] for x in tc_rows(p.read_text(encoding="utf-8", errors="ignore")) if x["tc"]}
    return ids


def archived_tc_desc() -> dict[str, str]:
    """Mã TC → `mô tả` ở archive; mã có ở nhiều wave thì lấy bản của wave mới nhất."""
    def wave_no(p: Path) -> int:
        m = re.match(r"wave-(\d+)", p.relative_to(ROOT / "archive").parts[0])
        return int(m.group(1)) if m else 0
    out: dict[str, str] = {}
    for p in sorted((ROOT / "archive").glob("wave-*/tracking/wave-*/test-cases.md"), key=wave_no):
        out.update({x["tc"]: x["desc"] for x in tc_rows(p.read_text(encoding="utf-8", errors="ignore")) if x["tc"]})
    return out


def r_desc_drift(rows: list[dict], archived: dict[str, str]) -> list[str]:
    """TC nguồn R có `mô tả` khác bản archive (thêm vế / sửa kỳ vọng / chèn lý do) — TC cũ phải chép nguyên văn."""
    norm = lambda s: re.sub(r"\s+", " ", s or "").strip()
    return [x["tc"] for x in rows if x["src"] == "R" and x["tc"] in archived and norm(x["desc"]) != norm(archived[x["tc"]])]


def tc_deferrable(x: dict) -> bool:
    """TC FAIL / BLOCKED được chuyển sang wave sau khi hết 3 lượt: test-writer đã chạy lại ≥1 lần trong vòng sửa
    (kết quả có `(lượt k)`) và không phải @trọng-yếu · @smoke · nguồn R."""
    return (bool(re.search(r"\(\s*LƯỢT\s*\d", x["res"])) and x["src"] != "R"
            and not re.search(r"@smoke|@trọng-yếu", x["tag"]))


_TRIAGE = re.compile(r"(sửa|backlog|chặn hạ tầng)\s*:\s*(.*?)(?=\s·\s*(?:sửa|backlog|chặn hạ tầng)\s*:|\||$)", re.I)


def triage(findings: str) -> dict[str, tuple[str, str]]:
    """Nhãn MAIN gắn cho từng TC trên dòng mở lượt (`Lượt k — mở X · sửa: … · backlog: … · chặn hạ tầng: …`) →
    {TC: (nhãn, đoạn chữ kèm theo)}; dòng lượt sau ghi đè lượt trước."""
    out: dict[str, tuple[str, str]] = {}
    for ln in findings.splitlines():
        if not re.search(r"\blượt\s*\d", ln, re.I):
            continue
        for m in _TRIAGE.finditer(ln):
            for part in re.split(r"(?=TC-\d+-\d+)", m.group(2)):
                t = re.match(r"TC-\d+-\d+", part)
                if t:
                    out[t.group(0)] = (m.group(1).lower(), part)
    return out


def tw_round(rows: list[dict]) -> int:
    """Lượt sửa ĐÃ được test-writer chạy lại (dấu `(lượt k)` trên cột kết quả) — đếm theo việc đã làm, không theo dòng MAIN ghi."""
    return max([int(n) for x in rows for n in re.findall(r"LƯỢT\s*(\d+)", x["res"], re.I)] or [0])


def loop_misses(rows: list[dict], tri: dict[str, tuple[str, str]], k: int) -> list[str]:
    """TC FAIL / BLOCKED lọt khỏi vòng sửa lượt k: không có kết quả của lượt k, cũng không có nhãn backlog / chặn hạ tầng."""
    def cur(res: str) -> int:
        m = re.match(r"\w+\s*\(\s*LƯỢT\s*(\d+)", res, re.I)
        return int(m.group(1)) if m else 0
    return [x["tc"] for x in rows if x["res"].startswith(("FAIL", "BLOCKED"))
            and cur(x["res"]) < k and tri.get(x["tc"], ("",))[0] not in ("backlog", "chặn hạ tầng")]


def impact_block(text: str) -> list[str]:
    """Các dòng danh sách của đoạn `## Phạm vi ảnh hưởng` trong test-cases.md (hết đoạn ở heading kế tiếp / dòng bảng đầu tiên)."""
    m = re.search(r"^#{1,4}\s*Phạm vi ảnh hưởng[^\n]*\n(.*?)(?=^#{1,4}\s|^\||\Z)", text, flags=re.M | re.S)
    if not m:
        return []
    body = re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S)
    return [ln.strip() for ln in body.splitlines() if re.match(r"\s*[-*]\s+\S", ln)]


def _wave_ac_cell(wave: str, roadmap: str) -> str:
    """Ô AC in-scope của `wave` trong một bản ROADMAP (text) — để đọc bản ở commit cũ."""
    m = re.search(r"^#{1,4}\s*§1.*?$(.*?)(?=^#{1,4}\s|\Z)", read_live(roadmap, is_text=True), flags=re.M | re.S)
    rows = [[c.strip() for c in ln.strip().strip("|").split("|")]
            for ln in (m.group(1) if m else "").splitlines() if ln.strip().startswith("|")]
    idx = next((i for i, h in enumerate(rows[0]) if "AC in-scope" in h), None) if rows else None
    row = next((c for c in rows[1:] if c and c[0] == str(wave)), [])
    return row[idx] if row and idx is not None and idx < len(row) else ""


def _check_ac_baseline(r: "Report", wave: str) -> None:
    """AC bị RÚT khỏi wave so với bản chốt (commit đóng wave trước · wave 1: commit tick Scope khoá) mà ROADMAP §2
    không có dòng điều chỉnh của wave này = hoãn ngầm để gate VERIFY đếm ít AC hơn."""
    if not wave.isdigit():
        return
    n = int(wave)
    base = (_git("log", "-1", "--format=%H", "--", f"archive/wave-{n - 1}") if n >= 2
            else _git("log", "-1", "--format=%H", "-S", "[x] **Scope khoá", "--", "STATE.md"))
    if not base:
        return
    now = set(in_scope_acs(wave))
    gone = [f"{f} AC-{a}" for f, a in parse_ac_cell(_wave_ac_cell(wave, _git("show", f"{base}:docs/ROADMAP.md")))
            if (f, a) not in now]
    logged = any(len(c) >= 2 and re.sub(r"\D", "", c[1]) == wave for c in table_rows(section("docs/ROADMAP.md", "§2")))
    r.check(not gone or logged, f"AC in-scope wave {wave} không bị rút so với bản chốt"
            + (f" — RÚT: {', '.join(gone[:6])} mà ROADMAP §2 không có dòng wave {wave}" if gone and not logged else ""))


def policy_rows(flows: str) -> list[list[str]]:
    """Bảng 'Chính sách từng hành động' (domain-ba A.6) — mọi bảng ngay sau dòng nhãn đó trong §Luồng nghiệp vụ."""
    rows, take, buf = [], False, []
    for ln in flows.splitlines() + [""]:
        s = ln.strip()
        if s.startswith("Chính sách từng hành động"):
            take, buf = True, []
            continue
        if take and s.startswith("|"):
            buf.append(s)
        elif take and buf:            # hết bảng
            rows += table_rows("\n".join(buf))
            take, buf = False, []
    return rows


def wave_declares_ship(wave: str) -> bool:
    """Chỉ đọc cột `phases` (không bắt nhầm chữ SHIP trong tên FEAT/target)."""
    row, idx = roadmap_wave_row(wave), _col_index("phases")
    return bool(row) and idx is not None and idx < len(row) and "SHIP" in row[idx].upper()


def feat_ac_shortfalls() -> list[str]:
    """FEAT có ít hơn MIN_AC_PER_FEAT AC (`### AC-n`). FEAT `status: deferred|dropped` không tính."""
    d = ROOT / "docs" / "feat"
    out = []
    for p in sorted(d.glob("FEAT-*.md")) if d.exists() else []:
        txt = read_live(f"docs/feat/{p.name}")
        st = re.search(r"^status\s*:\s*(\w+)", txt, flags=re.M)
        if st and st.group(1).lower() in ("deferred", "dropped"):
            continue
        n = len(re.findall(r"^#{2,4}\s*AC-\d+", txt, flags=re.M))
        if n < MIN_AC_PER_FEAT:
            out.append(f"{p.stem} ({n} AC)")
    return out


def tracking_extras(wave: str) -> list[str]:
    """File thừa trong tracking/wave-N/ — luật #9: chỉ test-cases.md · fidelity.md · proof.json (còn lại là artifact tạm, để NGOÀI repo)."""
    d = ROOT / "tracking" / f"wave-{wave}"
    if not d.exists():
        return []
    ok = {"test-cases.md", "fidelity.md", "proof.json"}
    return sorted(p.relative_to(d).as_posix() for p in d.rglob("*")
                  if p.is_file() and p.relative_to(d).as_posix() not in ok)


def bc_has_wave(wave: str) -> bool:
    """BACKWARD-COMPAT §1 (sổ hợp đồng) có ≥1 dòng cột `Wave giao` = wave."""
    sec = section("docs/BACKWARD-COMPAT.md", "§1")
    head = next((ln for ln in sec.splitlines() if ln.strip().startswith("|")), "")
    cols = [c.strip() for c in head.strip().strip("|").split("|")]
    idx = next((i for i, c in enumerate(cols) if "Wave giao" in c), None)
    return idx is not None and any(len(row) > idx and re.sub(r"\D", "", row[idx]) == str(wave) for row in table_rows(sec))


# ------------------------------------------------------------------ report ---

class Report:
    def __init__(self) -> None:
        self.ok = True

    def check(self, cond: bool, msg: str) -> None:
        mark = "✓" if cond else "✗"
        print(f"  {mark} {msg}")
        if not cond:
            self.ok = False

    def note(self, msg: str) -> None:
        print(f"  • {msg}")


# ------------------------------------------------------------------ gates ----

_SKIP_DIRS = {"node_modules", "build", "target", "dist", ".git", ".gradle", "coverage", ".next", ".dart_tool",
              ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox"}
_IT_FILE = re.compile(r"(IT|IntegrationTest)\.(java|kt)$|\.(integration|e2e)\.(test|spec)\.[jt]sx?$|_integration_test\.dart$|_test\.dart$")


def integration_test_files() -> list[Path]:
    """Test TÍCH HỢP của MAIN (chạy cả ứng dụng trên DB thật — ref-<kind>-test): file nằm dưới thư mục có chữ
    `integration` / `integration_test` / `e2e`, hoặc tên file *IT.java · *.integration.test.ts · *_integration_test.dart."""
    out: list[Path] = []
    base = ROOT / "services"
    if not base.is_dir():
        return out
    for d, dirs, files in os.walk(base):
        dirs[:] = [x for x in dirs if x not in _SKIP_DIRS]
        parts = {p.lower() for p in Path(d).relative_to(base).parts}
        in_it_dir = bool(parts & {"integration", "integration_test", "integration-tests", "e2e"})
        for f in files:
            if in_it_dir and re.search(r"\.(java|kt|ts|tsx|js|dart|py|go)$", f) or _IT_FILE.search(f):
                out.append(Path(d) / f)
    return out


def acs_in_text(text: str) -> set[tuple[str, str]]:
    """Mã AC được nhắc trong test: `FEAT-x AC-n` (một FEAT, nhiều AC: `FEAT-x AC-1, AC-3` / `AC-1..3`)."""
    return set(parse_ac_cell(" ".join(re.findall(r"FEAT-[\w-]+(?:\s*AC-[\d\s,.\-–]+)+", text)), expand=False))


def integration_ac_gaps(wave: str) -> tuple[list[str], int]:
    """(AC in-scope CHƯA có test tích hợp nhắc tới, số file test tích hợp) — gate BUILD: lỗi mức luồng phải bị bắt ở BUILD,
    unit test có mock không tính (wave 4 dự án thật: 305 unit test xanh, 57% TC mới FAIL ngay lượt đầu)."""
    files = integration_test_files()
    covered: set[tuple[str, str]] = set()
    for p in files:
        covered |= acs_in_text(p.read_text(encoding="utf-8", errors="ignore"))
    gaps = [f"{f} AC-{n}" for f, n in in_scope_acs(wave) if (f, n) not in covered]
    return gaps, len(files)


def _uses_sqlite_in_src(test_dir: Path) -> bool:
    """Target Python (thư mục có pyproject.toml chứa test_dir) mà code chính dùng SQLite = SQLite là DB thật, không phải DB nhúng."""
    root = next((p for p in [test_dir, *test_dir.parents] if (p / "pyproject.toml").is_file()), None)
    src = root / "src" if root else None
    return bool(src and src.is_dir() and any(
        "sqlite" in f.read_text(encoding="utf-8", errors="ignore") for f in src.rglob("*.py")
        if not set(f.parts) & _SKIP_DIRS))


def h2_in_tests() -> list[str]:
    """File test/cấu hình test dùng DB nhúng thay DB thật: H2 (ref-backend-test §8) · SQLite khi code chính không dùng SQLite (ref-python-test §4)."""
    hits = []
    base = ROOT / "services"
    for d, dirs, files in os.walk(base) if base.is_dir() else []:
        dirs[:] = [x for x in dirs if x not in _SKIP_DIRS]
        if not {"test", "tests"} & set(Path(d).parts):
            continue
        for f in files:
            if re.search(r"\.(java|kt|yml|yaml|properties|gradle|kts|xml|py|toml|ini|cfg)$", f):
                t = (Path(d) / f).read_text(encoding="utf-8", errors="ignore")
                if (re.search(r"jdbc:h2:|H2Dialect|com\.h2database", t)
                        or re.search(r"sqlite(\+\w+)?://", t) and not _uses_sqlite_in_src(Path(d))):
                    hits.append(str((Path(d) / f).relative_to(ROOT)).replace("\\", "/"))
    return hits


def read_proof(wave: str) -> dict | None:
    p = ROOT / "tracking" / f"wave-{wave}" / "proof.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def gate_document(r: Report) -> None:
    for f in ("docs/PRD.md", "docs/PERSONAS.md", "docs/CAPABILITIES-MAP.md", "docs/TECHSTACK.md"):
        r.check(filled(f), f"{f} tồn tại + điền hết (không còn {{{{)")
    r.check(count_rows_glob("docs/feat", r"FEAT-.*\.md") >= 1, "≥1 docs/feat/FEAT-*.md")
    r.check(filled("docs/arch/OVERVIEW.md"), "docs/arch/OVERVIEW.md điền")
    arch_targets = [p for p in (ROOT / "docs/arch").glob("*.md")
                    if p.name != "OVERVIEW.md" and not p.name.startswith("TEMPLATE")]
    r.check(len(arch_targets) >= 1, "≥1 docs/arch/{name}.md (per-target)")
    # system-design (SA) — OVERVIEW §5 đủ 5.1–5.9; 5.7 phân loại dữ liệu + 5.8 triển khai luôn có dòng (kể cả dự án nhỏ)
    ov = read_live("docs/arch/OVERVIEW.md")
    miss_sd = [f"5.{i}" for i in range(1, 10) if not re.search(rf"^#{{2,4}}\s*5\.{i}\b", ov, flags=re.M)]
    r.check(not miss_sd, "OVERVIEW §5 System design đủ 5.1–5.9"
            + (f" — THIẾU: {', '.join(miss_sd)}" if miss_sd else ""))
    for key, label in (("5.7", "phân loại dữ liệu"), ("5.8", "triển khai — số instance · đứng sau proxy")):
        r.check(bool(table_rows(section("docs/arch/OVERVIEW.md", key))), f"OVERVIEW §{key} {label}: có ≥1 dòng")
    # ma trận vai×hành động — không ô trống
    matrix = table_rows(section("docs/PERSONAS.md", "§2"))
    empty = [c for row in matrix for c in row[1:] if not c]
    r.check(bool(matrix) and not empty, "PERSONAS §2 ma trận không ô trống")
    # mọi dòng CAPABILITIES có CAP-
    caps = table_rows(section("docs/CAPABILITIES-MAP.md", "§1"))
    r.check(bool(caps) and all("CAP-" in row[0] for row in caps), "CAPABILITIES: mọi dòng có CAP-")
    r.check(len(caps) >= MIN_CAPABILITIES, f"CAPABILITIES §1: {len(caps)} capability (tối thiểu {MIN_CAPABILITIES})")
    thin = feat_ac_shortfalls()
    r.check(not thin, f"mỗi FEAT ≥{MIN_AC_PER_FEAT} AC (happy · validation · error · a11y)"
            + (f" — THIẾU: {', '.join(thin[:6])}" if thin else ""))
    # ROADMAP có wave + phases
    waves = roadmap_all_waves()
    r.check(bool(waves), "ROADMAP §1 có ≥1 wave")
    r.check(bool(waves) and all(any("BUILD" in c.upper() for c in row) for row in waves),
            "mỗi wave khai phases (≥ BUILD)")
    # domain-ba A — bảng luồng nghiệp vụ: có, Authority ký, không còn ô CHƯA HỎI (chống suy diễn actor)
    flows = section("docs/INTERVIEW.md", "Luồng nghiệp vụ đã xác nhận")
    n_flow = len(re.findall(r"^\*\*Luồng:", flows, flags=re.M))
    unsigned = len(re.findall(r"chốt bởi Authority:\s*(\{\{|\s*$|—)", flows, flags=re.M))
    unasked = len(re.findall(r"CHƯA HỎI", flows))
    r.check(n_flow >= 1 and unsigned == 0 and unasked == 0,
            f"INTERVIEW §Luồng nghiệp vụ: {n_flow} bảng, Authority ký, không ô CHƯA HỎI"
            + (f" — chưa ký: {unsigned}" if unsigned else "") + (f" — CHƯA HỎI: {unasked}" if unasked else ""))
    # domain-ba A.6 — bảng chính sách từng hành động: có dòng, không ô trống (chống "tài liệu im lặng" về luật)
    policy = policy_rows(flows)
    blank = sum(1 for row in policy for c in row if not c)
    r.check(bool(policy) and not blank,
            f"INTERVIEW bảng chính sách từng hành động: {len(policy)} dòng, không ô trống"
            + (f" — {blank} ô trống (không áp dụng → ghi `n/a — <lý do>`)" if blank else "")
            + ("" if policy else " — CHƯA có bảng (domain-ba A.6)"))
    # mockup wave đầu (wave 1 dựng lúc DOCUMENT) — màn UI in-scope đều có file, không khai suông
    first_wave = waves[0][0].strip() if waves and waves[0] else "1"
    miss = missing_wave_mockups(first_wave)
    r.check(not miss, f"mockup màn UI in-scope wave {first_wave} đều có file"
            + (f" — THIẾU: {', '.join(miss)} (khai trong SCREEN-MAP nhưng chưa dựng .html)" if miss else ""))
    _check_mockup_api(r, first_wave)
    _check_contrast(r)
    n_ch = challenge_count("DOCUMENT")
    r.check(n_ch >= 3, f"Challenge DOCUMENT: {n_ch} câu PASS (cần ≥3, trong đó ≥1 journey-walk) — §Challenge log")
    dec_rows = [ln for ln in read_live("docs/DECISIONS.md").splitlines()
                if ln.strip().startswith("| DEC-") and "{{" not in ln]
    r.check(len(dec_rows) >= 2, "≥2 dòng DECISIONS (đã điền, không placeholder)")
    sec = section("STATE.md", "DOCUMENT")
    for item in re.findall(r"- \[ \] (.+)", sec):
        if "Scope khoá" not in item:
            r.check(False, f"[STATE chưa tick] {item[:70]}")
    # Scope khoá là ô CUỐI: tick sau khi mọi mục trên xanh (document.md Bước cuối) → đỏ ở đây trước lúc đó là đúng
    r.check(scope_locked(), "Scope khoá (STATE tick) — ô cuối, tick sau khi mọi mục trên xanh")


def gate_build(r: Report) -> None:
    wave = state_wave()
    if wave.isdigit() and int(wave) >= 2:
        _check_reviewed(r, wave)
    else:
        r.note("wave 1 — miễn wave_reviewed (fresh từ DOCUMENT)")
    _check_convention_debt(r, wave)
    # bất biến chuyển wave: đang BUILD thì VERIFY/SHIP chưa thể xong; wave trước phải đóng bằng next_wave.py + commit
    leftover = [ph for ph in ("VERIFY", "SHIP") if re.search(r"- \[[xX]\]", section("STATE.md", ph))]
    r.check(not leftover, "không còn ô VERIFY/SHIP đã tick khi đang BUILD"
            + (f" — CÒN tick ở {', '.join(leftover)}: sót từ wave trước (đóng wave làm tay?) → chạy lại reset" if leftover else ""))
    if wave.isdigit() and int(wave) >= 2:
        prev = f"archive/wave-{int(wave) - 1}"
        tracked = subprocess.run(["git", "ls-files", prev], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        r.check(bool(tracked), f"{prev} tồn tại + đã commit (đóng wave bằng next_wave.py)")
    miss = missing_wave_mockups(wave)
    r.check(not miss, f"màn UI in-scope wave {wave} đều có mockup"
            + (f" — THIẾU: {', '.join(miss)} (→ /document top-up dựng mockup TRƯỚC khi code)" if miss else ""))
    _check_mockup_api(r, wave)
    todo = pending_topup(wave)
    r.check(not todo, f"backlog xếp wave {wave} cần top-up đều đã top-up"
            + (f" — CHƯA: {' | '.join(todo)} (→ /document top-up, xong ghi `đã top-up → …` ở cột Xử)" if todo else ""))
    _check_proof(r, wave)
    _check_flows(r, wave)
    # test tích hợp theo AC — lỗi mức LUỒNG (nhiều bước · DB thật · job) phải bị bắt ở BUILD, unit test có mock không thấy
    gaps, n_it = integration_ac_gaps(wave)
    acs = in_scope_acs(wave)
    r.check(bool(acs) and not gaps, f"mỗi AC in-scope wave {wave} có ≥1 test TÍCH HỢP nhắc mã `FEAT-x AC-n` "
            f"(thư mục integration/ · DB thật — ref-<kind>-test; {n_it} file tích hợp)"
            + (f" — CHƯA: {', '.join(gaps[:8])}" + (f" (+{len(gaps) - 8})" if len(gaps) > 8 else "") if gaps else "")
            + ("" if acs else " — không đọc được AC in-scope"))
    h2 = h2_in_tests()
    r.check(not h2, "test không dùng DB nhúng thay DB thật (H2 / SQLite khi production không phải SQLite — ref-<kind>-test)"
            + (f" — ở: {', '.join(h2[:4])}" if h2 else ""))
    _state_checkboxes(r, "BUILD")


def _check_reviewed(r: Report, wave: str) -> None:
    row = roadmap_wave_row(wave)
    idx = _col_index("Rà lại")
    val = row[idx] if row and idx is not None and idx < len(row) else ""
    r.check(bool(val) and val not in ("—", "-"), f"ROADMAP wave {wave} có `Rà lại` (wave_reviewed)")


def _check_proof(r: Report, wave: str) -> None:
    """proof.json MÁY-sinh (capture_proof.py) — không tin tick tay: make check xanh · chụp trên code ĐÃ commit, đúng
    commit mới nhất của services/ (sửa code sau lần chụp = proof cũ) · mọi target container hoá wave khai healthy."""
    proof = read_proof(wave)
    if not proof:
        r.check(False, "thiếu tracking/wave-N/proof.json — chạy `python scripts/capture_proof.py`")
        return
    r.check(bool(proof.get("check", {}).get("ok")), "make check xanh (proof.json — máy sinh)")
    code = proof.get("code") or {}
    fresh = not code.get("dirty", True) and code.get("commit") == last_code_commit()
    r.check(fresh, "proof chụp trên code đã commit, đúng commit mới nhất của services/"
            + ("" if fresh else " — còn sửa dở hoặc code đổi sau lần chụp → commit rồi chạy lại capture_proof"))
    # target phủ đủ wave — đối chiếu ROADMAP §1 cột Target ↔ proof.targets (chống "khai 2 làm 1")
    declared = parse_wave_targets(wave)
    if not declared:
        r.check(False, f"ROADMAP §1 wave {wave}: cột Target không parse được target nào (không xác nhận được phủ đủ)")
    ptargets = {t.get("target"): t for t in proof.get("targets", [])}
    for name, kind in declared:
        if kind in PROVEN:
            t = ptargets.get(name)
            r.check(bool(t) and bool(t.get("healthy")), f"target `{name}` ({kind}) chạy thật — proof healthy")
        else:  # mobile — không proof qua docker, dựa tick STATE (emulator)
            r.note(f"target `{name}` ({kind}) — emulator, không proof docker; dựa ô tick STATE")


def flow_gaps(feats: set[str], flows: list[dict], commit: str) -> list[str]:
    """/build Bước 7: FEAT có AC in-scope chưa có lượt tự kiểm luồng THÔNG — rc 0 · lệnh chạm hệ đang chạy ·
    trên đúng commit code hiện tại (sửa code sau lần thử = phải thử lại)."""
    ok = [f for f in flows if f.get("rc") == 0 and f.get("live") and not f.get("dirty") and f.get("commit") == commit]
    covered = {x for f in ok for x in f.get("feats", [])}
    return sorted(feats - covered)


def _check_flows(r: Report, wave: str) -> None:
    proof = read_proof(wave) or {}
    feats = {f for f, _ in in_scope_acs(wave)}
    gaps = flow_gaps(feats, proof.get("flows", []), last_code_commit())
    r.check(bool(feats) and not gaps, f"Bước 7 — mỗi FEAT có AC in-scope có luồng tự kiểm THÔNG trên hệ đang chạy "
            f"(`capture_proof.py --flow … --feat … -- <lệnh thử>`, đúng commit code hiện tại)"
            + (f" — CHƯA: {', '.join(gaps[:8])}" + (f" (+{len(gaps) - 8})" if len(gaps) > 8 else "") if gaps else ""))


def _check_impact(r: "Report", wave: str, rows: list[dict], text: str) -> None:
    """Wave ≥ 2: TC cũ chạy lại được CHỌN theo phạm vi ảnh hưởng của wave — không chạy lại cả bộ cộng dồn."""
    block = impact_block(text)
    ok_block = bool(block) and not any("{{" in ln for ln in block)
    r.check(ok_block, "test-cases.md có đoạn `## Phạm vi ảnh hưởng` (thay đổi của wave → cái cũ bị ảnh hưởng → TC chọn)"
            + ("" if ok_block else " — THIẾU hoặc chưa điền: phân tích phạm vi ảnh hưởng TRƯỚC khi viết TC mới "
                                  "(specialist-testing §Regression theo phạm vi ảnh hưởng)"))
    carried = [x for x in rows if x["src"] == "R"]
    row, idx = roadmap_wave_row(wave), _col_index("Phụ thuộc wave trước")
    dep = row[idx].strip() if row and idx is not None and idx < len(row) else ""
    depends = dep not in ("", "—", "-", "–")
    r.check(bool(carried) or not depends, f"wave {wave} phụ thuộc wave trước → có ≥1 TC cũ chọn chạy lại (nguồn R)"
            + ("" if (carried or not depends) else " — 0 TC nguồn R: wave dùng thứ đã giao mà không chạy lại TC nào"))
    known = archived_tc_ids()
    fake = [x["tc"] for x in carried if x["tc"] not in known]
    r.check(not fake, "mọi TC nguồn R có mặt trong archive/ (giữ mã gốc)"
            + (f" — KHÔNG có trong archive: {', '.join(fake[:6])}" if fake else ""))
    drift = r_desc_drift(carried, archived_tc_desc())
    r.check(not drift, "TC nguồn R chép NGUYÊN VĂN `mô tả` bản archive (hành vi mới → TC mới, không thêm vế vào TC cũ)"
            + (f" — KHÁC archive: {', '.join(drift[:6])}" + (f" (+{len(drift) - 6})" if len(drift) > 6 else "") if drift else ""))
    b_empty = [ln[:60] for ln in block if re.match(r"[-*]\s*B\s*·", ln) and not re.search(r"TC-\d+-\d+", ln)]
    r.check(not b_empty, "mỗi dòng `B ·` (code sửa logic AC cũ) có ≥1 TC chọn"
            + (f" — CHƯA: {'; '.join(b_empty[:3])}" if b_empty else ""))
    fresh = [x for x in rows if x["src"] != "R"]
    if len(carried) > len(fresh):
        r.note(f"TC cũ chạy lại ({len(carried)}) nhiều hơn TC mới ({len(fresh)}) — rà lại phạm vi: dòng A chỉ cần smoke, "
               "dòng B chỉ lấy TC trúng ca dễ vỡ, luật chung toàn hệ chỉ cần TC mẫu")
    if known:
        r.note(f"TC cũ chọn chạy lại: {len(carried)} / {len(known)} TC ở archive")


def _check_convention_debt(r: Report, wave: str) -> None:
    """Nợ convention TOÀN code (proof.json `convention_debt`, capture_proof đếm) so với proof lúc đóng wave trước —
    CHỈ BÁO. Review soi diff nên nợ cũ không ai soi lại; chỉ số TĂNG = nợ phình (luật cứng của review-<kind> §3)."""
    try:
        cur = json.loads(read(f"tracking/wave-{wave}/proof.json") or "{}").get("convention_debt") or {}
    except Exception:
        return
    if not cur:
        return
    prev = str(int(wave) - 1) if wave.isdigit() else ""
    try:
        old = json.loads(read(f"archive/wave-{prev}/tracking/wave-{prev}/proof.json") or "{}").get("convention_debt") or {}
    except Exception:
        old = {}
    if not old:
        r.note("nợ convention (toàn code): " + " · ".join(
            f"{t}: " + ", ".join(f"{k} {v}" for k, v in c.items() if v and k != "mapper") for t, c in cur.items())
            + " — chưa có mốc wave trước, wave này làm mốc")
        return
    up = [f"{t}.{k} {old[t][k]}→{v}" for t, c in cur.items() for k, v in c.items()
          if k != "mapper" and t in old and k in old[t] and v > old[t][k]]
    if up:
        r.note(f"nợ convention TĂNG so với đóng wave {prev}: {', '.join(up[:10])} — luật cứng (review-<kind> §3 · PMD/ArchUnit/ESLint), "
               "sửa phần mới thêm hoặc ghi DECISIONS baseline + wave trả nợ")


def gate_verify(r: Report) -> None:
    wave = state_wave()
    tc = f"tracking/wave-{wave}/test-cases.md"
    txt = read(tc)
    rows = tc_rows(txt)   # khung templates/TEMPLATE.test-cases.md — đọc theo TÊN cột
    r.check(exists(tc) and bool(rows), f"{tc}: có bảng TC (khung TEMPLATE.test-cases.md)")
    _check_convention_debt(r, wave)
    extra = tracking_extras(wave)
    r.check(not extra, f"tracking/wave-{wave}/ chỉ có 3 file (luật #9: test-cases.md · fidelity.md · proof.json)"
            + (f" — THỪA: {', '.join(extra[:5])} (script chạy TC ở qa-scripts/ → xoá khi kết luận QC · ảnh/log/file tạm khác → để NGOÀI repo)" if extra else ""))
    # hết 3 lượt sửa (verify.md Bước 5): dòng còn mở được chuyển `→ backlog wave N+1` — chỉ nhận khi §Findings đã ghi tới lượt 3
    k = tw_round(rows)   # lượt test-writer ĐÃ chạy lại — gộp 2 lượt vào 1 lần chạy thì chỉ tính 1
    rounds = [k] if k else []
    capped = k >= 3
    moved = lambda txt: capped and bool(re.search(r"backlog\s*wave", txt or "", re.I))
    tri = triage(section("STATE.md", "Findings"))
    protected = lambda x: x["src"] == "R" or bool(re.search(r"@smoke|@trọng-yếu", x["tag"]))
    # vòng sửa kín: mỗi lượt, mọi TC FAIL / BLOCKED hoặc được chạy lại, hoặc có nhãn backlog / chặn hạ tầng (verify.md Bước 5)
    if k:
        miss = loop_misses(rows, tri, k)
        r.check(not miss, f"vòng sửa lượt {k}: mọi TC FAIL / BLOCKED đã chạy lại ở lượt {k} hoặc có nhãn `backlog` / `chặn hạ tầng` "
                "ở dòng mở lượt (verify.md Bước 5)" + (f" — BỎ SÓT {len(miss)}: {', '.join(miss[:8])}" if miss else ""))
    # chặn hạ tầng: không tính lỗi code, nhưng phải có nguyên nhân + đã thử gì + điều kiện mở lại để Authority xét
    blocked_ok = {x["tc"] for x in rows if x["res"].startswith("BLOCKED") and tri.get(x["tc"], ("",))[0] == "chặn hạ tầng"
                  and re.search(r"đã thử", tri[x["tc"]][1], re.I) and re.search(r"mở lại", tri[x["tc"]][1], re.I)}
    weak = [t for t, (lb, _) in tri.items() if lb == "chặn hạ tầng" and t not in blocked_ok]
    if weak:
        r.note(f"{len(weak)} TC gắn `chặn hạ tầng` nhưng thiếu `đã thử:` / `mở lại khi:` hoặc không phải BLOCKED — "
               f"chưa tính là chặn ({', '.join(weak[:6])})")
    if blocked_ok:
        r.note(f"CHẶN HẠ TẦNG — không tính lỗi code, Authority xét nguyên nhân / đã thử / điều kiện mở lại: "
               + " · ".join(f"{t} ({tri[t][1].strip()[len(t):].strip(' ()')[:90]})" for t in sorted(blocked_ok)[:6]))
    # không còn TC chưa xong: FAIL · BLOCKED · CHƯA CHẠY · trống (CHƯA CÓ QUY ĐỊNH không tính — không phải bug, đi backlog)
    open_tc = [x for x in rows if (not x["res"] or x["res"].startswith(("FAIL", "BLOCKED", "CHƯA CHẠY"))) and x["tc"] not in blocked_ok]
    deferred = [x for x in open_tc if x["res"].startswith(("FAIL", "BLOCKED")) and capped and not protected(x)
                and ((moved(x["ev"]) and tc_deferrable(x)) or tri.get(x["tc"], ("",))[0] == "backlog")]
    refused = [x["tc"] for x in open_tc if moved(x["ev"]) and x not in deferred]
    if refused:
        r.note(f"{len(refused)} TC ghi `→ backlog` nhưng KHÔNG được chuyển ({', '.join(refused[:6])}) — chưa được test-writer "
               "chạy lại lần nào trong vòng sửa (kết quả thiếu `(lượt k)`), hoặc là @trọng-yếu / @smoke / nguồn R")
    bad = [f"{x['tc']}:{x['res'] or 'trống'}" for x in open_tc if x not in deferred]
    r.check(not bad, "không còn TC FAIL / BLOCKED / CHƯA CHẠY (kết quả trống = CHƯA CHẠY)"
            + (f" — {len(bad)}: {', '.join(bad[:6])}" if bad else ""))
    if deferred:
        r.note(f"{len(deferred)} TC FAIL / BLOCKED đã chuyển sang wave sau khi hết 3 lượt ({', '.join(x['tc'] for x in deferred[:6])})"
               " — kết luận tối đa ĐẠT CÓ ĐIỀU KIỆN, liệt kê trong báo cáo")
    # mọi AC in-scope có ≥1 TC PASS (tính TỪNG AC — 1 TC PASS cho cả wave không đủ)
    acs = in_scope_acs(wave)
    passed = {p for x in rows if x["res"].startswith("PASS") for p in parse_ac_cell(x["ac"], expand=False)}
    held = {p for x in deferred for p in parse_ac_cell(x["ac"], expand=False)}
    uncovered = [f"{f} AC-{n}" for f, n in acs if (f, n) not in passed and (f, n) not in held]
    r.check(bool(acs) and not uncovered, f"mọi AC in-scope wave {wave} có TC PASS ({len(acs)} AC)"
            + (f" — CHƯA: {', '.join(uncovered[:8])}" if uncovered else "")
            + ("" if acs else " — không đọc được AC in-scope (ROADMAP §1 cột AC in-scope + docs/feat/)"))
    _check_ac_baseline(r, wave)
    # regression: TC cũ chạy lại được CHỌN theo phạm vi ảnh hưởng (TC nguồn R không FAIL/BLOCKED/CHƯA CHẠY đã nằm ở kiểm trên;
    # ĐÃ THAY = TC cũ hết hợp lệ vì AC đổi qua top-up, có TC thay thế — bug-hunter rà đề kiểm TC thay có thật)
    if wave.isdigit() and int(wave) >= 2:
        _check_impact(r, wave, rows, txt)
    ev_pass = [len(x["ev"]) for x in rows if x["res"].startswith("PASS")]
    if ev_pass and sum(ev_pass) / len(ev_pass) > 300:
        r.note(f"bằng chứng PASS trung bình {sum(ev_pass) // len(ev_pass)} ký tự (> 300) — PASS ghi ≤ ~200: mỗi điểm kiểm một giá trị "
               "quan sát + mọi ngoại lệ; không kể môi trường / dữ liệu dựng / bước / lượt cũ (test-writer.md §Nguyên tắc)")
    gap = [x["tc"] for x in rows if x["res"].startswith("CHƯA CÓ QUY ĐỊNH")]
    if gap:
        r.note(f"CHƯA CÓ QUY ĐỊNH: {len(gap)} TC ({', '.join(gap[:6])}) — không chặn gate; báo Authority + ROADMAP §backlog")
    # §Findings: BLOCKER/MAJOR chỉ coi là đã xử khi agent xác nhận đã sửa, hoặc đã đẩy backlog
    open_major = [row for row in table_rows(section("STATE.md", "Findings"))
                  if len(row) >= 5 and re.search(r"BLOCKER|MAJOR", row[2].upper())
                  and (re.search(r"chưa đạt|bác nhầm", row[4], re.I)   # mở lại sau khi TC / dogfood thấy lỗi còn
                       or not re.search(r"fixed.*xác nhận|backlog|bác.*xác minh", row[4], re.I)
                       or ("BLOCKER" in row[2].upper() and re.search(r"hết 3 lượt", row[4], re.I)))]   # BLOCKER không được chuyển
    r.check(not open_major, "§Findings: hết BLOCKER/MAJOR chưa xử (Xử lý = `fixed — <agent> xác nhận` · `bác — <agent> xác minh` · `backlog`; "
            "hết 3 lượt chỉ MAJOR được chuyển `backlog — hết 3 lượt`, BLOCKER còn mở = KHÔNG ĐẠT)"
            + (f" — CÒN {len(open_major)}" if open_major else ""))
    ok_reason = r"nghi thiếu ac|ngoài scope|chưa có quy định" + (r"|hết 3 lượt" if capped else "")
    bare = [row for row in table_rows(section("STATE.md", "Findings"))
            if len(row) >= 5 and re.search(r"BLOCKER|MAJOR", row[2].upper()) and re.search(r"backlog", row[4], re.I)
            and not re.search(ok_reason, " ".join(row[3:5]), re.I)]
    if bare:
        r.note(f"{len(bare)} BLOCKER/MAJOR đẩy `backlog` mà không ghi lý do (nghi thiếu AC · ngoài scope · CHƯA CÓ QUY ĐỊNH "
               "· hết 3 lượt) — backlog chỉ hợp lệ cho các lý do đó, còn lại phải sửa (verify.md Bước 5)")
    if wave_screens(wave):   # có màn UI in-scope → picky phải phủ đủ + khớp (bằng chứng ở fidelity.md)
        absent, off = fidelity_gaps(wave)
        if capped:   # màn LỆCH đã ghi `→ backlog wave N+1` sau 3 lượt
            fid = {c[0].strip(): " ".join(c) for c in table_rows(read(f"tracking/wave-{wave}/fidelity.md")) if c}
            off = [c for c in off if not moved(fid.get(c, ""))]
        r.check(not absent, f"tracking/wave-{wave}/fidelity.md phủ đủ màn in-scope"
                + (f" — THIẾU dòng: {', '.join(absent)} (picky chưa soi)" if absent else ""))
        r.check(not off, "fidelity.md không còn màn LỆCH mockup"
                + (f" — LỆCH: {', '.join(off)}" if off else ""))
    _check_proof(r, wave)   # vòng sửa đổi code → proof phải chụp lại đúng commit mới nhất
    _state_checkboxes(r, "VERIFY")
    if capped:
        r.note(f"test-writer đã chạy lại tới lượt {max(rounds)} — hết 3 lượt (verify.md Bước 5): DỪNG sửa, dòng còn mở → `backlog "
               "wave N+1`; còn BLOCKER = KHÔNG ĐẠT, không còn = ĐẠT CÓ ĐIỀU KIỆN; báo Authority")


def gate_ship(r: Report) -> None:
    wave = state_wave()
    if not wave_declares_ship(wave):
        r.note(f"wave {wave} không khai SHIP → bỏ qua, đi /next-wave")
        return
    # gate SHIP chạy SAU deploy (Bước cuối) → đòi đủ cả mục (sau deploy); trước deploy guard_bc mới miễn các mục đó
    unchecked = count_rows("docs/PRODUCTION-READY.md", r"^- \[ \]")
    r.check(exists("docs/PRODUCTION-READY.md") and unchecked == 0,
            "PRODUCTION-READY 4 nhóm xanh — kể cả mục (sau deploy)" + (f" — CÒN {unchecked} mục" if unchecked else ""))
    if wave.isdigit() and int(wave) >= 2:
        # thiếu sổ KHÔNG được tính là xanh: section() trả rỗng thì bc3 = 0 (deploy không đảo ngược mà chưa có hợp đồng nào)
        r.check(exists("docs/BACKWARD-COMPAT.md"), "docs/BACKWARD-COMPAT.md tồn tại (sổ hợp đồng — wave ≥2 bắt buộc trước khi deploy)")
        bc3 = len(re.findall(r"^- \[ \]", section("docs/BACKWARD-COMPAT.md", "§3"), flags=re.MULTILINE))
        r.check(bc3 == 0, "BACKWARD-COMPAT §3 xanh (guard_bc)")
    _state_checkboxes(r, "SHIP")   # deploy/smoke/rollback tick tay — gate soi như BUILD/VERIFY


def gate_next_wave(r: Report) -> None:
    """Chấm SAU `next_wave.py --go` (STATE đã sang wave N+1). Chốt TRƯỚC khi đóng (VERIFY/SHIP xanh) nằm trong script."""
    wave = state_wave()
    prev = str(int(wave) - 1) if wave.isdigit() else ""
    r.check(bool(prev) and bool(_git("ls-files", f"archive/wave-{prev}")),
            f"archive/wave-{prev or 'N'} đã snapshot + commit (`next_wave.py --go` → git commit)")
    backlog = table_rows(section("docs/ROADMAP.md", "§3"))
    undisposed = [row for row in backlog if len(row) >= 4 and not row[3].strip()]
    r.check(not undisposed, "ROADMAP §3 backlog: mọi item đã định đoạt (cột Xử không trống)")
    if roadmap_wave_row(wave):
        _check_reviewed(r, wave)
    else:
        r.note(f"ROADMAP không còn wave {wave} → hết wave: teardown `docker compose down --volumes`, báo dự án xong")
    if prev and not bc_has_wave(prev):
        r.note(f"BACKWARD-COMPAT §1 chưa có dòng nào của wave {prev} — ghi bề mặt đã giao (API · bảng · event) của wave vừa đóng "
               "(next-wave.md Bước 1); wave không giao bề mặt mới thì bỏ qua")
    if prev:
        _check_review_layer(r, prev)


def _check_review_layer(r: Report, prev: str) -> None:
    """Rà lớp kiểm (next-wave.md Bước 1) — CHỈ BÁO: wave vừa đóng có ứng viên lỗi lọt mà KG không đổi từ mốc đóng wave
    trước = chưa rà · §Review-notes vượt trần = phải gấp."""
    try:
        from next_wave import leak_count       # cùng thư mục scripts/ — một chỗ đếm cho cả script lẫn gate
        from compact import KG_REVIEW_CAP, kg_review_notes
    except Exception:
        return
    arch = f"archive/wave-{prev}"
    leaks = leak_count(read(f"{arch}/STATE.md"), read(f"{arch}/tracking/wave-{prev}/test-cases.md"))
    base = _git("log", "-1", "--format=%H", "--", f"archive/wave-{int(prev) - 1}") if int(prev) > 1 else ""
    touched = _git("log", "--format=%H", *([f"{base}..HEAD"] if base else []), "--", "knowledge-base") \
        or _git("status", "--porcelain", "--", "knowledge-base")
    try:
        from next_wave import backlog_missing
        lost = backlog_missing(read(f"{arch}/STATE.md"), read("docs/ROADMAP.md"))
    except Exception:
        lost = []
    if lost:
        r.note(f"{len(lost)} finding wave {prev} ghi `backlog` mà KHÔNG có trong ROADMAP: {', '.join(lost[:10])} — "
               "gom vào ROADMAP §backlog, mỗi dòng mở đầu bằng mã gốc (next-wave.md Bước 1) — không mã thì không đối chiếu được = nợ rơi mất")
    if leaks and not touched:
        r.note(f"wave {prev} có {leaks} ứng viên lỗi lọt (`python scripts/next_wave.py` liệt kê) mà knowledge-base/ không đổi "
               "từ mốc đóng wave trước — chưa rà lớp kiểm (next-wave.md Bước 1): lỗi lọt → gộp MẪU → máy > §Invariants > §Review-notes")
    over = [f"{k} ({v})" for k, v in kg_review_notes().items() if v > KG_REVIEW_CAP]
    if over:
        r.note(f"KG §Review-notes vượt trần {KG_REVIEW_CAP} dòng: {', '.join(over)} — gấp: gộp mẫu gần nhau · xoá mẫu đã có "
               "máy chặn · xoá mẫu 2 wave liền không lặp")


# --------------------------------------------------------------- helpers -----

def count_rows_glob(dir_rel: str, pattern: str) -> int:
    d = ROOT / dir_rel
    if not d.exists():
        return 0
    return sum(1 for p in d.glob("*.md")
               if re.match(pattern, p.name) and not p.name.startswith("TEMPLATE"))


def roadmap_all_waves() -> list[list[str]]:
    return [row for row in table_rows(section("docs/ROADMAP.md", "§1"))
            if row and row[0].strip().isdigit()]


def _col_index(name: str) -> int | None:
    for line in section("docs/ROADMAP.md", "§1").splitlines():
        if line.strip().startswith("|") and name in line:
            headers = [c.strip() for c in line.strip("|").split("|")]
            for i, h in enumerate(headers):
                if name in h:
                    return i
    return None


def _state_checkboxes(r: Report, phase: str) -> None:
    sec = section("STATE.md", f"{phase} (wave") or section("STATE.md", phase)
    unchecked = re.findall(r"- \[ \] (.+)", sec)
    for item in unchecked:
        r.check(False, f"[STATE chưa tick] {item[:70]}")
    # tick mang số wave KHÁC wave đang chạy = tick cũ không được reset (đóng wave làm tay) → không tin
    wave = state_wave()
    for item in re.findall(r"- \[[xX]\] (.+)", sec):
        old = [w for w in re.findall(r"wave-(\d+)/", item) if w != wave]   # chỉ đường dẫn bằng chứng (tracking/wave-N/…), không bắt lời ghi chú
        if wave.isdigit() and old:
            r.check(False, f"[STATE tick cũ wave {old[0]}] {item[:60]} — bỏ tick, đo lại cho wave {wave}")
    if not unchecked and sec:
        r.note(f"STATE gate {phase}: mọi mục đã tick")


def _state_shape(r: Report) -> None:
    """STATE.md phải giữ khung templates/TEMPLATE.state.md: heading · chữ ô gate · trường đầu."""
    tpl = read("templates/TEMPLATE.state.md")
    if not tpl:
        return
    live = read("STATE.md")
    lines, bad, sec = {ln.strip() for ln in live.splitlines()}, [], ""
    for ln in tpl.splitlines():
        s = ln.strip()
        if s.startswith("## ") or s.startswith("### "):
            sec = s
            if s not in lines:
                bad.append(f"heading thiếu/bị sửa: {s[:60]}")
        box = re.match(r"- \[ \] (.+)", s)
        # ô DOCUMENT tick 1 lần cho cả dự án (giữ chữ bản lúc chạy) → chỉ soi chữ ô wave-scoped (next_wave dựng lại mỗi wave)
        if box and "DOCUMENT" not in sec and not re.search(rf"^\s*- \[[ xX]\] {re.escape(box.group(1))}", live, flags=re.M):
            bad.append(f"ô gate thiếu/bị sửa chữ: {box.group(1)[:50]}")
        fld = re.match(r"^([^\s:`>#|\-][^:]*?)\s+:\s", ln)
        if fld and not re.search(rf"^{re.escape(fld.group(1))}\s+:", live, flags=re.M):
            bad.append(f"thiếu trường đầu: {fld.group(1)}")
    for b in bad:
        r.check(False, f"[STATE lệch khung template] {b}")
    if not bad:
        r.note("STATE giữ đúng khung templates/TEMPLATE.state.md")
    else:
        r.note("→ trả heading/chữ ô/trường về đúng template; bằng chứng ghi dòng con dưới ô hoặc vào log")


GATES = {
    "DOCUMENT": gate_document, "BUILD": gate_build, "VERIFY": gate_verify,
    "SHIP": gate_ship, "NEXT-WAVE": gate_next_wave,
}


def main(argv: list[str]) -> int:
    phase = (argv[1].upper() if len(argv) > 1 else phase_from_state()).replace(" ", "-")
    if phase not in GATES:
        print(f"Phase không rõ: {phase!r}. Chọn: {', '.join(GATES)}", file=sys.stderr)
        return 2
    print(f"[gate {phase}]  (nguồn: PROTOCOL.md §6)")
    r = Report()
    _state_shape(r)
    GATES[phase](r)
    print(f"\n{'PASS — rời phase được' if r.ok else 'CÒN THIẾU — chưa rời phase'}")
    return 0 if r.ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
