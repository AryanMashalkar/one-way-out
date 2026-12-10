"""Single-route homes per CAL FIRE zone for every city: results/hazard.md and web/data/hazard.json."""
import json
from pathlib import Path
import relate
from onewayout import hazard
from onewayout.build import REGIONS, ROOT

CITIES = ["berkeley", "tiburon", "mill-valley", "los-gatos", "orinda", "piedmont", "sausalito", "lafayette", "boulder"]
out, md = {}, []
for c in CITIES:
    z = hazard.load(ROOT / "data" / "raw" / f"fhsz_{c}.geojson")
    db = relate.connect(str(ROOT / REGIONS[c]["store"]), read_only=True)
    a, s = hazard.tally(db, z)
    out[c] = {k: [a[k], s[k]] for k in hazard.ORDER + ["Outside mapped zones"] if a[k]}
    if c == "boulder":
        out[c]["_source"] = "FEMA National Risk Index wildfire rating, census tracts (coarse: a whole tract takes one rating)."
    hi = s["Very High"] + s["High"] + s["Relatively High"]
    md.append(f"| {c} | {sum(a.values()):,} | {sum(s.values()):,} | {a['Very High']:,} | {s['Very High']:,} | {hi:,} |")
    print(c, {k: v for k, v in out[c].items() if k != '_source'})
(ROOT / "web" / "data" / "hazard.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
head = (ROOT / "results" / "hazard.md").read_text(encoding="utf-8").split("\n## All cities")[0].rstrip()
tail = "\n\n## All cities\n\n| city | homes in city | homes with one way out | homes in Very High zones | of those, one way out | one way out in Very High or High |\n|---|---:|---:|---:|---:|---:|\n" + "\n".join(md) + "\n\nLRA zones only: land the city does not govern (State Responsibility Area) is not in this layer, so a city's hillside edge can fall in \"outside mapped zones\" or be missing. Same midpoint rule as above. Boulder is not in California: its row uses the FEMA National Risk Index wildfire rating by census tract (`scripts/fetch_nri.py`), a coarser layer, and its last column is Very High plus Relatively High.\n"
(ROOT / "results" / "hazard.md").write_text(head + tail, encoding="utf-8")
