#!/usr/bin/env python3
"""guard_hooks — chặn phiên làm việc ở DỰ ÁN tự sửa hook / cấu hình hook của khung.

Hook chặn mình (vd guard_agent) mà model tưởng hook sai → tự sửa hook để chạy tiếp = luật mất hiệu lực âm thầm.
Hook và `.claude/settings.json` là của KHUNG: dự án nhận bản mới bằng cách kéo khung về (git merge), không sửa tại chỗ.

PreToolUse(Write|Edit|MultiEdit): file_path dưới `scripts/hooks/` hoặc là `.claude/settings.json` → exit 2.
PreToolUse(Bash): lệnh GHI vào các đường đó (sed -i · > · >> · tee · cp · mv · rm · write_text · open(..,'w')) → exit 2.
Repo KHUNG (CLAUDE.md còn `{{PROJECT_NAME}}`) → cho qua: đó là nơi sửa hook. Fail-open khi không đọc được input.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROTECTED = re.compile(r"(^|[/\\\s\"'])(scripts[/\\]hooks[/\\][^\s\"']*|\.claude[/\\]settings(\.local)?\.json)")
WRITES = re.compile(r"\bsed\s+(-[a-zA-Z]*i|--in-place)|>>?|\btee\b|\b(cp|mv|rm|truncate)\s|write_text|open\([^)]*['\"][wa]")

try:
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

MSG = ("[guard_hooks] Hook và `.claude/settings.json` là của KHUNG — KHÔNG sửa ở repo dự án (kể cả khi hook đang chặn bạn). "
       "Hook chặn sai thì làm theo lời nhắn của hook (vd gọi lại tool đúng tham số); vẫn kẹt → ghi `STATE §Blocker` "
       "để người giữ khung sửa ở repo khung, dự án kéo bản mới về.")


def is_framework_repo() -> bool:
    try:
        return "{{PROJECT_NAME}}" in (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    except OSError:
        return False


def verdict(tool: str, tool_input: dict) -> str | None:
    if tool in ("Write", "Edit", "MultiEdit"):
        fp = str(tool_input.get("file_path", "")).replace("\\", "/")
        return MSG if PROTECTED.search(" " + fp) else None
    if tool == "Bash":
        cmd = str(tool_input.get("command", ""))
        if not PROTECTED.search(cmd):
            return None
        cleaned = re.sub(r"\d?>&\d|\d?>\s*/dev/null|\d?>\s*NUL\b", " ", cmd)   # chuyển hướng stderr/stdout vô hại
        return MSG if WRITES.search(cleaned) else None
    return None


def main() -> int:
    try:
        data = json.load(sys.stdin)
        tool, tool_input = data.get("tool_name", ""), data.get("tool_input") or {}
    except Exception:
        return 0  # fail-open
    if is_framework_repo():
        return 0
    why = verdict(tool, tool_input)
    if why:
        sys.stderr.write(why + "\n")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
