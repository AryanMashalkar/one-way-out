"""The numbers the README and the video quote, read back from the committed store."""
from onewayout import queries as Q
from onewayout.compare import OUR_STREETS, ROW_MATCH


def test_store_shape(db):
    n = lambda q: list(db.execute(q))[0]["n"]
    assert n("MATCH (j:Junction) RETURN count(j) AS n") == 6542
    assert n("MATCH ()-[r:ROAD]->() RETURN count(r) AS n") == 8955
    assert n("MATCH (:Safe) RETURN count(*) AS n") == 1
    assert n("MATCH (l:CityListing) RETURN count(l) AS n") == 141
    assert n("MATCH ()-[r:ROAD {bridge: true}]->() RETURN count(r) AS n") == 666


def test_panoramic_way_has_one_way_out(db):
    r = Q.street(db, "Panoramic Way")
    assert r["found"] and r["single_route"]
    worst = r["stretches"][0]
    assert worst["outlet"] == 8439
    assert worst["homes_behind_outlet"] == 218
    assert worst["route_out"]["road_ids"][-1] == 8439 or 8439 in worst["route_out"]["road_ids"]
    assert sum(row["parcels"] for row in r["city_table"]) == 93


def test_closing_the_choke_point_cuts_off_218_homes_and_changes_nothing(db):
    before = list(db.execute("MATCH ()-[r:ROAD]->() RETURN count(r) AS n"))[0]["n"]
    out = Q.close(db, [8439])
    assert out["homes_cut_off"] == 218
    assert out["junctions_cut_off"] == 23
    assert out["store_changed"] is False
    assert list(db.execute("MATCH ()-[r:ROAD]->() RETURN count(r) AS n"))[0]["n"] == before


def test_closing_an_arterial_with_alternatives_cuts_off_nothing(db):
    rid = list(db.execute("MATCH ()-[r:ROAD {highway: 'primary'}]->() RETURN r.id AS id LIMIT 1"))[0]["id"]
    assert Q.close(db, [rid])["homes_cut_off"] == 0


def test_top_chokepoint(db):
    top = Q.top(db, 3)
    assert top[0]["road"] == 8439 and top[0]["homes_behind_it"] == 218


def test_near_uses_point_index(db):
    r = Q.near(db, 37.86653, -122.24276)
    assert r["found"] and r["metres_away"] < 20


def test_comparison_with_city_table(db):
    rows = list(db.execute(ROW_MATCH))
    found = [r for r in rows if r["result"] == "found"]
    assert len(rows) == 141
    assert len(found) == 128
    assert sum(r["parcels"] for r in rows) == 1461
    assert sum(r["parcels"] for r in found) == 1406
    ours = list(db.execute(OUR_STREETS))
    assert len(ours) == 157
    assert sum(1 for o in ours if not o["in_city_table"]) == 48


def test_unknown_street_suggests_names(db):
    r = Q.street(db, "Panoramic")
    assert r["found"] is False
    assert "Panoramic Way" in r["did_you_mean"]


def test_fire_below_panoramic_hill(db):
    from onewayout import queries as Q
    r = Q.fire(db, 37.867, -122.251, 400)
    assert r["roads_burned"] == 99
    assert r["homes_in_fire"] == 461
    assert r["homes_stranded_outside"] == 121
    assert r["streets_stranded"][0]["street"] == "Panoramic Way"
    assert Q.close(db, road_ids=[8439])["homes_cut_off"] == 218, "the store is unchanged"
