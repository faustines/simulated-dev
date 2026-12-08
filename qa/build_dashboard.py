"""Run every test level, then write qa/results.json, qa/dashboard.html and the traceability matrix.

Run: python -m qa.build_dashboard
"""
import html
import json
from collections import defaultdict
from datetime import date

from simulation.testrun import LEVELS, ROOT, run_level

from . import trace

STATUS = {  # status colour always ships with an icon and a label
    "passing": ("✓", "Passing", "good"), "passed": ("✓", "Passed", "good"),
    "failing": ("✕", "Failing", "critical"), "failed": ("✕", "Failed", "critical"),
    "untested": ("!", "Untested", "warning"), "skipped": ("–", "Skipped", "warning"),
}


def badge(status: str) -> str:
    icon, label, role = STATUS[status]
    return f'<span class="badge {role}"><span aria-hidden="true">{icon}</span> {label}</span>'


def meter(name: str, num: int, den: int, note: str = "") -> str:
    pct = round(num / den * 100) if den else 0
    tip = html.escape(f"{name}: {num} of {den} ({pct}%) {note}".strip())
    return (f'<div class="meter-row" data-tip="{tip}" tabindex="0"><span class="m-name">{html.escape(name)}</span>'
            f'<span class="m-track"><span class="m-fill" style="width:{pct}%"></span></span>'
            f'<span class="m-fig">{num}/{den}</span></div>')


def build() -> dict:
    results = {lvl: run_level(lvl) for lvl in LEVELS}
    matrix = trace.build(results)
    trace.write_markdown(matrix)
    total = sum(r["total"] for r in results.values())
    passed = sum(r["passed"] for r in results.values())
    failed = sum(r["failed"] for r in results.values())
    covered = sum(1 for m in matrix.values() if m["status"] != "untested")
    data = {"date": date.today().isoformat(), "levels": results, "matrix": matrix,
            "totals": {"tests": total, "passed": passed, "failed": failed,
                       "frs": len(matrix), "frs_covered": covered,
                       "coverage_pct": round(covered / len(matrix) * 100, 1) if matrix else 0}}
    (ROOT / "qa" / "results.json").write_text(json.dumps(data, indent=1))
    (ROOT / "qa" / "dashboard.html").write_text(render(data))
    return data


def render(d: dict) -> str:
    t = d["totals"]
    go = t["failed"] == 0 and t["frs_covered"] == t["frs"]
    kpis = [("Tests run", t["tests"], ""), ("Passed", t["passed"], ""), ("Failed", t["failed"], ""),
            ("Requirement coverage", f"{t['coverage_pct']}%", f"{t['frs_covered']} of {t['frs']} FRs")]
    kpi_html = "".join(f'<div class="tile"><div class="t-label">{k}</div><div class="t-value">{v}</div>'
                       f'<div class="t-sub">{s}</div></div>' for k, v, s in kpis)
    level_html = "".join(meter(lvl.upper(), r["passed"], r["total"], "passed") for lvl, r in d["levels"].items())
    by_area = defaultdict(lambda: [0, 0])
    for fr, m in d["matrix"].items():
        area = fr.split("-")[1]
        by_area[area][1] += 1
        by_area[area][0] += m["status"] == "passing"
    area_html = "".join(meter(a, n, total, "FRs passing") for a, (n, total) in by_area.items())
    fr_rows = "".join(
        f"<tr><td class='mono'>{fr}</td><td>{html.escape(m['title'])}</td>"
        f"<td class='mono'>{', '.join(m['modules'])}</td>"
        + "".join(f"<td class='num'>{len(m['tests'][l])}</td>" for l in LEVELS)
        + f"<td>{badge(m['status'])}</td></tr>" for fr, m in d["matrix"].items())
    test_rows = "".join(
        f"<tr><td>{lvl.upper()}</td><td class='mono'>{html.escape(tc['name'])}</td>"
        f"<td class='mono'>{' '.join(tc['frs'])}</td><td>{badge(tc['outcome'])}</td>"
        f"<td class='num'>{tc['time'] * 1000:.1f} ms</td></tr>"
        for lvl, r in d["levels"].items() for tc in r["tests"])
    verdict = badge("passing") if go else badge("failing")
    return TEMPLATE.format(date=d["date"], verdict=verdict, verdict_text="GO: promote to QA" if go else "NO-GO",
                           kpis=kpi_html, levels=level_html, areas=area_html, fr_rows=fr_rows,
                           test_rows=test_rows, n_tests=t["tests"])


TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>QA Dashboard — Simulated CRM</title>
<style>
.viz-root{{color-scheme:light;--surface-1:#fff;--page:#f9f9f9;--text-primary:#191919;--text-secondary:#666;
 --grid:#e7e7e7;--fill:#257de0;--track:#cce3fd;--good:#0aac23;--good-text:#006c10;--warning:#fbb315;--critical:#dc3c3d}}
@media (prefers-color-scheme:dark){{.viz-root{{color-scheme:dark;--surface-1:#191919;--page:#0b0b0b;--text-primary:#efefef;
 --text-secondary:#9c9c9c;--grid:#303030;--fill:#338ced;--track:#0e3d7e;--good-text:#0aac23}}}}
*{{box-sizing:border-box}} body{{margin:0}}
.viz-root{{background:var(--page);color:var(--text-primary);font:14px/1.45 system-ui,-apple-system,Segoe UI,sans-serif;padding:24px;min-height:100vh}}
h1{{font-size:22px;margin:0 0 4px}} h2{{font-size:15px;margin:0 0 12px}} .sub{{color:var(--text-secondary);margin:0 0 20px}}
.card{{background:var(--surface-1);border:1px solid var(--grid);border-radius:10px;padding:16px;margin-bottom:16px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:16px}}
.tile{{background:var(--surface-1);border:1px solid var(--grid);border-radius:10px;padding:14px}}
.t-label,.t-sub{{color:var(--text-secondary);font-size:12px}} .t-value{{font-size:32px;font-weight:600}}
.grid2{{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:16px}}
.meter-row{{display:grid;grid-template-columns:70px 1fr 60px;align-items:center;gap:10px;padding:5px 0;outline:none}}
.meter-row:focus-visible,.meter-row:hover{{background:color-mix(in srgb,var(--fill) 8%,transparent);border-radius:4px}}
.m-track{{height:10px;background:var(--track);border-radius:4px;overflow:hidden}} .m-fill{{display:block;height:100%;background:var(--fill);border-radius:4px}}
.m-name{{color:var(--text-secondary);font-size:12px}} .m-fig{{text-align:right;font-variant-numeric:tabular-nums}}
table{{width:100%;border-collapse:collapse;font-size:13px}} th,td{{text-align:left;padding:6px 8px;border-bottom:1px solid var(--grid);vertical-align:top}}
th{{color:var(--text-secondary);font-weight:500;position:sticky;top:0;background:var(--surface-1)}}
.num{{text-align:right;font-variant-numeric:tabular-nums}} .mono{{font-family:ui-monospace,Menlo,monospace;font-size:12px}}
.badge{{display:inline-flex;gap:4px;align-items:center;padding:1px 8px;border-radius:999px;font-size:12px;border:1px solid}}
.badge.good{{color:var(--good-text);border-color:var(--good)}} .badge.critical{{color:var(--critical);border-color:var(--critical)}}
.badge.warning{{color:var(--text-primary);border-color:var(--warning)}}
.scroll{{max-height:420px;overflow:auto}} details summary{{cursor:pointer;font-weight:600}}
#tip{{position:fixed;pointer-events:none;background:var(--text-primary);color:var(--surface-1);padding:4px 8px;border-radius:6px;font-size:12px;display:none}}
</style></head>
<body><div class="viz-root">
<h1>QA Dashboard — Simulated CRM</h1>
<p class="sub">Branch <b>testing</b> · generated {date} · verdict {verdict} <b>{verdict_text}</b></p>
<div class="kpis">{kpis}</div>
<div class="grid2">
 <div class="card"><h2>Tests passed by pyramid level</h2>{levels}</div>
 <div class="card"><h2>Requirements passing by area</h2>{areas}</div>
</div>
<div class="card"><h2>Traceability: requirement → code → tests</h2><div class="scroll"><table>
<thead><tr><th>FR</th><th>Title</th><th>Implemented in</th><th class="num">Unit</th><th class="num">SIT</th><th class="num">E2E</th><th class="num">UAT</th><th>Status</th></tr></thead>
<tbody>{fr_rows}</tbody></table></div></div>
<div class="card"><details><summary>All {n_tests} test results</summary><div class="scroll"><table>
<thead><tr><th>Level</th><th>Test</th><th>FRs</th><th>Result</th><th class="num">Time</th></tr></thead>
<tbody>{test_rows}</tbody></table></div></details></div>
<div id="tip" role="tooltip"></div>
</div>
<script>
const tip=document.getElementById('tip');
document.querySelectorAll('[data-tip]').forEach(el=>{{
 const show=e=>{{tip.textContent=el.dataset.tip;tip.style.display='block';
  const r=el.getBoundingClientRect();tip.style.left=(e&&e.clientX?e.clientX+12:r.left)+'px';tip.style.top=(e&&e.clientY?e.clientY+12:r.bottom+4)+'px'}};
 el.addEventListener('mousemove',show);el.addEventListener('focus',()=>show());
 el.addEventListener('mouseleave',()=>tip.style.display='none');el.addEventListener('blur',()=>tip.style.display='none');
}});
</script></body></html>
"""

if __name__ == "__main__":
    out = build()
    t = out["totals"]
    print(f"{t['passed']}/{t['tests']} tests passed · FR coverage {t['coverage_pct']}% → qa/dashboard.html")
