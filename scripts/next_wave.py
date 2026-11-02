#!/usr/bin/env python3
"""next_wave.py — đóng wave hiện tại (snapshot, KHÔNG reset docs) + mở wave kế.

- Snapshot `archive/wave-N/` (copy HẾT, không chọn lọc) → sự tồn tại = cờ "đã đóng" (từ chối đóng 2 lần).
- Dựng lại phần **WAVE-SCOPED** của `STATE.md` từ `templates/TEMPLATE.state.md` (gate BUILD/VERIFY/SHIP/NEXT-WAVE ·
  3 log) — xoá luôn đuôi heading/chữ ô bị sửa tay · set `Wave: N+1` + `Phases wave này` từ ROADMAP §1.
- **KHÔNG reset `docs/`** (trí nhớ qua wave). RÀ LẠI kế hoạch + stamp ngày vào ô `Rà lại` của wave N+1 do MAIN làm ở `/next-wave`.
- In **số liệu lớp kiểm** của wave đang đóng (finding theo nguồn · bị bác · có từ trước · lượt sửa · ứng viên lỗi lọt) + xu hướng
  các wave trong archive — đầu vào của `/next-wave` Bước 1 · Rà lớp kiểm. Chỉ đọc.

Usage: python scripts/next_wave.py [--go] [--accept-red=DEC-x]
  (không --go = xem trước, không sửa gì · gate VERIFY/SHIP đỏ → từ chối, trừ --accept-red do Authority quyết)
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "STATE.md"
TEMPLATE = ROOT / "templates" / "TEMPLATE.state.md"
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def state_field(text: str, name: str) -> str:
    m = re.search(rf"{re.escape(name)}\s*:\s*(.+)", text)
    return m.group(1).strip() if m else ""


def _block(t: str, head: str) -> re.Match | None:
    """Khối từ dòng `head…` tới heading cùng cấp/`---` kế tiếp (đuôi heading sửa tay vẫn bắt được)."""
    lvl = head.split(" ")[0]
    return re.search(rf"^{re.escape(head)}[^\n]*\n.*?(?=^{lvl} |^## |^---|\Z)", t, flags=re.M | re.S)


def roadmap_phases(wave: int) -> str:
    rm = ROOT / "docs" / "ROADMAP.md"
    if not rm.exists():
        return ""
    for ln in rm.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if ln.strip().startswith("|") and cells[0] == str(wave):
            return next((c for c in cells[1:] if re.fullmatch(r"[A-Z, \-\[\]]*BUILD[A-Z, \-\[\]]*", c)), "")
    return ""


def gate_ok(phase: str) -> bool:
    """Chạy `gate.py <phase>` — exit 0 = xanh."""
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "gate.py"), phase], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode == 0


def accept_ok(dec_id: str) -> tuple[bool, str]:
    """`--accept-red=<DEC-id>`: dòng DECISIONS phải có thật, thuộc loại `ý-Authority` và ghi rõ 'KHÔNG ĐẠT'
    (không chỉ cần chuỗi id xuất hiện đâu đó trong file)."""
    dec = ROOT / "docs" / "DECISIONS.md"
    text = dec.read_text(encoding="utf-8") if dec.exists() else ""
    row = next((ln for ln in text.splitlines() if re.match(rf"\|\s*{re.escape(dec_id)}\s*\|", ln)), "")
    if not row:
        return False, f"không thấy dòng {dec_id} trong docs/DECISIONS.md"
    low = row.lower()
    if "ý-authority" not in low or "không đạt" not in low:
        return False, f"dòng {dec_id} phải thuộc loại `ý-Authority` và ghi rõ 'KHÔNG ĐẠT' (Authority quyết đóng dù chưa đạt)"
    return True, ""


def rearm_bc() -> bool:
    """Bỏ tick BACKWARD-COMPAT §3 (checklist rà mỗi wave) để wave mới rà lại. §1 (sổ hợp đồng) KHÔNG đụng."""
    p = ROOT / "docs" / "BACKWARD-COMPAT.md"
    if not p.exists():
        return False
    t = p.read_text(encoding="utf-8")
    m = re.search(r"^## §3.*?(?=^## |\Z)", t, flags=re.M | re.S)
    if not m or not re.search(r"- \[[xX]\]", m.group(0)):
        return False
    p.write_text(t[:m.start()] + re.sub(r"- \[[xX]\]", "- [ ]", m.group(0)) + t[m.end():], encoding="utf-8")
    return True


# ------------------------------------------------- số liệu lớp kiểm (CHỈ ĐỌC) ---
# Đọc §Findings + test-cases của một wave → đo lớp review: bao nhiêu finding thật / bị bác / có từ trước, mấy lượt mới qua,
# và ỨNG VIÊN lỗi lọt (thứ lớp sau bắt được) để MAIN đối chiếu ở /next-wave Bước 1 · Rà lớp kiểm. Nhãn chưa dùng → đếm 0.

def _rows(block: str) -> list[list[str]]:
    out = []
    for ln in block.splitlines():
        s = ln.strip()
        if s.startswith("|") and set(s) - set("|-: "):
            out.append([c.strip() for c in s.strip("|").split("|")])
    return out[1:]   # bỏ header


def _findings(state_text: str) -> str:
    m = re.search(r"^## [^\n]*Findings[^\n]*\n(.*?)(?=^## |\Z)", state_text, flags=re.M | re.S)
    return re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S) if m else ""


def _disposition(row: list[str]) -> str:
    x = " ".join(row[3:5]).lower()
    if "chưa đạt" in row[4].lower():
        return "chưa-đạt"      # đã sửa (2c / lượt trước) mà TC / dogfood còn thấy lỗi
    if "bác nhầm" in row[4].lower():
        return "bác-nhầm"      # bị bác mà TC / dogfood thấy lỗi thật — bước xác minh chéo sai
    if "bác" in x:
        return "bác-cố-ý" if "cố ý" in x else "bác-sai"
    if re.search(r"có[- ]từ[- ]trước", x):
        return "có-từ-trước"
    if "fixed" in row[4].lower():
        return "fixed"
    return "backlog" if "backlog" in row[4].lower() else "mở"


def wave_metrics(state_text: str, tc_text: str) -> dict:
    """{agent: {tổng, fixed, bác-sai, bác-cố-ý, có-từ-trước, backlog, mở}} · lượt · ứng viên lọt.
    Ứng viên lọt: finding BLOCKER/MAJOR của persona/dogfood (không bị bác) · TC từng FAIL = còn FAIL/BLOCKED, hoặc có ghi
    `FAIL` trong ô kết quả, hoặc mã TC được nhắc trong §Findings. `PASS (lượt k)` trơn KHÔNG tính — smoke / TC nguồn R
    được chạy lại theo lệ mà chưa từng FAIL cũng ghi vậy."""
    block = _findings(state_text)
    wave = state_field(state_text, "Wave").split()[0] if state_field(state_text, "Wave") else ""
    by: dict[str, dict[str, int]] = {}
    leak_find: dict[str, int] = {}
    tc_seen: set[str] = set()
    for row in _rows(block):
        if len(row) < 5 or not re.search(r"BLOCKER|MAJOR|MINOR", row[2].upper()):
            continue   # dòng `Lượt k — sửa …` / dòng trống
        src = (re.split(r"[\s(,·/]", row[1].replace("`", "").strip().lower()) or ["?"])[0] or "?"
        d = _disposition(row)
        c = by.setdefault(src, dict.fromkeys(("tổng", "fixed", "bác-sai", "bác-cố-ý", "có-từ-trước", "backlog", "mở", "chưa-đạt", "bác-nhầm"), 0))
        c["tổng"] += 1
        c[d] += 1
        if d.startswith("bác"):
            continue
        tc_seen |= set(re.findall(r"TC-\d+-\d+", row[3]))   # TC FAIL được ghi thành finding (thường nguồn test-writer)
        if src.startswith(("persona", "main", "dogfood")) and re.search(r"BLOCKER|MAJOR", row[2].upper()):
            leak_find[src] = leak_find.get(src, 0) + 1
    rounds = [int(n) for n in re.findall(r"\b(?:lượt|vòng)\s*([1-9])\b", block, flags=re.I)]
    lines = [ln for ln in tc_text.splitlines() if ln.strip().startswith("|")]
    head = [h.strip().lower() for h in lines[0].strip().strip("|").split("|")] if lines else []
    col = lambda name: next((i for i, h in enumerate(head) if h.startswith(name)), None)
    i_tc, i_src, i_res = col("tc"), col("nguồn"), col("kết quả")
    src_of: dict[str, str] = {}
    for row in _rows("\n".join(lines)):
        get = lambda i: row[i].replace("`", "").strip() if i is not None and i < len(row) else ""
        src_of[get(i_tc)] = get(i_src).upper()
        if re.search(r"fail|blocked", get(i_res).lower()):
            tc_seen.add(get(i_tc))
    def is_r(tc: str) -> bool:   # nguồn R trong đề, hoặc TC wave khác được nhắc ở §Findings
        m = re.match(r"TC-(\d+)-", tc)
        return src_of.get(tc) == "R" or (tc not in src_of and bool(wave) and bool(m) and m.group(1) != wave)
    tc_seen.discard("")
    order = lambda tc: tuple(int(x) for x in re.findall(r"\d+", tc))
    return {"by": by, "rounds": max(rounds, default=0), "leak_find": leak_find,
            "tc_fail": sorted((t for t in tc_seen if not is_r(t)), key=order),
            "tc_r": sorted((t for t in tc_seen if is_r(t)), key=order)}


def leak_count(state_text: str, tc_text: str) -> int:
    m = wave_metrics(state_text, tc_text)
    return sum(m["leak_find"].values()) + len(m["tc_fail"]) + len(m["tc_r"])


_CODE = re.compile(r'\b([A-Z]{1,3}\d*-[A-Z]?\d+[a-z]?)\b')


def backlog_missing(state_text: str, roadmap_text: str) -> list[str]:
    """Mã finding có Xử lý = backlog (mọi severity) mà KHÔNG có trong docs/ROADMAP.md — /next-wave Bước 1 phải gom
    trước khi STATE bị reset, sót = nợ rơi mất (không wave nào trả)."""
    out = []
    for row in _rows(_findings(state_text)):
        if len(row) < 5 or "backlog" not in row[4].lower() or not re.search(r"BLOCKER|MAJOR|MINOR", row[2].upper()):
            continue
        m = _CODE.search(row[3])
        if m and m.group(1) not in roadmap_text:
            out.append(m.group(1))
    return out


def _summary(m: dict) -> str:
    tot = sum(c["tổng"] for c in m["by"].values())
    bac = sum(c["bác-sai"] + c["bác-cố-ý"] for c in m["by"].values())
    pct = f"{100 * bac // tot}%" if tot else "—"
    reo = sum(c.get("chưa-đạt", 0) for c in m["by"].values())
    wrong = sum(c.get("bác-nhầm", 0) for c in m["by"].values())
    return (f"finding {tot} · bị bác {bac} ({pct}) · bác nhầm {wrong} · sửa chưa đạt {reo} · lượt sửa {m['rounds']} · "
            f"ứng viên lọt: persona {sum(m['leak_find'].values())} · TC {len(m['tc_fail'])} · TC cũ (R) {len(m['tc_r'])}")


def print_review_report(n: int, state_text: str) -> None:
    tc = ROOT / "tracking" / f"wave-{n}" / "test-cases.md"
    m = wave_metrics(state_text, tc.read_text(encoding="utf-8") if tc.exists() else "")
    leaks = sum(m["leak_find"].values()) + len(m["tc_fail"]) + len(m["tc_r"])
    print(f"\n  ── Lớp kiểm wave {n} (next-wave.md Bước 1 · Rà lớp kiểm) ──")
    if m["by"]:
        print(f"    {'nguồn':<16}{'tổng':>5}{'fixed':>7}{'bác-sai':>9}{'bác-cố-ý':>10}{'có-từ-trước':>13}{'backlog':>9}{'mở':>5}")
        for src, c in sorted(m["by"].items()):
            print(f"    {src:<16}{c['tổng']:>5}{c['fixed']:>7}{c['bác-sai']:>9}{c['bác-cố-ý']:>10}"
                  f"{c['có-từ-trước']:>13}{c['backlog']:>9}{c['mở']:>5}")
    else:
        print("    §Findings trống")
    print(f"    {_summary(m)}")
    if m["leak_find"]:
        print("    · finding persona/dogfood BLOCKER/MAJOR: " + " · ".join(f"{k} {v}" for k, v in sorted(m["leak_find"].items())))
    for label, items in (("TC từng FAIL", m["tc_fail"]), ("TC cũ (R) từng FAIL — lọt từ wave trước", m["tc_r"])):
        if items:
            print(f"    · {label}: {', '.join(items[:12])}" + (f" … (+{len(items) - 12})" if len(items) > 12 else ""))
    if leaks:
        print("    → mỗi ứng viên: reviewer/bug-hunter CÓ báo chỗ này không? Không → lỗi lọt: gộp theo MẪU → máy > §Invariants > §Review-notes")
    rm = ROOT / "docs" / "ROADMAP.md"
    lost = backlog_missing(state_text, rm.read_text(encoding="utf-8") if rm.exists() else "")
    if lost:
        print(f"    ! {len(lost)} finding Xử lý = backlog CHƯA có trong ROADMAP: {', '.join(lost[:15])}"
              + (f" … (+{len(lost) - 15})" if len(lost) > 15 else "") + " — gom vào ROADMAP §backlog TRƯỚC --go (nợ không wave nào trả)")
    trend = []
    for p in sorted((ROOT / "archive").glob("wave-*/STATE.md"), key=lambda p: int(re.sub(r"\D", "", p.parent.name) or 0)):
        k = p.parent.name.split("-")[-1]
        tcp = p.parent / "tracking" / f"wave-{k}" / "test-cases.md"
        trend.append(f"    wave {k}: " + _summary(wave_metrics(p.read_text(encoding="utf-8"),
                                                             tcp.read_text(encoding="utf-8") if tcp.exists() else "")))
    if trend:
        print("    Xu hướng (archive):")
        print("\n".join(trend))


def reset_state(text: str, next_wave: int) -> str:
    if not TEMPLATE.exists():
        return _reset_state_legacy(text, next_wave)
    tpl = TEMPLATE.read_text(encoding="utf-8")
    for head in ("### BUILD", "### VERIFY", "### SHIP", "### NEXT-WAVE", "## Challenge log", "## Blocker", "## Findings"):
        m, mt = _block(text, head), _block(tpl, head)
        if m and mt:
            text = text[:m.start()] + mt.group(0) + text[m.end():]
    text = re.sub(r"(Wave\s*:\s*).+", rf"\g<1>{next_wave}", text, count=1)
    phases = roadmap_phases(next_wave) or "—            (khai khi mở wave: BUILD,VERIFY[,SHIP])"
    return re.sub(r"(Phases wave này\s*:\s*).+", lambda m: m.group(1) + phases, text, count=1)


def _reset_state_legacy(text: str, next_wave: int) -> str:
    """Dự án chưa có templates/TEMPLATE.state.md — bỏ tick + xoá dòng log như cũ."""
    def uncheck_section(t: str, header: str) -> str:
        m = re.search(rf"(### {header}.*?)(?=\n### |\n---|\Z)", t, flags=re.DOTALL)
        if not m:
            return t
        block = m.group(1).replace("- [x]", "- [ ]").replace("- [X]", "- [ ]")
        return t[:m.start()] + block + t[m.end():]

    for h in ("BUILD", "VERIFY", "SHIP", "NEXT-WAVE"):
        text = uncheck_section(text, h)
    for header in ("Challenge log", "Blocker", "Findings"):
        m = re.search(rf"(## [^\n]*{header}[^\n]*\n)(.*?)(?=\n## |\Z)", text, flags=re.DOTALL)
        if not m:
            continue
        lines, kept, seen_sep = m.group(2).splitlines(), [], False
        for ln in lines:
            s = ln.strip()
            is_row = s.startswith("|")
            is_sep = is_row and set(s) <= set("|-: ")
            if is_sep:
                seen_sep = True
                kept.append(ln)
            elif is_row and seen_sep:
                continue
            else:
                kept.append(ln)
        text = text[:m.start(2)] + "\n".join(kept) + text[m.end(2):]
    text = re.sub(r"(Wave\s*:\s*).+", rf"\g<1>{next_wave}", text, count=1)
    text = re.sub(r"(Phases wave này\s*:\s*).+", r"\g<1>—            (khai khi mở wave: BUILD,VERIFY[,SHIP])", text, count=1)
    return text


def main(argv: list[str]) -> int:
    go = "--go" in argv
    text = STATE.read_text(encoding="utf-8")
    wave = state_field(text, "Wave")
    if not wave.isdigit():
        print(f"Wave hiện tại không phải số ({wave!r}) — chưa mở wave nào? Không đóng được.")
        return 1
    n = int(wave)
    arch = ROOT / "archive" / f"wave-{n}"
    if arch.exists():
        print(f"✗ archive/wave-{n}/ ĐÃ tồn tại = cờ 'wave {n} đã đóng'. Từ chối đóng lại (tránh mất vết).")
        return 1

    print_review_report(n, text)   # in cả khi gate đỏ — wave KHÔNG ĐẠT là lúc Authority cần số liệu nhất

    # wave chỉ đóng khi gate VERIFY (+ SHIP nếu khai) xanh — trừ Authority quyết đóng dù KHÔNG ĐẠT (dòng DECISIONS)
    red = [ph for ph in ["VERIFY"] + (["SHIP"] if "SHIP" in roadmap_phases(n) else []) if not gate_ok(ph)]
    accept = next((a.split("=", 1)[1] for a in argv if a.startswith("--accept-red=")), "")
    if red:
        ok, why = accept_ok(accept) if accept else (False, "")
        if not ok:
            print(f"✗ gate {' + '.join(red)} wave {n} còn ĐỎ — từ chối đóng wave.\n"
                  f"  Authority quyết đóng dù KHÔNG ĐẠT → 1 dòng docs/DECISIONS.md loại `ý-Authority`, ghi rõ 'KHÔNG ĐẠT' + lý do,"
                  f" rồi chuyển mọi TC FAIL/BLOCKED và finding BLOCKER/MAJOR còn mở vào ROADMAP §3 (Xử = wave {n+1})"
                  f" → chạy lại với --accept-red=DEC-x" + (f"\n  ({why})" if why else ""))
            return 1
        print(f"! gate {' + '.join(red)} còn đỏ — đóng theo {accept} (Authority quyết; phần đỏ đã sang backlog wave {n+1})")

    srcs = ["STATE.md", f"tracking/wave-{n}", "docs"]   # chép HẾT docs/ — bản đã giao (mockup · bảng chính sách…) nằm nguyên
    srcs = [s for s in srcs if (ROOT / s).exists()]
    print(f"[next-wave] đóng wave {n} → mở wave {n+1}   ({'THỰC THI' if go else 'xem trước — thêm --go để chạy'})")
    print(f"  Snapshot → archive/wave-{n}/ :")
    for s in srcs:
        print(f"    · {s}")
    print(f"  Reset STATE: dựng lại gate BUILD/VERIFY/SHIP/NEXT-WAVE + 3 log từ template · Wave → {n+1}")
    print("  Bỏ tick BACKWARD-COMPAT §3 (checklist rà mỗi wave) — sổ §1 giữ nguyên")
    print("  KHÔNG đụng: docs/ sống · archive cũ · knowledge-base · DECISIONS")
    if not go:
        return 0

    arch.mkdir(parents=True)
    for s in srcs:
        src, dst = ROOT / s, arch / s
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dst) if src.is_dir() else shutil.copy2(src, dst)
    STATE.write_text(reset_state(text, n + 1), encoding="utf-8")
    if rearm_bc():
        print("  ✓ đã bỏ tick BACKWARD-COMPAT §3 — wave mới rà lại")
    print(f"\n✓ Đã snapshot + mở wave {n+1}. Bước kế (MAIN): RÀ LẠI kế hoạch wave {n+1} + stamp ngày vào ô `Rà lại` của wave {n+1} (ROADMAP §1) + `git commit` archive → /build hoặc /document top-up.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
