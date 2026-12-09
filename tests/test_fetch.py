"""onewayout fetch turns an Overpass response into the files build reads."""
import gzip
import json

from onewayout import fetch


def test_write_raw(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch, "ROOT", tmp_path)
    nodes = [{"type": "node", "id": i, "lat": 38.0 + i / 1000, "lon": -122.0} for i in range(1, 5)]
    resp = {"osm3s": {"timestamp_osm_base": "t"}, "elements": nodes + [
        {"type": "way", "id": 10, "nodes": [1, 2, 3], "tags": {"highway": "residential", "name": "A St"}},
        {"type": "way", "id": 11, "nodes": [3, 4], "tags": {"highway": "primary"}},
        {"type": "way", "id": 12, "center": {"lat": 38.001, "lon": -122.0}, "tags": {"building": "house"}},
        {"type": "relation", "id": 99, "tags": {"name": "Testville"}, "members": [
            {"type": "way", "role": "outer", "geometry": [{"lat": 38, "lon": -122}, {"lat": 38.01, "lon": -122}]},
            {"type": "way", "role": "outer", "geometry": [{"lat": 38, "lon": -122.01}, {"lat": 38.01, "lon": -122}]}]},
    ]}
    assert fetch.write_raw(resp, "testville", "Testville") == (2, 1, 0)
    roads = json.load(gzip.open(tmp_path / "data/raw/testville_roads.osm.json.gz", "rt"))
    assert [w[1] for w in roads["W"]] == ["residential", "primary"] and roads["W"][0][9] == [0, 1, 2]
    ring = json.load(open(tmp_path / "data/raw/testville_boundary.json"))["ring"]
    assert ring == [[38, -122], [38.01, -122], [38, -122.01]]
    assert fetch.slug("Mill Valley") == "mill-valley"
