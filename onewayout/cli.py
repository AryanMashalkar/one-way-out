"""onewayout: which homes have only one road to safety?

    onewayout street "Panoramic Way"        is any stretch single-route, and what is its only way out?
    onewayout near 37.8665 -122.2440        the junction nearest a point, and its route out
    onewayout close --road 8439             what a closure cuts off (rolled back, store unchanged)
    onewayout close --street "Panoramic Way"
    onewayout fire 37.867 -122.251          what-if wildfire: every road within 400 m closes (rolled back)
    onewayout top                           the road segments that strand the most homes
    onewayout compare                       One Way Out vs the city's SB 99 table
    onewayout verify                        recompute everything with NetworkX and compare
    onewayout build                         rebuild the store from the raw OpenStreetMap extract
    onewayout query "MATCH ... RETURN ..."  read-only Cypher against the store
    onewayout export-web                    write the browser map's graph dump from the store
    onewayout demo                          30-second tour for a first look (read-only)
    onewayout bench                         time the what-if queries (results/bench.md)
    onewayout serve-mcp                     MCP server for AI agents (stdio)
    onewayout fetch "Mill Valley"           build a store for any California city from OpenStreetMap
    onewayout --region paradise exits       Camp Fire backtest: how many separate roads lead off the ridge
    onewayout push-neo4j                    copy the store into Neo4j or AuraDB (reads NEO4J_URI, NEO4J_PASSWORD)
    onewayout ask "..."                     plain-English question, answered by Claude through the MCP tools

Add --json to street, near, close and top for machine-readable output.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import relate

from . import queries as Q
from .build import REGIONS


def _db(region, read_only=True):
    path = REGIONS[region]["store"]
    if not path.exists():
        sys.exit(f"No store at {path}. Run: onewayout build --region {region}")
    return relate.connect(str(path), read_only=read_only)


def _out(obj, as_json):
    if as_json:
        print(json.dumps(obj, indent=2, default=str))
        return True
    return False


def cmd_street(a):
    r = Q.street(_db(a.region), a.name)
    if _out(r, a.json):
        return
    if not r["found"]:
        print(f"No street called {a.name!r} in the road data.")
        if r["did_you_mean"]:
            print("Did you mean: " + ", ".join(r["did_you_mean"]))
        return
    if not r["single_route"]:
        print(f"{r['street']}: every stretch has more than one way out.")
    for s in r["stretches"]:
        print(f"ONE WAY OUT  {r['street']}  ({s['segments']} segments, {s['homes_on_street']} homes on this street)")
        print(f"  only way out: road {s['outlet']} on {s['outlet_street'] or '(unnamed)'}, "
              f"{s['outlet_length_m']:.0f} m long")
        print(f"  closing it cuts off {s['homes_behind_outlet']} homes")
        if s["route_out"] and s["route_out"]["streets"]:
            print(f"  route out: {' -> '.join(s['route_out']['streets'])} -> evacuation network "
                  f"({s['route_out']['metres']:.0f} m)")
    if r["city_table"]:
        print("City of Berkeley SB 99 table:")
        for l in r["city_table"]:
            ex = ", possible emergency exit" if l["emergency_exit"] else ""
            print(f"  {l['zone']}  {l['street']}  {l['parcels']} parcels{ex}")
    elif r["single_route"]:
        print("Not in the city's SB 99 table.")


def cmd_near(a):
    r = Q.near(_db(a.region), a.lat, a.lon)
    if _out(r, a.json):
        return
    if not r["found"]:
        print("No junction within 300 m.")
        return
    print(f"Nearest junction {r['junction']} ({r['metres_away']:.0f} m away) on {', '.join(r['streets'])}")
    if r.get("only_way_out"):
        o = r["only_way_out"]
        print(f"ONE WAY OUT: road {o['road']} on {o['street']}; {o['homes_behind_it']} homes depend on it")
    else:
        print("More than one way out.")
    if r["route_out"]:
        print(f"Route out: {' -> '.join(r['route_out']['streets']) or 'already on the evacuation network'}"
              f" ({r['route_out']['metres']:.0f} m)")


def cmd_close(a):
    r = Q.close(_db(a.region), road_ids=a.road or None, street_name=a.street)
    if _out(r, a.json):
        return
    if r.get("error"):
        print(r["error"])
        return
    print(f"Closed {len(r['closed'])} road segment(s) in a transaction.")
    print(f"Cut off from the evacuation network: {r['junctions_cut_off']} junctions, {r['homes_cut_off']} homes")
    for s in r["streets_cut_off"][:15]:
        print(f"  {s['street']:<32} {s['homes']:>5} homes")
    print("Rolled back: the store is unchanged.")


def cmd_fix(a):
    from .connect import best_connectors, connector
    db = _db(a.region)
    rows = [connector(db, a.road)] if a.road else best_connectors(db, a.limit)
    if _out(rows, a.json):
        return
    for c in rows:
        if "connector_m" not in c:
            print(c.get("note", "nothing to fix"))
            continue
        print(f"{c.get('street', 'road ' + str(c['road'])):<26} {c['pocket_homes']:>4} homes stuck behind it. "
              f"A {c['connector_m']} m link ({c['from_latlon'][0]:.5f}, {c['from_latlon'][1]:.5f}) -> "
              f"({c['to_latlon'][0]:.5f}, {c['to_latlon'][1]:.5f}) frees {c['homes_freed']}.")
    print("Tried in a transaction and rolled back: the store is unchanged. A straight line between existing "
          "junctions; terrain, land and cost are not modelled.")


def cmd_hazard(a):
    from . import hazard
    path = Path(__file__).resolve().parent.parent / "data" / "raw" / f"fhsz_{a.region}.geojson"
    if not path.exists():
        print(f"no hazard zones for {a.region}: expected {path}")
        return
    allh, single = hazard.tally(_db(a.region), hazard.load(path))
    rows = [(z, allh[z], single[z]) for z in hazard.ORDER + ["Outside mapped zones"] if allh[z]]
    if _out([{"zone": z, "homes": h, "single_route_homes": s} for z, h, s in rows], a.json):
        return
    print(f"{'zone':<22}{'homes':>8}{'one way out':>13}{'share':>8}")
    for z, h, s in rows:
        print(f"{z:<22}{h:>8,}{s:>13,}{s / h:>8.1%}")
    print("Zones: CAL FIRE LRA Fire Hazard Severity Zones (2025). A road takes the zone at its midpoint.")


def cmd_fire(a):
    r = Q.fire(_db(a.region), a.lat, a.lon, a.radius)
    if _out(r, a.json):
        return
    print(f"Fire {a.radius * 2:.0f} m across at {a.lat}, {a.lon}: {r['roads_burned']} roads burn, "
          f"{r['homes_in_fire']} homes on them.")
    print(f"Outside the fire, {r['homes_stranded_outside']} more homes lose every road to safety.")
    for s in r["streets_stranded"][:10]:
        print(f"  {s['street']:<32} {s['homes']:>5} homes")
    print("Rolled back: the store is unchanged.")


def cmd_top(a):
    rows = Q.top(_db(a.region), a.limit)
    if _out(rows, a.json):
        return
    print(f"{'road':>6}  {'street':<28} {'homes behind it':>16}  {'length':>7}")
    for r in rows:
        print(f"{r['road']:>6}  {r['street']:<28} {r['homes_behind_it']:>16}  {r['length_m']:>5.0f} m")


def cmd_query(a):
    db = _db(a.region)
    db.autocommit = False
    try:
        rows = list(db.execute(a.cypher))
    finally:
        db.rollback()  # read-only: nothing a query does is kept
    print(json.dumps(rows, indent=2, default=str))


def cmd_build(a):
    from . import build, compare
    from . import export_web
    build.main(["--region", a.region])
    if REGIONS[a.region]["listing"] is None:
        return  # backtest region: no city table, no browser export
    compare.run(a.region)
    export_web.export(a.region)


def cmd_compare(a):
    from . import compare
    compare.run(a.region)


def cmd_verify(a):
    from . import verify
    sys.exit(verify.main(["--region", a.region]))


def cmd_export_web(a):
    from . import export_web
    export_web.export(a.region)


def cmd_serve_mcp(a):
    from . import mcp_server
    mcp_server.serve(a.region)


def cmd_ask(a):
    from . import agent
    agent.main(" ".join(a.question), a.region)


def cmd_demo(a):
    """The five-minute judge tour: four read-only what-ifs, each shown with its command."""
    steps = [["street", "Panoramic Way"], ["close", "--road", "8439"],
             ["fire", "37.867", "-122.251"], ["top", "--limit", "5"]]
    for step in steps:
        print(f"\n$ onewayout {' '.join(step)}")
        main(["--region", a.region, *step])
    print("\nNext: onewayout verify | onewayout bench | onewayout --region paradise exits")


def cmd_bench(a):
    from . import bench
    bench.run(a.region)


def cmd_fetch(a):
    from . import fetch
    fetch.main(" ".join(a.city), a.from_file, state=a.state)


def cmd_exits(a):
    from . import ridge
    if a.region != "paradise":
        sys.exit("exits is the Camp Fire backtest: run it as  onewayout --region paradise exits")
    ridge.run(_db(a.region))


def cmd_push_neo4j(a):
    from . import push_neo4j
    push_neo4j.main(a.region, a.wipe)


def load_dotenv(*dirs):
    """Fill os.environ from KEY=VALUE lines of the first .env found in dirs.

    README and .env.example tell people to put ANTHROPIC_API_KEY / NEO4J_* in .env.
    Variables already set, and empty values, are left alone.
    """
    for d in dirs:
        f = Path(d) / ".env"
        if not f.is_file():
            continue
        for line in f.read_text(encoding="utf-8-sig").splitlines():
            k, eq, v = line.partition("=")
            k, v = k.strip(), v.strip().strip("\"'")
            if eq and k and not k.startswith("#") and v:
                os.environ.setdefault(k, v)
        return


def main(argv=None):
    load_dotenv(Path.cwd(), Path(__file__).resolve().parents[1])
    ap = argparse.ArgumentParser(prog="onewayout", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--region", default="berkeley", choices=sorted(REGIONS))
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("street", help="single-route check for a street")
    p.add_argument("name"); p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_street)
    p = sub.add_parser("near", help="nearest junction to a point")
    p.add_argument("lat", type=float); p.add_argument("lon", type=float)
    p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_near)
    p = sub.add_parser("close", help="what-if road closure (rolled back)")
    p.add_argument("--road", type=int, action="append"); p.add_argument("--street")
    p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_close)
    p = sub.add_parser("fix", help="where one new connector road would free the most homes (rolled back)")
    p.add_argument("--road", type=int); p.add_argument("--limit", type=int, default=8)
    p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_fix)
    p = sub.add_parser("hazard", help="single-route homes per CAL FIRE hazard zone")
    p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_hazard)
    p = sub.add_parser("fire", help="what-if wildfire: close every road in a circle (rolled back)")
    p.add_argument("lat", type=float); p.add_argument("lon", type=float)
    p.add_argument("--radius", type=float, default=400); p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_fire)
    p = sub.add_parser("top", help="road segments that strand the most homes")
    p.add_argument("--limit", type=int, default=10); p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_top)
    p = sub.add_parser("query", help="read-only Cypher"); p.add_argument("cypher"); p.set_defaults(fn=cmd_query)
    sub.add_parser("build", help="rebuild the store").set_defaults(fn=cmd_build)
    sub.add_parser("compare", help="compare with the city's table").set_defaults(fn=cmd_compare)
    sub.add_parser("verify", help="independent NetworkX check").set_defaults(fn=cmd_verify)
    sub.add_parser("export-web", help="write web/data/<region>.json for the browser map").set_defaults(fn=cmd_export_web)
    sub.add_parser("demo", help="a 30-second tour: street, closure, fire, top roads").set_defaults(fn=cmd_demo)
    sub.add_parser("bench", help="time the what-if queries, write results/bench.md").set_defaults(fn=cmd_bench)
    sub.add_parser("serve-mcp", help="MCP server over stdio").set_defaults(fn=cmd_serve_mcp)
    p = sub.add_parser("ask", help="ask a question in plain English (Claude + the MCP tools)")
    p.add_argument("question", nargs="+"); p.set_defaults(fn=cmd_ask)
    p = sub.add_parser("fetch", help='build a store for any California city: onewayout fetch "Mill Valley"')
    p.add_argument("city", nargs="+"); p.add_argument("--from-file", help="a saved Overpass response")
    p.add_argument("--state", default="California", help="US state the city is in (default California)")
    p.set_defaults(fn=cmd_fetch)
    sub.add_parser("exits", help="Camp Fire backtest: road-disjoint routes off the Paradise ridge").set_defaults(fn=cmd_exits)
    p = sub.add_parser("push-neo4j", help="copy the store into Neo4j / AuraDB (NEO4J_URI, NEO4J_PASSWORD)")
    p.add_argument("--wipe", action="store_true", help="first remove what an earlier push wrote")
    p.set_defaults(fn=cmd_push_neo4j)

    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
