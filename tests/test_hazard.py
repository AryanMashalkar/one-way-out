from onewayout import hazard

SQ = {"type": "Polygon", "coordinates": [[[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]], [[1, 1], [2, 1], [2, 2], [1, 2], [1, 1]]]}


def test_point_in_polygon_with_hole():
    assert hazard._contains(SQ, (3, 3))
    assert not hazard._contains(SQ, (1.5, 1.5))
    assert not hazard._contains(SQ, (5, 5))


def test_berkeley_tally(db):
    from pathlib import Path
    z = hazard.load(Path(__file__).resolve().parent.parent / "data" / "raw" / "fhsz_berkeley.geojson")
    allh, single = hazard.tally(db, z)
    assert sum(single.values()) == 2858 and single["Very High"] + single["High"] == 358
