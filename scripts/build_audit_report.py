#!/usr/bin/env python3
"""Append every answer from a citation-monitor run to a digest HTML report.

Usage:
  python3 scripts/build_audit_report.py --db data/brand.db \
      --html output/digest-2026-W49.html \
      --out output/audit-report.html
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from citation_monitor.audit_report import build_report  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--html", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--run-id", type=int, default=None)
    ap.add_argument("--title", default="Appendix — every answer")
    args = ap.parse_args()
    info = build_report(args.db, args.html, args.out, args.run_id, args.title)
    print(
        f"{info['brand']} {info['week']} run #{info['run_id']}: "
        f"{info['answers']} answers, {info['errors']} errors "
        f"({', '.join(info['engines'])}) -> {info['out']}"
    )


if __name__ == "__main__":
    main()
