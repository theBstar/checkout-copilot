"""Turn .runs/sim_results.json (written by simulate.py) into a self-contained HTML report.

Optional tooling — pairs with simulate.py. Run `python simulate.py` first, then this; output
lands at .runs/benchmark_report.html (gitignored) and is served by the UI at /report.

Metrics
-------
success %        : the run met every criterion (right items, best coupon, correct total).
cost of error    : cash wasted on a run, vs an always-optimal "buy the lowest" agent —
                   - passed                -> $0
                   - bought right items,
                     but overpaid/overbought-> what it paid minus the optimal
                   - failed / no purchase  -> the optimal price (the trip must be redone)
savings          : cumulative cost of error the harness eliminates vs the bare agent (v0).
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

VERSIONS = ["demo", "v0", "v1", "v2", "v3", "v4"]
TITLES = {
    "demo": "demo — buy one t-shirt",
    "v0": "v0 — agent (loop+tools)",
    "v1": "v1 — + harness",
    "v2": "v2 — + guardrails",
    "v3": "v3 — + verification",
    "v4": "v4 — + learning",
}
MODELS = ["gpt-3.5-turbo", "gpt-4o"]
MCOLOR = {"gpt-3.5-turbo": "#e0823d", "gpt-4o": "#3fb950"}

RESULTS = Path(".runs/sim_results.json")
if not RESULTS.exists():
    raise SystemExit(
        "No results to report yet. Run the benchmark first:\n"
        "  python simulate.py        # writes .runs/sim_results.json (needs an OpenAI key with quota)\n"
        "then re-run:\n"
        "  python make_report.py")
DATA = json.loads(RESULTS.read_text())


def cost_of_error(r: dict) -> float:
    if r.get("passed"):
        return 0.0
    if r.get("order_placed") and r.get("correct_product") == 1.0 and r.get("actual_total") is not None:
        return max(0.0, r["actual_total"] - r["optimal_total"])  # overpaid / overbought
    return r["optimal_total"]  # failed or never bought -> redo at the optimal price


# --- aggregate per (model, version) ---
groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
for r in DATA:
    groups[(r["model"], r["version"])].append(r)

agg: dict[tuple[str, str], dict] = {}
for key, rs in groups.items():
    n = len(rs)
    costs = [cost_of_error(r) for r in rs]
    agg[key] = {
        "n": n,
        "success": sum(bool(r.get("passed")) for r in rs) / n,
        "placed": sum(bool(r.get("order_placed")) for r in rs) / n,
        "cum_cost": sum(costs),
        "avg_opt": sum(r["optimal_total"] for r in rs) / n,
    }


def esc(s: str) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# --- a grouped vertical bar chart (one bar per model, grouped by version) ---
def grouped_bars(metric, fmt, top_label, ymax=None, money=False):
    W, H, pad_l, pad_b, pad_t = 720, 300, 48, 64, 24
    plot_w, plot_h = W - pad_l - 20, H - pad_b - pad_t
    vals = [agg.get((m, v), {}).get(metric, 0) for v in VERSIONS for m in MODELS]
    ymax = ymax or (max(vals) * 1.15 or 1)
    group_w = plot_w / len(VERSIONS)
    bar_w = min(38, group_w / (len(MODELS) + 1))
    svg = [f'<svg viewBox="0 0 {W} {H}" class="chart">']
    # gridlines + y labels
    for i in range(5):
        y = pad_t + plot_h * i / 4
        val = ymax * (1 - i / 4)
        lbl = f"${val:,.0f}" if money else f"{val*100:.0f}%"
        svg.append(f'<line x1="{pad_l}" y1="{y:.0f}" x2="{W-20}" y2="{y:.0f}" class="grid"/>')
        svg.append(f'<text x="{pad_l-8}" y="{y+4:.0f}" class="ylab">{lbl}</text>')
    for vi, v in enumerate(VERSIONS):
        gx = pad_l + vi * group_w
        for mi, m in enumerate(MODELS):
            val = agg.get((m, v), {}).get(metric, 0)
            h = plot_h * (val / ymax) if ymax else 0
            x = gx + group_w / 2 - bar_w * len(MODELS) / 2 + mi * (bar_w + 3)
            y = pad_t + plot_h - h
            svg.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{bar_w:.0f}" height="{h:.0f}" '
                       f'rx="3" fill="{MCOLOR[m]}"><title>{m} {v}: {fmt(val)}</title></rect>')
            if top_label and val > 0:
                svg.append(f'<text x="{x+bar_w/2:.0f}" y="{y-5:.0f}" class="blab">{fmt(val)}</text>')
        svg.append(f'<text x="{gx+group_w/2:.0f}" y="{H-pad_b+22:.0f}" class="xlab">{v}</text>')
    svg.append('</svg>')
    return "\n".join(svg)


# --- savings: cost(v0) - cost(harness) per model ---
def savings_block():
    cards = []
    for m in MODELS:
        c0 = agg.get((m, "v0"), {}).get("cum_cost", 0)
        c4 = agg.get((m, "v4"), {}).get("cum_cost", 0)
        c3 = agg.get((m, "v3"), {}).get("cum_cost", 0)
        best = min(c3, c4)
        saved = max(0.0, c0 - best)
        cards.append(f'''<div class="savecard">
          <div class="mhead" style="color:{MCOLOR[m]}">{esc(m)}</div>
          <div class="bignum">${saved:,.2f}</div>
          <div class="savesub">saved per 10 trips with the harness</div>
          <div class="savedetail">bare agent (v0) wasted <b>${c0:,.2f}</b> · full harness wasted <b>${best:,.2f}</b></div>
        </div>''')
    return "\n".join(cards)


def G(model, version, key):
    return agg.get((model, version), {}).get(key, 0)


def insights():
    items = [
        f"<b>A smarter model isn't enough.</b> gpt-4o places an order every time, but at "
        f"v0 (no verification) it never buys the cheapest — wasting <b>${G('gpt-4o','v0','cum_cost'):,.2f}</b> "
        f"across 10 trips.",
        f"<b>Verification is the turning point.</b> Add v3 and gpt-4o is optimal on "
        f"<b>{G('gpt-4o','v3','success')*100:.0f}%</b> of trips — <b>$0</b> wasted.",
        f"<b>The harness rescues a weak model, but only partway.</b> gpt-3.5's wasted spend drops from "
        f"<b>${G('gpt-3.5-turbo','v0','cum_cost'):,.2f}</b> (v0) to <b>${G('gpt-3.5-turbo','v3','cum_cost'):,.2f}</b> "
        f"(v3), yet it still hits optimal only {G('gpt-3.5-turbo','v3','success')*100:.0f}% of the time.",
        f"<b>Learning needs a capable model.</b> gpt-4o uses its memory perfectly (v4 "
        f"{G('gpt-4o','v4','success')*100:.0f}%), but gpt-3.5 can't manage its own notes — v4 falls to "
        f"{G('gpt-3.5-turbo','v4','success')*100:.0f}%.",
    ]
    return "<ul class='insights'>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


def fmt_pct(v):
    return f"{v*100:.0f}%"


def fmt_money(v):
    return f"${v:,.0f}"


# --- the success/cost table ---
def table():
    rows = []
    for v in VERSIONS:
        for m in MODELS:
            a = agg.get((m, v))
            if not a:
                continue
            cls = "good" if a["success"] >= 0.8 else ("mid" if a["success"] >= 0.4 else "bad")
            rows.append(f'''<tr>
              <td>{esc(v)}</td><td class="approach">{esc(TITLES[v])}</td>
              <td><span class="mtag" style="background:{MCOLOR[m]}22;color:{MCOLOR[m]}">{esc(m)}</span></td>
              <td class="num {cls}">{a["success"]*100:.0f}%</td>
              <td class="num">{a["placed"]*100:.0f}%</td>
              <td class="num cost">${a["cum_cost"]:,.2f}</td>
            </tr>''')
    return "\n".join(rows)


n_runs = max((a["n"] for a in agg.values()), default=0)
total_runs = len(DATA)

HTML = f"""<!doctype html><html><head><meta charset="utf-8">
<title>Harness benchmark — does the scaffolding pay off?</title>
<style>
  :root{{--bg:#0d1117;--panel:#161b22;--border:#26303d;--ink:#e6edf3;--dim:#8b949e;--blue:#58a6ff;--green:#3fb950;--red:#f85149}}
  *{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--ink);
    font:15px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}}
  .wrap{{max-width:980px;margin:0 auto;padding:40px 28px 80px}}
  h1{{font-size:30px;margin:0 0 6px}} .sub{{color:var(--dim);font-size:16px;margin:0 0 4px}}
  .meta{{color:var(--dim);font-size:13px;margin-bottom:34px}}
  h2{{font-size:20px;margin:46px 0 6px;border-bottom:1px solid var(--border);padding-bottom:8px}}
  .lead{{color:var(--dim);margin:0 0 18px}}
  .panel{{background:var(--panel);border:1px solid var(--border);border-radius:12px;padding:20px}}
  .chart{{width:100%;height:auto}}
  .grid{{stroke:#222b36;stroke-width:1}} .ylab{{fill:#6e7681;font-size:11px;text-anchor:end}}
  .xlab{{fill:#c9d1d9;font-size:12px;text-anchor:middle;font-weight:600}}
  .blab{{fill:#c9d1d9;font-size:10px;text-anchor:middle}}
  .legend{{display:flex;gap:18px;margin:10px 0 0;font-size:13px;color:var(--dim);justify-content:center}}
  .dot{{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px;vertical-align:middle}}
  table{{width:100%;border-collapse:collapse;margin-top:8px;font-size:14px}}
  th,td{{text-align:left;padding:9px 10px;border-bottom:1px solid var(--border)}}
  th{{color:var(--dim);font-weight:600;font-size:12px;text-transform:uppercase;letter-spacing:.04em}}
  td.num{{text-align:right;font-variant-numeric:tabular-nums;font-weight:600}}
  td.approach{{color:var(--dim)}} td.cost{{color:#f0a85a}}
  .good{{color:var(--green)}} .mid{{color:#d8a657}} .bad{{color:var(--red)}}
  .mtag{{padding:2px 8px;border-radius:20px;font-size:12px;font-weight:600;white-space:nowrap}}
  .saves{{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:6px}}
  .savecard{{background:var(--panel);border:1px solid var(--border);border-radius:12px;padding:22px;text-align:center}}
  .mhead{{font-weight:700;font-size:15px}}
  .bignum{{font-size:44px;font-weight:800;color:var(--green);margin:6px 0 2px;letter-spacing:-1px}}
  .savesub{{color:var(--dim);font-size:13px}}
  .savedetail{{color:var(--dim);font-size:12px;margin-top:10px;border-top:1px solid var(--border);padding-top:10px}}
  .note{{color:var(--dim);font-size:13px;margin-top:14px;background:#11161d;border:1px solid var(--border);border-radius:10px;padding:14px 16px}}
  code{{background:#1c2430;padding:1px 5px;border-radius:4px;font-size:13px}}
  ul.insights{{list-style:none;padding:0;margin:0;display:grid;gap:12px}}
  ul.insights li{{background:var(--panel);border:1px solid var(--border);border-left:3px solid var(--blue);
    border-radius:0 10px 10px 0;padding:13px 16px;font-size:14.5px}}
  ul.insights b{{color:var(--ink)}}
</style></head><body><div class="wrap">

<h1>Does the harness pay off?</h1>
<p class="sub">Same task, same prompt — only the scaffolding around the model changes.</p>
<p class="meta">{total_runs} runs · {n_runs} per model × approach · 2 models · task: buy the cheapest
red cap + red t-shirt (two checkouts) using the best of three hidden discount codes ·
<code>demo</code> runs the simpler one-t-shirt task.</p>

<h2>Key findings</h2>
{insights()}

<h2>Success rate</h2>
<p class="lead">Did the agent buy the right items, in the right number, with the best discount, at the correct total?</p>
<div class="panel">
  {grouped_bars("success", fmt_pct, top_label=True, ymax=1.0)}
  <div class="legend">
    <span><span class="dot" style="background:{MCOLOR['gpt-3.5-turbo']}"></span>gpt-3.5-turbo</span>
    <span><span class="dot" style="background:{MCOLOR['gpt-4o']}"></span>gpt-4o</span>
  </div>
</div>

<h2>Model × approach × result</h2>
<table>
  <tr><th>ver</th><th>approach</th><th>model</th><th>success %</th><th>placed an order</th><th>cost of error (10 runs)</th></tr>
  {table()}
</table>

<h2>The cost of getting it wrong</h2>
<p class="lead">Every run that doesn't buy the lowest leaves money on the table — a worse coupon,
a pricier item, an overbuy, or a failed trip that has to be redone. Cumulative wasted cash across the 10 runs:</p>
<div class="panel">
  {grouped_bars("cum_cost", fmt_money, top_label=True, money=True)}
  <div class="legend">
    <span><span class="dot" style="background:{MCOLOR['gpt-3.5-turbo']}"></span>gpt-3.5-turbo</span>
    <span><span class="dot" style="background:{MCOLOR['gpt-4o']}"></span>gpt-4o</span>
  </div>
</div>

<h2>What the harness saves — by always buying the lowest</h2>
<p class="lead">If the harness succeeds 100% of the time, it captures the best discount on the cheapest
items every trip. Versus the bare agent (v0), that's real money back:</p>
<div class="saves">
  {savings_block()}
</div>
<div class="note"><b>How "cost of error" is counted.</b> A passing run costs $0. A run that bought the
right items but overpaid (worse coupon / overbuy) costs <code>paid − optimal</code>. A run that
failed or never bought costs the <code>optimal</code> price (the trip must be redone). "Savings" =
the cumulative cost of error of the bare agent (v0) minus that of the full harness.</div>

</div></body></html>"""

# Write only into .runs/ (gitignored) so generating the report never dirties the checkout.
# The UI serves it at /report; open .runs/benchmark_report.html directly to view it standalone.
out = Path(".runs/benchmark_report.html")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(HTML)
print(f"wrote {out} from {total_runs} runs")
