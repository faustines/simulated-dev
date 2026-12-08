"""Build prototype/index.html: embeds the real crm/ package (and the bits of simulation/ it needs)
so the page can run them in the browser with Pyodide.

Run: python -m prototype.build
"""
import json
import sys

from simulation.testrun import ROOT, all_requirements

PY_FILES = sorted([*(ROOT / "crm").glob("*.py"),
                   *(ROOT / "simulation" / n for n in ("__init__.py", "personas.py", "scenarios.py", "legacy_data.py")),
                   ROOT / "prototype" / "__init__.py", ROOT / "prototype" / "bridge.py"])
CDN = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/"


def build(pyodide_url: str = CDN, out_name: str = "index.html") -> str:
    files = {str(p.relative_to(ROOT)): p.read_text() for p in PY_FILES}
    html = (ROOT / "prototype" / "template.html").read_text()
    safe = lambda o: json.dumps(o).replace("</", "<\\/")
    html = (html.replace("/*__FILES__*/null", safe(files))
                .replace("/*__REQS__*/null", safe(all_requirements()))
                .replace('/*__PYODIDE__*/"' + CDN + '"', json.dumps(pyodide_url)))
    if pyodide_url != CDN:      # local testing against an npm copy of the same Pyodide version
        html = html.replace(CDN + "pyodide.js", pyodide_url + "pyodide.js")
    out = ROOT / "prototype" / out_name
    out.write_text(html)
    return str(out.relative_to(ROOT))


if __name__ == "__main__":
    args = sys.argv[1:]
    print("Wrote", build(*args) if args else build())
