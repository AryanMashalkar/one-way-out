"""Download CAL FIRE LRA Fire Hazard Severity Zones (2025) for a region's bounding box.

    python scripts/fetch_fhsz.py tiburon

Source: a Sonoma County GIS mirror of the state layer (the state's own service rejects queries).
Writes data/raw/fhsz_<region>.geojson. LRA only: unincorporated land (SRA) is not in this layer.
"""
import json, sys, urllib.parse, urllib.request
from pathlib import Path

URL = "https://socogis.sonomacounty.ca.gov/map/rest/services/CALFIREPublic/Local_Responsibility_Area_Fire_Hazard_Severity_Zones/FeatureServer/0/query"
raw = Path(__file__).resolve().parent.parent / "data" / "raw"
for region in sys.argv[1:]:
    ring = json.loads((raw / f"{region}_boundary.json").read_text(encoding="utf-8"))["ring"]
    la, lo = [p[0] for p in ring], [p[1] for p in ring]
    pad = 0.01
    q = {"where": "1=1", "geometry": f"{min(lo)-pad},{min(la)-pad},{max(lo)+pad},{max(la)+pad}", "geometryType": "esriGeometryEnvelope",
         "inSR": 4326, "outSR": 4326, "spatialRel": "esriSpatialRelIntersects", "outFields": "LRA,FHSZ,FHSZ_Description",
         "maxAllowableOffset": 0.00003, "f": "geojson"}
    req = urllib.request.Request(URL + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "onewayout-hazard-fetch"})
    data = urllib.request.urlopen(req, timeout=120).read()
    (raw / f"fhsz_{region}.geojson").write_bytes(data)
    print(region, len(data) // 1000, "kB", len(json.loads(data)["features"]), "polygons")
