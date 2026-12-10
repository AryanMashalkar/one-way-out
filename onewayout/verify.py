"""Independent check: recompute the only-way-out roads with NetworkX, from the
raw OpenStreetMap extract, and compare with what Relate stored.

    python -m onewayout.verify --region berkeley

NetworkX never reads the Relate store's answers. It rebuilds the network from
the same extract, finds bridges with a different algorithm (Tarjan-style chain
decomposition), and counts homes behind each one. The script fails if a single
road or a single home count disagrees.
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys

import networkx as nx
import relate

from .build import REGIONS
from .network import ARTERIAL, attach_homes, build_network, load_extract


def networkx_answer(region):
    cfg = REGIONS[region]
    net = build_network(load_extract(cfg["roads"]))
    with gzip.open(cfg["buildings"], "rt", encoding="utf-8") as fh:
        buildings = json.load(fh)["B"]
    with gzip.open(cfg["nonresidential"], "rt", encoding="utf-8") as fh:
        areas = json.load(fh)["areas"]
    attach_homes(net, buildings, areas)
    g = nx.MultiGraph()
    for r in net.roads:
        g.add_edge(r["a"], r["b"], key=r["id"], id=r["id"], homes=r["homes"], arterial=r["highway"] in ARTERIAL)
    for j in net.junctions.values():
        if j["safe"]:
            g.add_edge(j["id"], "SAFE", key=f"exit-{j['id']}", id=None, homes=0, arterial=True)

    # In a multigraph, a road duplicated by a parallel road is not a bridge.
    simple = nx.Graph()
    count = {}
    for u, v, d in g.edges(data=True):
        k = frozenset((u, v))
        count[k] = count.get(k, 0) + 1
        simple.add_edge(u, v)
    bridges = {frozenset(e) for e in nx.bridges(simple) if count[frozenset(e)] == 1}

    answer = {}
    for u, v, d in g.edges(data=True):
        if d["id"] is None or d["arterial"] or frozenset((u, v)) not in bridges:
            continue
        h = g.copy()
        h.remove_edge(u, v, key=d["id"])
        dead = v if nx.has_path(h, u, "SAFE") else u
        if dead == "SAFE" or not nx.has_path(h, u, "SAFE") and not nx.has_path(h, v, "SAFE"):
            continue
        comp = nx.node_connected_component(h, dead)
        homes = d["homes"] + sum(e["homes"] for _, _, e in h.subgraph(comp).edges(data=True))
        answer[d["id"]] = homes
    return answer


def relate_answer(region):
    db = relate.connect(str(REGIONS[region]["store"]), read_only=True)
    rows = db.execute("MATCH ()-[r:ROAD {bridge: true}]->() RETURN r.id AS id, r.trapped_homes AS homes")
    out = {r["id"]: r["homes"] for r in rows}
    db.close()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--region", default="berkeley", choices=sorted(REGIONS))
    args = ap.parse_args(argv)
    nxa, rla = networkx_answer(args.region), relate_answer(args.region)
    only_nx, only_rl = set(nxa) - set(rla), set(rla) - set(nxa)
    mismatched = [k for k in set(nxa) & set(rla) if nxa[k] != rla[k]]
    print(f"NetworkX: {len(nxa):,} only-way-out roads, {sum(nxa.values()):,} home-closures")
    print(f"Relate:   {len(rla):,} only-way-out roads, {sum(rla.values()):,} home-closures")
    print(f"roads only NetworkX found: {len(only_nx)}; only Relate found: {len(only_rl)}; "
          f"home counts that differ: {len(mismatched)}")
    ok = not (only_nx or only_rl or mismatched)
    print("AGREE: every road and every home count matches" if ok else "DISAGREE")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
