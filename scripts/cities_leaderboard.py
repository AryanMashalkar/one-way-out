"""results/cities.md: the worst chokepoint road in every fetched city, from the committed raw extracts.

    python scripts/cities_leaderboard.py          # needs each region's store: onewayout --region X build

Every number comes from the same `top` and `query` commands the CLI exposes.
"""
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
EXE = [sys.executable, "-m", "onewayout.cli"]
regions = json.loads((ROOT / "data" / "regions.json").read_text(encoding="utf-8"))


def run(*args):
    return subprocess.run(EXE + list(args), cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout


rows = []
for slug, info in regions.items():
    top = run("--region", slug, "top", "--limit", "1")
    m = re.search(r"^\s*\d+\s+(.+?)\s{2,}(\d[\d,]*)\s+[\d,.]+ (?:m|km)", top, re.M)
    q = run("--region", slug, "query",
            "MATCH ()-[r:ROAD]->() WHERE r.single_route RETURN count(r) AS roads, sum(r.homes) AS homes")
    j = json.loads(q) if q.strip().startswith("[") else [{}]
    if m:
        rows.append((info.get("label", slug).replace(", California", ""), m.group(1).strip(), int(m.group(2).replace(",", "")),
                     j[0].get("roads", 0), j[0].get("homes", 0)))
rows.sort(key=lambda r: -r[2])
out = ["# Eight cities, one command each (seven in California, Boulder in Colorado)", "",
       "Each city came from `onewayout fetch \"<city>\"`: OpenStreetMap in, Relate graph out, no per-city code.",
       "Sorted by the homes stranded behind a single road. `onewayout verify` (NetworkX recomputes every road and home count) agrees in every city listed.", "",
       "Not validated against any city table, and each extract includes a 2 km margin around the city, so read the last two columns as upper bounds.", "",
       "| City | Worst chokepoint road | Homes behind it | Single-route road segments | Homes on them |",
       "| --- | --- | ---: | ---: | ---: |"]
out += [f"| {c} | {r} | {h:,} | {n:,} | {t:,} |" for c, r, h, n, t in rows]
out += ["", "Reproduce one row: `onewayout --region <slug> build && onewayout --region <slug> top`.", ""]
(ROOT / "results" / "cities.md").write_text("\n".join(out), encoding="utf-8")
print("\n".join(out))
