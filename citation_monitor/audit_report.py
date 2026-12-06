"""One-time audit reports: append every raw answer to a digest HTML file.

The weekly digest quotes only the competitor snippets. A paid one-time audit
promises the exact answers, labelled by engine — this module appends an
appendix with every prompt/engine answer from the run, plus any competitor
mentions and errors, so the delivered report matches that claim.
"""
from __future__ import annotations

import html
import json
import sqlite3
from pathlib import Path


def esc(s) -> str:
    return html.escape(str(s), quote=True)


APPENDIX_CSS = """
.answer { background:#fff; border:1px solid var(--line); border-radius:10px;
          margin:10px 0; padding:10px 14px; }
.answer summary { cursor:pointer; font-weight:600; }
.answer summary::marker { color: var(--accent); }
.ablock { margin-top:10px; border-top:1px solid var(--line); padding-top:8px; }
.alabel { font-size:11px; text-transform:uppercase; letter-spacing:.06em;
          color:var(--muted); margin-bottom:4px; }
.atext { white-space:pre-wrap; font-size:13.5px; line-height:1.5; }
.acite { color:var(--good); font-size:12px; font-weight:600; margin-left:6px; }
.aerr { color:var(--bad); font-size:13px; }
"""


def fetch_run(db_path: str | Path, run_id: int | None = None):
    """Return (run_row, answer_rows) for a run, newest by default."""
    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    try:
        if run_id is None:
            run = con.execute(
                "select id, brand, week, created_at from runs order by id desc limit 1"
            ).fetchone()
        else:
            run = con.execute(
                "select id, brand, week, created_at from runs where id=?", (run_id,)
            ).fetchone()
        if run is None:
            raise SystemExit(f"no run found in {db_path}")
        rows = con.execute(
            """select engine, model, prompt_id, prompt_text, raw_text, error,
                      brand_mentioned, competitors
               from results where run_id=? order by prompt_id, engine""",
            (run["id"],),
        ).fetchall()
    finally:
        con.close()
    return run, rows


def _competitor_names(raw: str) -> list[str]:
    try:
        data = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    return [d.get("name") for d in data if isinstance(d, dict) and d.get("name")]


def build_appendix(rows) -> str:
    """Render every answer, grouped by prompt, as collapsible blocks."""
    groups: list[tuple[str, str, list]] = []
    index: dict[tuple[str, str], int] = {}
    for row in rows:
        key = (row["prompt_id"], row["prompt_text"])
        if key not in index:
            index[key] = len(groups)
            groups.append((row["prompt_id"], row["prompt_text"], []))
        groups[index[key]][2].append(row)

    blocks = []
    for n, (_pid, prompt_text, answers) in enumerate(groups, 1):
        inner = []
        for row in answers:
            label = f"{esc(row['engine'])} · {esc(row['model'])}"
            if row["brand_mentioned"]:
                label += '<span class="acite">brand named</span>'
            comps = _competitor_names(row["competitors"])
            comp_line = ""
            if comps:
                comp_line = (
                    '<div class="alabel">Competitors named: '
                    + esc(", ".join(comps))
                    + "</div>"
                )
            body = (
                f'<div class="aerr">Error: {esc(row["error"])}</div>'
                if row["error"]
                else f'<div class="atext">{esc(row["raw_text"])}</div>'
            )
            inner.append(
                f'<div class="ablock"><div class="alabel">{label}</div>'
                f"{comp_line}{body}</div>"
            )
        blocks.append(
            f'<details class="answer"><summary>{n}. {esc(prompt_text)}</summary>'
            + "".join(inner)
            + "</details>"
        )
    return "\n".join(blocks)


def build_report(
    db_path: str | Path,
    html_path: str | Path,
    out_path: str | Path | None = None,
    run_id: int | None = None,
    title: str = "Appendix — every answer",
) -> dict:
    """Inject the appendix into an existing digest HTML and write the result."""
    run, rows = fetch_run(db_path, run_id=run_id)
    appendix = build_appendix(rows)
    errors = sum(1 for r in rows if r["error"])
    engines = sorted({r["engine"] for r in rows})

    doc = Path(html_path).read_text(encoding="utf-8")
    if "</head>" not in doc or "<footer>" not in doc:
        raise SystemExit(f"{html_path} is not a digest HTML (missing head/footer)")
    if APPENDIX_CSS.strip() not in doc:
        doc = doc.replace("</head>", f"<style>{APPENDIX_CSS}</style>\n</head>", 1)

    intro = (
        f'<h2>{esc(title)}</h2>\n'
        f'<p class="hint">{len(rows)} answers · {len(engines)} engine(s): '
        f'{esc(", ".join(engines))} · {errors} failed. '
        "Every answer is shown verbatim and labelled by engine and model.</p>\n"
    )
    doc = doc.replace("<footer>", intro + appendix + "\n\n  <footer>", 1)

    out = Path(out_path) if out_path else Path(html_path)
    out.write_text(doc, encoding="utf-8")
    return {
        "brand": run["brand"],
        "week": run["week"],
        "run_id": run["id"],
        "answers": len(rows),
        "errors": errors,
        "engines": engines,
        "out": str(out),
    }
