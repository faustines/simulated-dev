"""Run one level of the test pyramid with pytest and return structured results."""
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEVELS = ("unit", "sit", "e2e", "uat")
FR_IN_NAME = re.compile(r"FR_([A-Z]+)_(\d{3})")


def frs_in(name: str) -> list[str]:
    return [f"FR-{a}-{n}" for a, n in FR_IN_NAME.findall(name)]


def run_level(level: str) -> dict:
    folder = ROOT / "tests" / level
    if not folder.exists() or not any(folder.glob("test_*.py")):
        return {"level": level, "available": False, "total": 0, "passed": 0, "failed": 0,
                "skipped": 0, "tests": []}
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / "junit.xml"
        subprocess.run([sys.executable, "-m", "pytest", str(folder), "-q", "-p", "no:cacheprovider",
                        f"--junitxml={xml}"], cwd=ROOT, capture_output=True, text=True)
        root = ET.parse(xml).getroot()
    tests = []
    for case in root.iter("testcase"):
        outcome = "passed"
        msg = ""
        for tag in ("failure", "error", "skipped"):
            el = case.find(tag)
            if el is not None:
                outcome = "skipped" if tag == "skipped" else "failed"
                msg = (el.get("message") or "")[:300]
        name = case.get("name", "")
        tests.append({"name": name, "file": case.get("classname", ""), "outcome": outcome,
                      "time": float(case.get("time", 0)), "frs": frs_in(name), "message": msg})
    count = lambda o: sum(1 for t in tests if t["outcome"] == o)
    return {"level": level, "available": True, "total": len(tests), "passed": count("passed"),
            "failed": count("failed"), "skipped": count("skipped"), "tests": tests}


def all_requirements() -> dict[str, str]:
    """FR id -> title, parsed from requirements/*.md."""
    out = {}
    for f in sorted((ROOT / "requirements").glob("0*.md")):
        for m in re.finditer(r"^### (FR-[A-Z]+-\d{3}) — (.+)$", f.read_text(), re.M):
            out[m.group(1)] = m.group(2).strip()
    return out


def implemented_requirements() -> dict[str, list[str]]:
    """FR id -> modules whose docstrings say 'Implements: FR-...'."""
    out: dict[str, list[str]] = {}
    for f in sorted((ROOT / "crm").glob("*.py")):
        for line in f.read_text().splitlines():
            if "Implements:" in line:
                for fr in re.findall(r"FR-[A-Z]+-\d{3}", line):
                    mods = out.setdefault(fr, [])
                    rel = f"crm/{f.name}"
                    if rel not in mods:
                        mods.append(rel)
    return out
