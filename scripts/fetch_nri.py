"""FEMA National Risk Index wildfire rating (census tracts, nationwide) for a region outside California.

    python scripts/fetch_nri.py boulder

Writes data/raw/fhsz_<region>.geojson with FHSZ_Description = the tract's wildfire risk rating, so
`onewayout hazard` and scripts/hazard_all.py read it like the CAL FIRE files. Tract level is coarse:
a whole tract takes one rating.
"""
import json, sys, urllib.parse, urllib.request
from pathlib import Path

URL = "https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/National_Risk_Index_Census_Tracts/FeatureServer/0/query"
raw = Path(__file__).resolve().parent.parent / "data" / "raw"
for region in sys.argv[1:]:
    ring = json.loads((raw / f"{region}_boundary.json").read_text(encoding="utf-8"))["ring"]
    la, lo = [p[0] for p in ring], [p[1] for p in ring]
    q = {"where": "1=1", "geometry": f"{min(lo)-0.01},{min(la)-0.01},{max(lo)+0.01},{max(la)+0.01}", "geometryType": "esriGeometryEnvelope",
         "inSR": 4326, "outSR": 4326, "spatialRel": "esriSpatialRelIntersects", "outFields": "TRACTFIPS,WFIR_RISKR", "maxAllowableOffset": 0.00005, "f": "geojson"}
    d = json.loads(urllib.request.urlopen(urllib.request.Request(URL + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "onewayout-hazard-fetch"}), timeout=120).read())
    for f in d["features"]:
        f["properties"] = {"FHSZ_Description": f["properties"].get("WFIR_RISKR") or "No Rating", "TRACT": f["properties"].get("TRACTFIPS")}
    (raw / f"fhsz_{region}.geojson").write_text(json.dumps(d, separators=(",", ":")), encoding="utf-8")
    print(region, len(d["features"]), "tracts")
