#!/usr/bin/env python3
"""Render QA / inspection JSON as a colored terminal report."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path
from typing import Any


RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
CYAN = "\033[36m"
WHITE = "\033[37m"

STATUS_ALIASES = {
    "ok": "pass",
    "ng": "fail",
}
KNOWN_STATUSES = {"pass", "fail", "hold", "skip"}

STATUS_STYLE = {
    "pass": (GREEN, "PASS"),
    "fail": (RED, "FAIL"),
    "hold": (YELLOW, "HOLD"),
    "skip": (DIM, "SKIP"),
}


def colorize(enabled: bool, code: str, text: str) -> str:
    if not enabled:
        return text
    return f"{code}{text}{RESET}"


def load_rows(path: Path) -> tuple[str, list[dict[str, Any]]]:
    try:
        text = path.read_text(encoding="utf-8")
        data = json.loads(text)
    except OSError as ex:
        raise SystemExit(f"cannot read file: {ex}") from ex
    except json.JSONDecodeError as ex:
        raise SystemExit(f"invalid JSON: {ex.msg} (line {ex.lineno})") from ex

    title = ""
    rows: list[dict[str, Any]]
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        title = str(data.get("title") or data.get("name") or "")
        for key in ("rows", "items", "results", "checks"):
            if isinstance(data.get(key), list):
                rows = data[key]
                break
        else:
            raise SystemExit("JSON object must contain rows/items/results/checks array")
    else:
        raise SystemExit("JSON root must be array or object")

    if not rows:
        raise SystemExit("no rows to render")

    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise SystemExit(f"row {index} must be an object")
    return title, rows


def field(row: dict[str, Any], *keys: str, default: str = "") -> str:
    for k in keys:
        if k in row and row[k] is not None:
            return str(row[k])
    return default


def normalize(row: dict[str, Any]) -> dict[str, str]:
    status = field(row, "status", "result", default="skip").strip().lower()
    status = STATUS_ALIASES.get(status, status)
    if status not in KNOWN_STATUSES:
        raise SystemExit(f"unknown status: {status!r}")
    return {
        "lot_id": field(row, "lot_id", "lot", "id", default="-"),
        "check": field(row, "check", "name", "metric", default="-"),
        "status": status,
        "value": field(row, "value", "actual", default=""),
        "limit": field(row, "limit", "spec", default=""),
        "note": field(row, "note", "message", default=""),
    }


def filter_rows(
    rows: list[dict[str, str]],
    *,
    statuses: list[str] | None = None,
    lot: str = "",
    check: str = "",
) -> list[dict[str, str]]:
    wanted = {
        STATUS_ALIASES.get(s.strip().lower(), s.strip().lower())
        for s in (statuses or [])
        if s.strip()
    }
    lot_q = lot.strip().lower()
    check_q = check.strip().lower()
    out: list[dict[str, str]] = []
    for row in rows:
        if wanted and row["status"] not in wanted:
            continue
        if lot_q and lot_q not in row["lot_id"].lower():
            continue
        if check_q and check_q not in row["check"].lower():
            continue
        out.append(row)
    return out


SORT_KEYS = {
    "lot": "lot_id",
    "check": "check",
    "status": "status",
}
STATUS_SORT_RANK = {"fail": 0, "hold": 1, "pass": 2, "skip": 3}


def sort_rows(
    rows: list[dict[str, str]],
    key: str = "lot",
    *,
    reverse: bool = False,
) -> list[dict[str, str]]:
    canonical = key.strip().lower()
    if canonical not in SORT_KEYS:
        raise SystemExit(f"unknown --sort value: {key!r} (lot, check, status)")
    field_name = SORT_KEYS[canonical]
    if field_name == "status":
        return sorted(
            rows,
            key=lambda row: STATUS_SORT_RANK.get(row["status"], 99),
            reverse=reverse,
        )
    return sorted(rows, key=lambda row: row[field_name].lower(), reverse=reverse)


def limit_rows(rows: list[dict[str, str]], limit: int | None) -> list[dict[str, str]]:
    if limit is None:
        return rows
    if limit < 0:
        raise SystemExit("limit must be non-negative")
    return rows[:limit]


def summarize_rows(rows: list[dict[str, str]]) -> dict[str, int]:
    counts = {"pass": 0, "fail": 0, "hold": 0, "skip": 0, "total": len(rows)}
    for row in rows:
        if row["status"] in counts:
            counts[row["status"]] += 1
    return counts


def json_summary_payload(
    title: str,
    source: Path,
    rows: list[dict[str, str]],
) -> dict[str, Any]:
    return {
        "title": title,
        "source": str(source),
        "counts": summarize_rows(rows),
        "rows": rows,
    }


def progress_bar(enabled: bool, ratio: float, width: int = 28) -> str:
    ratio = max(0.0, min(1.0, ratio))
    filled = int(round(width * ratio))
    bar = "#" * filled + "-" * (width - filled)
    label = f"[{bar}] {int(ratio * 100):3d}%"
    return colorize(enabled, CYAN, label)


def table(enabled: bool, rows: list[dict[str, str]]) -> None:
    headers = ("LOT", "CHECK", "STATUS", "VALUE", "LIMIT", "NOTE")
    cells = []
    for r in rows:
        style, label = STATUS_STYLE.get(r["status"], (WHITE, r["status"].upper() or "?"))
        cells.append(
            (
                r["lot_id"],
                r["check"],
                colorize(enabled, style + BOLD, f"{label:4s}"),
                r["value"],
                r["limit"],
                r["note"],
            )
        )
    plain_status = [
        STATUS_STYLE.get(r["status"], (WHITE, r["status"].upper() or "?"))[1] for r in rows
    ]
    widths = [
        max(len(headers[0]), *(len(c[0]) for c in cells)),
        max(len(headers[1]), *(len(c[1]) for c in cells)),
        max(len(headers[2]), *(len(s) for s in plain_status)),
        max(len(headers[3]), *(len(c[3]) for c in cells)),
        max(len(headers[4]), *(len(c[4]) for c in cells)),
        max(len(headers[5]), *(len(c[5]) for c in cells)),
    ]
    cols = shutil.get_terminal_size((100, 20)).columns
    fixed = sum(widths[:5]) + 2 * 5
    widths[5] = max(8, min(widths[5], max(8, cols - fixed - 2)))

    print(
        colorize(enabled, DIM, "  ".join(f"{h:<{widths[i]}}" for i, h in enumerate(headers)))
    )
    print(colorize(enabled, DIM, "  ".join("-" * widths[i] for i in range(6))))
    for r, cell in zip(rows, cells):
        style, label = STATUS_STYLE.get(r["status"], (WHITE, r["status"].upper() or "?"))
        status_col = colorize(enabled, style + BOLD, f"{label:<{widths[2]}}")
        note = cell[5][: widths[5]]
        print(
            f"{cell[0]:<{widths[0]}}  {cell[1]:<{widths[1]}}  {status_col}  "
            f"{cell[3]:<{widths[3]}}  {cell[4]:<{widths[4]}}  {note:<{widths[5]}}"
        )


def summary(enabled: bool, rows: list[dict[str, str]]) -> None:
    counts = summarize_rows(rows)
    total = counts["total"]
    print()
    print(progress_bar(enabled, counts["pass"] / total if total else 0.0))
    bits = [
        colorize(enabled, GREEN, f"pass={counts['pass']}"),
        colorize(enabled, RED, f"fail={counts['fail']}"),
        colorize(enabled, YELLOW, f"hold={counts['hold']}"),
        colorize(enabled, DIM, f"skip={counts['skip']}"),
    ]
    print("  ".join(bits))


def animate_progress(enabled: bool, steps: int = 12) -> None:
    for i in range(steps + 1):
        sys.stdout.write("\r" + progress_bar(enabled, i / steps) + " loading")
        sys.stdout.flush()
        time.sleep(0.03)
    sys.stdout.write("\r" + " " * 48 + "\r")
    sys.stdout.flush()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Colored terminal report for inspection JSON")
    p.add_argument("--file", "-f", type=Path, required=True)
    p.add_argument("--title", default="")
    p.add_argument("--no-color", action="store_true")
    p.add_argument("--no-progress", action="store_true", help="Skip intro progress animation")
    p.add_argument(
        "--status",
        action="append",
        default=[],
        help="Filter by status (repeatable). Aliases: ok->pass, ng->fail",
    )
    p.add_argument("--lot", default="", help="Case-insensitive lot substring filter")
    p.add_argument("--check", default="", help="Case-insensitive check substring filter")
    p.add_argument(
        "--sort",
        choices=sorted(SORT_KEYS),
        default=None,
        help="Sort filtered rows by lot, check, or status severity",
    )
    p.add_argument("--desc", action="store_true", help="Reverse sort order")
    p.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Keep only the first N rows after filtering and sorting",
    )
    p.add_argument("--summary-only", action="store_true", help="Print summary without the table")
    p.add_argument(
        "--json-summary",
        action="store_true",
        help="Emit machine-readable JSON summary instead of the table view",
    )
    args = p.parse_args(argv)

    if not args.file.is_file():
        raise SystemExit(f"file not found: {args.file}")

    for status in args.status:
        canonical = STATUS_ALIASES.get(status.strip().lower(), status.strip().lower())
        if canonical not in KNOWN_STATUSES:
            raise SystemExit(f"unknown --status value: {status!r}")

    enabled = not args.no_color and sys.stdout.isatty()
    file_title, raw_rows = load_rows(args.file)
    rows = [normalize(r) for r in raw_rows]
    rows = filter_rows(rows, statuses=args.status, lot=args.lot, check=args.check)
    if not rows:
        raise SystemExit("no rows matched the given filters")
    if args.sort:
        rows = sort_rows(rows, args.sort, reverse=args.desc)
    rows = limit_rows(rows, args.limit)
    if not rows:
        raise SystemExit("no rows left after applying --limit")

    title = args.title or file_title or "Inspection report"

    counts = summarize_rows(rows)
    if args.json_summary:
        print(json.dumps(json_summary_payload(title, args.file, rows), indent=2))
    else:
        if not args.no_progress:
            animate_progress(enabled)

        print(colorize(enabled, BOLD, title))
        print(colorize(enabled, DIM, f"source: {args.file}  rows: {len(rows)}"))
        print()
        if not args.summary_only:
            table(enabled, rows)
        summary(enabled, rows)

        if counts["fail"]:
            print(colorize(enabled, RED + BOLD, "\nResult: FAIL"))
        elif counts["hold"]:
            print(colorize(enabled, YELLOW + BOLD, "\nResult: HOLD"))
        else:
            print(colorize(enabled, GREEN + BOLD, "\nResult: PASS"))

    if counts["fail"]:
        return 1
    if counts["hold"]:
        return 2
    return 0


def run() -> None:
    raise SystemExit(main())


if __name__ == "__main__":
    run()
