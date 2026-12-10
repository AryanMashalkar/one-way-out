"""Fix it: a short link frees the pocket behind a chokepoint, and the store is never changed."""
from onewayout import connect


def test_panoramic_way_connector_frees_every_home(db):
    c = connect.connector(db, 8439)
    assert c["pocket_homes"] == 218 and c["homes_freed"] == 218
    assert 0 < c["connector_m"] < 200
    assert list(db.execute("MATCH ()-[r:ROAD {id: -1}]->() RETURN count(r) AS n"))[0]["n"] == 0
    assert list(db.execute("MATCH ()-[r:ROAD]->() RETURN count(r) AS n"))[0]["n"] == 8955


def test_a_road_that_strands_nobody_needs_no_link(db):
    rid = list(db.execute("MATCH ()-[r:ROAD]->() WHERE NOT r.bridge RETURN r.id AS id LIMIT 1"))[0]["id"]
    assert connect.connector(db, rid)["pocket_homes"] == 0
