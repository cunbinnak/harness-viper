#!/usr/bin/env python3
"""guard_agent — chặn spawn agent sai luật (PROTOCOL §8).

PreToolUse(Agent): hai luật lõi trước đây chỉ là lời dặn.
  1. BUILD: MAIN tự viết hết code và test, KHÔNG giao cho agent nào (CLAUDE.md · build.md).
  2. Mọi pha: spawn phải đứng chờ kết quả. Truyền `run_in_background: true` (hoặc "true") = chạy nền = MAIN đi tiếp
     khi agent chưa xong (phá "hai điểm sửa", verify.md) → CHẶN. Không có trường này → CHO QUA: có bản Claude Code
     mà công cụ Agent không khai tham số đó (không cách nào truyền false) — chặn thì phiên kẹt cứng, phải sửa hook.
Exit 2 = chặn, stderr đưa lại cho model. Fail-open khi không đọc được input hoặc STATE.md.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

try:
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


def verdict(tool_input: dict, phase: str) -> str | None:
    """Lý do chặn, hoặc None nếu cho qua."""
    if phase == "BUILD":
        return ("Đang ở pha BUILD: MAIN tự viết hết code và test, không giao cho agent nào "
                "(agent chỉ xuất hiện ở /verify để kiểm). Cần tra cứu thì đọc trực tiếp bằng Read/Grep.")
    v = tool_input.get("run_in_background", None)
    if runs_in_background(v):
        return (f"Spawn agent phải đứng chờ kết quả — lần này nhận run_in_background={v!r}. Gọi lại tool Agent với "
                "`run_in_background: false` (công cụ có tham số đó thì luôn truyền false). KHÔNG sửa hook này.")
    return None


def runs_in_background(v: object) -> bool:
    """Chỉ True khi truyền rõ là chạy nền: boolean True, hoặc dạng chuỗi / số của nó. Không có trường (None) = cho qua."""
    if v is True:
        return True
    if isinstance(v, str):
        return v.strip().lower() in ("true", "1", "yes")
    return isinstance(v, int) and not isinstance(v, bool) and v == 1


def phase_of_state() -> str:
    try:
        text = (ROOT / "STATE.md").read_text(encoding="utf-8")
    except OSError:
        return ""
    m = re.search(r"Phase hiện tại\s*:\s*([A-Za-z-]+)", text)
    return m.group(1).upper().replace(" ", "-") if m else ""


def main() -> int:
    try:
        data = json.load(sys.stdin)
        tool_input = data.get("tool_input") or {}
    except Exception:
        return 0  # fail-open
    why = verdict(tool_input, phase_of_state())
    if why:
        sys.stderr.write(f"[guard_agent] {why}\n")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
