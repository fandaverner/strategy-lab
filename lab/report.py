"""HTML dashboard: co se dnes testovalo, které brány prošly a proč."""
from __future__ import annotations

import html
import json
from datetime import datetime

import numpy as np

W = 560  # šířka grafů v px (viewBox)


def _esc(x) -> str:
    return html.escape(str(x))


def _div_color(pf: float | None) -> str:
    """Divergentní škála kolem PF = 1: červená (ztráta) – šedá – modrá (zisk)."""
    if pf is None:
        return "var(--surface-2)"
    blues = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
    reds = ["#fbd5d5", "#f6aeae", "#f08788", "#ec4647", "#d13a3b", "#a92e2f", "#7f2324"]
    d = pf - 1.0
    if abs(d) < 0.02:
        return "var(--mid)"
    steps = [0.03, 0.06, 0.1, 0.15, 0.25, 0.4]
    idx = sum(abs(d) > s for s in steps)
    return blues[idx] if d > 0 else reds[idx]


def heatmap_svg(grid: dict, chosen: dict, best: dict) -> str:
    xs, ys, pf = grid["x"], grid["y"], grid["pf"]
    pad_l, pad_b, pad_t = 44, 34, 8
    cw = (W - pad_l - 8) / len(xs)
    ch = min(22.0, 300 / len(ys))
    H = pad_t + ch * len(ys) + pad_b
    out = [f'<svg viewBox="0 0 {W} {H:.0f}" class="chart" role="img" '
           f'aria-label="Heatmapa profit factoru podle parametrů">']
    for i, y in enumerate(ys):
        ry = pad_t + (len(ys) - 1 - i) * ch
        for j, x in enumerate(xs):
            v = pf[i][j]
            rx = pad_l + j * cw
            tip = (f"{grid['x_name']}={x}, {grid['y_name']}={y}: PF "
                   f"{'–' if v is None else f'{v:.3f}'}")
            out.append(f'<rect x="{rx+1:.1f}" y="{ry+1:.1f}" width="{cw-2:.1f}" height="{ch-2:.1f}" '
                       f'rx="2" fill="{_div_color(v)}" data-tip="{_esc(tip)}"/>')
    # značky: vybraný střed plató (kroužek), nejlepší bod (×)
    def cell_center(p):
        j = xs.index(p[grid["x_name"]]); i = ys.index(p[grid["y_name"]])
        return pad_l + j * cw + cw / 2, pad_t + (len(ys) - 1 - i) * ch + ch / 2
    cx, cy = cell_center(chosen)
    out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{min(cw,ch)/2-1:.1f}" fill="none" '
               f'stroke="var(--text-primary)" stroke-width="2"/>')
    bx, by = cell_center(best)
    out.append(f'<text x="{bx:.1f}" y="{by+4:.1f}" text-anchor="middle" class="mark">×</text>')
    for j, x in enumerate(xs):
        if j % max(1, len(xs) // 8) == 0:
            out.append(f'<text x="{pad_l+j*cw+cw/2:.1f}" y="{H-pad_b+14:.0f}" class="tick" '
                       f'text-anchor="middle">{x}</text>')
    for i, y in enumerate(ys):
        if i % max(1, len(ys) // 8) == 0:
            out.append(f'<text x="{pad_l-6}" y="{pad_t+(len(ys)-1-i)*ch+ch/2+4:.1f}" class="tick" '
                       f'text-anchor="end">{y}</text>')
    out.append(f'<text x="{pad_l+(W-pad_l)/2:.0f}" y="{H-4:.0f}" class="axis" text-anchor="middle">'
               f'{_esc(grid["x_name"])}</text>')
    out.append(f'<text x="10" y="{pad_t+ch*len(ys)/2:.0f}" class="axis" text-anchor="middle" '
               f'transform="rotate(-90 10 {pad_t+ch*len(ys)/2:.0f})">{_esc(grid["y_name"])}</text>')
    out.append("</svg>")
    return "".join(out)


def histogram_svg(perm: list[float], real: float,
                  xlabel: str = "nejlepší profit factor po optimalizaci") -> str:
    perm = np.array(perm)
    lo = min(perm.min(), real) * 0.98
    hi = max(perm.max(), real) * 1.02
    bins = 40
    counts, edges = np.histogram(perm, bins=bins, range=(lo, hi))
    pad_l, pad_b, pad_t, H = 40, 34, 18, 200
    pw, ph = W - pad_l - 10, H - pad_t - pad_b
    bw = pw / bins
    cmax = max(counts.max(), 1)
    sx = lambda v: pad_l + (v - lo) / (hi - lo) * pw
    out = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" '
           f'aria-label="Histogram nejlepšího PF na permutovaných datech">']
    for t in (0.5, 1.0):
        gy = pad_t + ph - t * ph
        out.append(f'<line x1="{pad_l}" x2="{W-10}" y1="{gy:.1f}" y2="{gy:.1f}" class="grid"/>')
        out.append(f'<text x="{pad_l-6}" y="{gy+4:.1f}" class="tick" text-anchor="end">'
                   f'{int(round(cmax*t))}</text>')
    for k, c in enumerate(counts):
        if c == 0:
            continue
        h = c / cmax * ph
        x = pad_l + k * bw
        tip = f"PF {edges[k]:.3f}–{edges[k+1]:.3f}: {c} permutací"
        out.append(f'<path d="M{x+1:.1f},{pad_t+ph:.1f} V{pad_t+ph-h+2:.1f} q0,-2 2,-2 '
                   f'H{x+bw-3:.1f} q2,0 2,2 V{pad_t+ph:.1f} Z" class="bar" data-tip="{_esc(tip)}"/>')
    out.append(f'<line x1="{pad_l}" x2="{W-10}" y1="{pad_t+ph}" y2="{pad_t+ph}" class="baseline"/>')
    rx = sx(real)
    out.append(f'<line x1="{rx:.1f}" x2="{rx:.1f}" y1="{pad_t-6}" y2="{pad_t+ph}" class="real"/>')
    anchor = "end" if rx > W * 0.7 else "start"
    off = -6 if anchor == "end" else 6
    out.append(f'<text x="{rx+off:.1f}" y="{pad_t+4}" class="label" text-anchor="{anchor}">'
               f'skutečná data: PF {real:.3f}</text>')
    for v in np.linspace(lo, hi, 6):
        out.append(f'<text x="{sx(v):.1f}" y="{H-pad_b+14}" class="tick" text-anchor="middle">{v:.2f}</text>')
    out.append(f'<text x="{pad_l+pw/2:.0f}" y="{H-4}" class="axis" text-anchor="middle">'
               f'{_esc(xlabel)}</text>')
    out.append("</svg>")
    return "".join(out)


def _fmt_x(x: float) -> str:
    return f"{x:,.0f}".replace(",", " ") if x >= 10 else f"{x:.2g}"


def equity_svg(times: list[str], equity: list[float]) -> str:
    eq = np.log10(np.array(equity))
    n = len(eq)
    step = max(1, n // 400)
    idx = list(range(0, n, step)) + [n - 1]
    pad_l, pad_b, pad_t, H = 52, 26, 10, 180
    pw, ph = W - pad_l - 10, H - pad_t - pad_b
    lo, hi = min(eq.min(), 0), max(eq.max(), 0)
    if hi - lo < 1e-9:
        hi = lo + 1
    sx = lambda i: pad_l + i / (n - 1) * pw
    sy = lambda v: pad_t + ph - (v - lo) / (hi - lo) * ph
    pts = " ".join(f"{sx(i):.1f},{sy(eq[i]):.1f}" for i in idx)
    out = [f'<svg viewBox="0 0 {W} {H}" class="chart eq" role="img" aria-label="Equity křivka" '
           f'data-n="{n}">']
    for v in np.linspace(lo, hi, 4):
        out.append(f'<line x1="{pad_l}" x2="{W-10}" y1="{sy(v):.1f}" y2="{sy(v):.1f}" class="grid"/>')
        out.append(f'<text x="{pad_l-6}" y="{sy(v)+4:.1f}" class="tick" text-anchor="end">'
                   f'{_fmt_x(10**v)}×</text>')
    out.append(f'<line x1="{pad_l}" x2="{W-10}" y1="{sy(0):.1f}" y2="{sy(0):.1f}" class="baseline"/>')
    out.append(f'<polyline points="{pts}" class="line"/>')
    for k, anc in ((0, "start"), (n // 2, "middle"), (n - 1, "end")):
        out.append(f'<text x="{sx(k):.1f}" y="{H-8}" class="tick" text-anchor="{anc}">'
                   f'{_esc(times[k][:10])}</text>')
    # data pro hover (řídké vzorkování)
    hov = [[round(sx(i), 1), round(sy(eq[i]), 1), times[i][:10], round(equity[i], 3)] for i in idx]
    out.append(f'<g class="hover" data-points=\'{json.dumps(hov)}\'></g></svg>')
    return "".join(out)


CSS = """
.viz-root{color-scheme:light;--surface-1:#fff;--surface-2:#f6f6f6;--border:#e2e2e2;--mid:#efefef;
--text-primary:#191919;--text-secondary:#666;--series-1:#257de0;--good:#0aac23;--good-text:#006c10;
--critical:#dc3c3d;--grid:#ececec}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;
--surface-1:#191919;--surface-2:#222;--border:#333;--mid:#383838;--text-primary:#efefef;--text-secondary:#9c9c9c;
--series-1:#338ced;--good:#0aac23;--good-text:#3fcf55;--critical:#eb6263;--grid:#2a2a2a}}
:root[data-theme="dark"] .viz-root{color-scheme:dark;--surface-1:#191919;--surface-2:#222;--border:#333;--mid:#383838;
--text-primary:#efefef;--text-secondary:#9c9c9c;--series-1:#338ced;--good:#0aac23;--good-text:#3fcf55;--critical:#eb6263;--grid:#2a2a2a}
*{box-sizing:border-box}body{margin:0}
.viz-root{background:var(--surface-1);color:var(--text-primary);font:14px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;
min-height:100vh;padding:28px 20px 60px}
.wrap{max-width:1180px;margin:0 auto}
h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:0}h3{font-size:13px;margin:16px 0 6px;color:var(--text-secondary);
font-weight:600;text-transform:uppercase;letter-spacing:.04em}
.sub{color:var(--text-secondary);margin:0 0 20px}
.warn{border:1px solid var(--border);border-left:4px solid #fbb315;padding:10px 14px;border-radius:6px;margin:0 0 20px;background:var(--surface-2)}
.summary{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:24px}
.tile{border:1px solid var(--border);border-radius:8px;padding:12px 16px;min-width:150px}
.tile .v{font-size:26px;font-weight:650}.tile .k{color:var(--text-secondary);font-size:12px}
.card{border:1px solid var(--border);border-radius:10px;padding:18px 20px;margin-bottom:22px}
.head{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap}
.edge{color:var(--text-secondary);margin:4px 0 10px}
.verdict{font-weight:650;padding:3px 10px;border-radius:99px;border:1.5px solid}
.verdict.ok{color:var(--good-text);border-color:var(--good)}.verdict.no{color:var(--critical);border-color:var(--critical)}
.gates{display:grid;gap:6px;margin:10px 0}
.gate{display:grid;grid-template-columns:22px 230px 1fr;gap:8px;align-items:start}
.gate .ic{font-weight:700}.gate .ic.ok{color:var(--good)}.gate .ic.no{color:var(--critical)}.gate .ic.na{color:var(--text-secondary)}
.gate .nm{font-weight:600}.gate .tx{color:var(--text-secondary)}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:18px}@media(max-width:900px){.grid2{grid-template-columns:1fr}}
.chart{width:100%;height:auto;display:block}
.chart .tick{font-size:10.5px;fill:var(--text-secondary)}.chart .axis{font-size:11px;fill:var(--text-secondary)}
.chart .label{font-size:11.5px;fill:var(--text-primary);font-weight:600}.chart .mark{font-size:14px;fill:var(--text-primary);font-weight:700}
.chart .grid{stroke:var(--grid);stroke-width:1}.chart .baseline{stroke:var(--text-secondary);stroke-width:1}
.chart .bar{fill:var(--series-1)}.chart .bar:hover,.chart rect[data-tip]:hover{opacity:.8}
.chart .real{stroke:var(--text-primary);stroke-width:2;stroke-dasharray:4 3}
.chart .line{fill:none;stroke:var(--series-1);stroke-width:2;stroke-linejoin:round}
.legend{display:flex;gap:10px;align-items:center;font-size:12px;color:var(--text-secondary);margin-top:4px;flex-wrap:wrap}
.sw{display:inline-block;width:14px;height:10px;border-radius:2px;vertical-align:middle;margin-right:3px}
table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:5px 8px;border-bottom:1px solid var(--border);text-align:left}
th{color:var(--text-secondary);font-weight:600}td.n{text-align:right;font-variant-numeric:tabular-nums}
#tip{position:fixed;pointer-events:none;background:var(--text-primary);color:var(--surface-1);padding:5px 8px;border-radius:5px;
font-size:12px;display:none;z-index:9;white-space:nowrap}
.foot{color:var(--text-secondary);font-size:12px;margin-top:30px}
"""

JS = """
const tip=document.getElementById('tip');
function show(e,t){tip.textContent=t;tip.style.display='block';tip.style.left=(e.clientX+12)+'px';tip.style.top=(e.clientY+12)+'px'}
document.querySelectorAll('[data-tip]').forEach(el=>{el.addEventListener('mousemove',e=>show(e,el.dataset.tip));
el.addEventListener('mouseleave',()=>tip.style.display='none')});
document.querySelectorAll('svg.eq').forEach(svg=>{const g=svg.querySelector('.hover');const pts=JSON.parse(g.dataset.points);
const ns='http://www.w3.org/2000/svg';const vl=document.createElementNS(ns,'line');vl.setAttribute('class','grid');
vl.setAttribute('stroke','currentColor');const dot=document.createElementNS(ns,'circle');dot.setAttribute('r','4');
dot.setAttribute('fill','var(--series-1)');dot.setAttribute('stroke','var(--surface-1)');dot.setAttribute('stroke-width','2');
g.append(vl,dot);g.style.display='none';
svg.addEventListener('mousemove',e=>{const r=svg.getBoundingClientRect();const x=(e.clientX-r.left)/r.width*svg.viewBox.baseVal.width;
let b=pts[0];for(const p of pts){if(Math.abs(p[0]-x)<Math.abs(b[0]-x))b=p}
g.style.display='';vl.setAttribute('x1',b[0]);vl.setAttribute('x2',b[0]);vl.setAttribute('y1',10);vl.setAttribute('y2',154);
dot.setAttribute('cx',b[0]);dot.setAttribute('cy',b[1]);show(e,b[2]+': '+b[3]+'× kapitálu')});
svg.addEventListener('mouseleave',()=>{g.style.display='none';tip.style.display='none'})});
"""


def _gate_row(label: str, g: dict | None) -> str:
    if g is None:
        return (f'<div class="gate"><span class="ic na">–</span><span class="nm">{label}</span>'
                f'<span class="tx">Neběželo (předchozí brána neprošla nebo ještě není hotové).</span></div>')
    ok = g["passed"]
    return (f'<div class="gate"><span class="ic {"ok" if ok else "no"}">{"✓" if ok else "✗"}</span>'
            f'<span class="nm">{label} – {"prošla" if ok else "neprošla"}</span>'
            f'<span class="tx">{_esc(g["reason"])}</span></div>')


def _wf_section(r: dict, g3: dict | None, g4: dict | None) -> str:
    if not g3:
        return ""
    d = g3["details"]
    m = d["metrics"]
    steps = d["steps"]
    rows = "".join(
        f"<tr><td>{_esc(st['from'])}</td><td>{_esc(', '.join(f'{k}={v}' for k, v in st['params'].items()))}"
        f"</td><td class='n'>{st['train_pf']:.3f}</td></tr>" for st in steps[-8:])
    hist = ""
    if g4:
        hist = (f"<div><h3>Brána 4 · permutace chráněného období</h3>"
                f"{histogram_svg(g4['details']['perm_pf'], g4['details']['real_best_pf'], 'profit factor walk-forwardu')}"
                f"<div class='legend'><span><span class='sw' style='background:var(--series-1)'></span>"
                f"walk-forward na {g4['details']['n_perm']} zamíchaných verzích</span>"
                f"<span>┆ skutečná data</span></div></div>")
    else:
        hist = (f"<div><h3>Brána 3 · posledních {min(8, len(steps))} re-optimalizací</h3>"
                f"<table><tr><th>Od</th><th>Parametry</th><th>PF tréninku</th></tr>{rows}</table></div>")
    fund = "–" if m.get("funding_pct_of_capital") is None else f"{m['funding_pct_of_capital']:.1f} %"
    return f"""
 <div class="grid2" style="margin-top:8px">
  <div><h3>Brána 3 · walk-forward (mimo vzorek, od {_esc(d['oos_from'])})</h3>
   {equity_svg(r['wf_time'], r['wf_equity'])}
   <p class="edge" style="font-size:12px">PF {d['oos_pf']:.3f} · výnos {m['total_return_pct']:.1f} % ·
   DD {m['max_drawdown_pct']:.1f} % · Sharpe {m['sharpe']:.2f} · {m['closed_trades']} obchodů · funding {fund}</p></div>
  {hist}
 </div>"""


def render(run: dict) -> str:
    items = run["results"]
    survivors = [r for r in items if r["verdict"] == "pass"]
    g2ok = [r for r in items if r.get("gate2") and r["gate2"]["passed"]]
    cards = []
    for r in items:
        g1, g2 = r.get("gate1"), r.get("gate2")
        d1 = g1["details"]
        m = d1["metrics"]
        ok = r["verdict"] == "pass"
        verdict = "Prošla všemi 4 branami → paper trading" if ok else "Vyřazena"
        g3, g4 = r.get("gate3"), r.get("gate4")
        chosen_txt = ", ".join(f"{k}={v}" for k, v in d1["chosen_params"].items())
        best_txt = ", ".join(f"{k}={v}" for k, v in d1["best_params"].items())
        rows = "".join(f"<tr><td>{_esc(k)}</td><td class='n'>{_esc(v)}</td></tr>" for k, v in [
            ("Celkový výnos", f"{m['total_return_pct']:,.1f} %".replace(",", " ")),
            ("Max. drawdown", f"{m['max_drawdown_pct']:.1f} %"),
            ("Profit factor (po barech)", f"{m['profit_factor']:.3f}"),
            ("Sharpe (anualizovaný)", f"{m['sharpe']:.2f}"),
            ("Uzavřené obchody", m["closed_trades"]),
            ("Win rate", f"{m['win_rate_pct']:.1f} %"),
            ("Poplatky + slippage", f"{m['fees_pct_of_capital']:.1f} % kapitálu"),
            ("Funding (+ zaplaceno / − přijato)",
             "nemodelováno" if m.get("funding_pct_of_capital") is None
             else f"{m['funding_pct_of_capital']:.1f} % kapitálu"),
        ])
        hist = ""
        if g2:
            hist = (f"<div><h3>Brána 2 · permutační test</h3>"
                    f"{histogram_svg(g2['details']['perm_pf'], g2['details']['real_best_pf'])}"
                    f"<div class='legend'><span><span class='sw' style='background:var(--series-1)'></span>"
                    f"nejlepší PF na {g2['details']['n_perm']} zamíchaných řadách</span>"
                    f"<span>┆ skutečná data</span></div></div>")
        cards.append(f"""
<section class="card">
 <div class="head"><h2>{_esc(r['strategy'])} · {_esc(r['symbol'])} {_esc(r['interval'])}</h2>
  <span class="verdict {'ok' if ok else 'no'}">{'✓' if ok else '✗'} {verdict}</span></div>
 <p class="edge"><b>Výhoda:</b> {_esc(r['edge'])}<br>
 <span style="font-size:12px">Vývojové okno (brány 1–2): {_esc(r.get('dev_window', '–'))} ·
 chráněné období (brány 3–4): {_esc(r.get('oos_window', '–'))}</span></p>
 <div class="gates">{_gate_row('Brána 1 · in-sample', g1)}{_gate_row('Brána 2 · permutace', g2)}
 {_gate_row('Brána 3 · walk-forward', r.get('gate3'))}{_gate_row('Brána 4 · WF permutace', r.get('gate4'))}</div>
 <div class="grid2">
  <div><h3>Brána 1 · sweep parametrů (profit factor)</h3>{heatmap_svg(d1['grid'], d1['chosen_params'], d1['best_params'])}
   <div class="legend"><span><span class="sw" style="background:#ec4647"></span>PF &lt; 1 ztráta</span>
   <span><span class="sw" style="background:var(--mid);outline:1px solid var(--border)"></span>≈ 1</span>
   <span><span class="sw" style="background:#257de0"></span>PF &gt; 1 zisk</span>
   <span>○ zvolený střed plató ({_esc(chosen_txt)})</span><span>× nejlepší bod ({_esc(best_txt)})</span></div></div>
  {hist}
 </div>
{_wf_section(r, g3, g4)}
 <div class="grid2" style="margin-top:8px">
  <div><h3>Equity (střed plató, log škála, vývojové okno)</h3>{equity_svg(r['equity_time'], r['equity'])}</div>
  <div><h3>Metriky (střed plató, vývojové okno)</h3><table>{rows}</table></div>
 </div>
</section>""")

    warn = ""
    if run.get("errors"):
        warn += ('<div class="warn"><b>Některé testy neproběhly:</b><br>'
                 + "<br>".join(_esc(e) for e in run["errors"]) + "</div>")
    if run.get("synthetic"):
        warn += ('<div class="warn"><b>Ukázka na syntetických datech.</b> Toto není trh – řady jsou '
                'vygenerované, aby se ověřilo, že brány fungují: na čisté náhodě nemá nic projít, '
                'na řadě s uměle vloženým trendem ano.</div>')
    return f"""<!DOCTYPE html><html lang="cs"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Strategy Lab – {_esc(run['date'][:10])}</title>
<style>{CSS}</style></head><body><div class="viz-root"><div class="wrap">
<h1>Strategy Lab · noční běh</h1>
<p class="sub">{_esc(run['date'])} · okno {_esc(run['window'])} · náklady {run['costs']['fee']*100:.3f} % poplatek +
{run['costs']['slippage']*100:.3f} % slippage za stranu · {run['n_perm']} permutací</p>
{warn}
<div class="summary">
 <div class="tile"><div class="v">{len(items)}</div><div class="k">testovaných nápadů</div></div>
 <div class="tile"><div class="v">{len(g2ok)}</div><div class="k">prošlo branami 1–2</div></div>
 <div class="tile"><div class="v">{len(survivors)}</div><div class="k">prošlo všemi 4 branami</div></div>
</div>
{''.join(cards)}
<p class="foot">Výnos měřen po barech: pozice × ln(close<sub>t+1</sub>/close<sub>t</sub>) − poplatky − funding, bez pákového efektu.
p-hodnota = (1 + počet permutací ≥ skutečnost) / (1 + N). Brány 1–2 vidí jen vývojové okno; chráněné období
používá až walk-forward (re-optimalizace každých 30 dní na posledních 4 letech). Backtest není záruka budoucích výsledků; nejde o finanční poradenství.</p>
</div></div><div id="tip"></div><script>{JS}</script></body></html>"""
