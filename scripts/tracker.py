"""Update task statuses in docs/TASK_TRACKER.md and recount the summary.

    python scripts/tracker.py set T-001 VERIFIED --test "18 passed (pytest)" --note "..."
    python scripts/tracker.py summary
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

DOC = Path(__file__).resolve().parent.parent / "docs" / "TASK_TRACKER.md"
STATUSES = ["BACKLOG", "READY", "IN PROGRESS", "CODE COMPLETE", "TESTING", "VERIFIED", "DONE",
            "BLOCKED", "NEEDS REVIEW", "REJECTED"]


def set_status(text: str, task: str, status: str, test: str | None, note: str | None) -> str:
    if status not in STATUSES:
        raise SystemExit(f"unknown status {status}")
    # overview table row: | T-001 | title | epic | prio | deps | STATUS |
    text, n = re.subn(rf"^(\| {task} \|(?:[^|\n]*\|){{4}}) [^|\n]* \|$", lambda m: f"{m.group(1)} {status} |", text, flags=re.M)
    if not n:
        raise SystemExit(f"{task} not found in overview table")
    sec = re.search(rf"^### {task} ·.*?(?=^### |\Z)", text, flags=re.M | re.S)
    block = sec.group(0)
    block = re.sub(r"^- \*\*Status:\*\* .*$", lambda m: f"- **Status:** {status}", block, flags=re.M)
    if test:
        block = re.sub(r"^- \*\*Test status:\*\* .*$", lambda m: f"- **Test status:** {test}", block, flags=re.M)
    if note:
        block = re.sub(r"^- \*\*Approach / notes:\*\* .*$", lambda m: f"- **Approach / notes:** {note}", block, flags=re.M)
    return text[: sec.start()] + block + text[sec.end():]


def recount(text: str) -> str:
    rows = re.findall(r"^\| T-\d+ \|(?:[^|\n]*\|){4} ([^|\n]*) \|$", text, flags=re.M)
    counts = {s: 0 for s in STATUSES}
    for r in rows:
        counts[r.strip()] = counts.get(r.strip(), 0) + 1
    for s in STATUSES:
        text, n = re.subn(rf"^\| {s} \| \d+ \|$", lambda m, s=s: f"| {s} | {counts[s]} |", text, flags=re.M)
        if not n and counts[s]:
            text = text.replace("| BLOCKED |", f"| {s} | {counts[s]} |\n| BLOCKED |", 1)
    return text


def main() -> None:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("set")
    s.add_argument("task")
    s.add_argument("status")
    s.add_argument("--test")
    s.add_argument("--note")
    sub.add_parser("summary")
    a = p.parse_args()
    text = DOC.read_text(encoding="utf-8")
    if a.cmd == "set":
        text = set_status(text, a.task, a.status, a.test, a.note)
    text = recount(text)
    DOC.write_text(text, encoding="utf-8")
    rows = re.findall(r"^\| (T-\d+) \|(?:[^|\n]*\|){4} ([^|\n]*) \|$", text, flags=re.M)
    done = sum(r[1] in ("VERIFIED", "DONE") for r in rows)
    print(f"{done} of {len(rows)} tasks VERIFIED or DONE ({done * 100 // len(rows)}%)")


if __name__ == "__main__":
    main()
