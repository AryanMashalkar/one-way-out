"""Camp Fire backtest on the committed Paradise store."""
import relate
from onewayout.build import REGIONS
from onewayout import ridge


def test_ways_off_the_ridge():
    db = relate.connect(str(REGIONS["paradise"]["store"]), read_only=True)
    routes = ridge.relate_routes(db)
    flow, _ = ridge.networkx_check(db)
    named = {r["leaves_town_on"] for r in routes}
    assert len(routes) == flow == 8
    assert {"Skyway", "Clark Road", "Pentz Road", "Neal Road", "Honey Run Road"} <= named
    assert ridge.single_route_summary(db)["roads"] == 1111
