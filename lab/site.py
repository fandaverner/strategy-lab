"""Sestaví statický web pro GitHub Pages do složky site/.

site/index.html     – poslední dashboard (+ odkaz na archiv)
site/archiv.html    – seznam starších běhů
site/runs/*.html    – posledních KEEP dashboardů
site/log.jsonl      – celý deník testů
Starší dashboardy v results/ nad limit KEEP se mažou, aby repozitář nebobtnal.
"""
from __future__ import annotations

import html
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
SITE = ROOT / "site"
KEEP = 30

NAV = ('<p style="margin:0 0 14px;font-size:13px"><a href="archiv.html">Archiv běhů</a> · '
       '<a href="log.jsonl">Deník testů (JSONL)</a></p>')


def build() -> str:
    runs = sorted(RESULTS.glob("dashboard_*.html"), reverse=True)
    for old in runs[KEEP:]:
        old.unlink()
    runs = runs[:KEEP]
    if SITE.exists():
        shutil.rmtree(SITE)
    (SITE / "runs").mkdir(parents=True)
    for r in runs:
        shutil.copy2(r, SITE / "runs" / r.name)
    if runs:
        latest = runs[0].read_text(encoding="utf-8")
        latest = latest.replace("</h1>", "</h1>" + NAV, 1)
    else:
        latest = "<!DOCTYPE html><meta charset='utf-8'><p>Zatím žádný běh.</p>"
    (SITE / "index.html").write_text(latest, encoding="utf-8")
    if (RESULTS / "log.jsonl").exists():
        shutil.copy2(RESULTS / "log.jsonl", SITE / "log.jsonl")
    items = "".join(
        f'<li><a href="runs/{html.escape(r.name)}">{html.escape(_label(r.name))}</a></li>' for r in runs)
    (SITE / "archiv.html").write_text(
        "<!DOCTYPE html><html lang='cs'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'><title>Archiv – Strategy Lab</title>"
        "<style>body{font:15px/1.6 system-ui,sans-serif;max-width:640px;margin:40px auto;padding:0 20px}"
        "@media(prefers-color-scheme:dark){body{background:#191919;color:#efefef}a{color:#6aabf1}}</style></head>"
        f"<body><h1>Archiv běhů</h1><p><a href='index.html'>← poslední běh</a></p><ul>{items}</ul></body></html>",
        encoding="utf-8")
    (SITE / ".nojekyll").write_text("")
    return str(SITE)


def _label(name: str) -> str:
    s = name.removeprefix("dashboard_").removesuffix(".html")  # 20261202_2100
    return f"{s[6:8]}. {s[4:6]}. {s[:4]} {s[9:11]}:{s[11:13]}" if len(s) >= 13 else s
