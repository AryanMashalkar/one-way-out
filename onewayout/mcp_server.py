"""MCP server: lets an AI agent (Claude Code, Cursor, Codex...) ask the
evacuation graph questions and get answers it can cite.

    onewayout serve-mcp            # stdio

Every tool returns the road ids and street names behind its answer, so an
agent can quote the path instead of guessing. Writes are never kept: the
what-if tool rolls back, and `cypher` runs inside a transaction that is
always rolled back.
"""
from __future__ import annotations

import relate
from mcp.server.mcpserver import MCPServer

from . import queries as Q
from .connect import connector
from .build import REGIONS

INSTRUCTIONS = (
    "Answers come from a Relate graph of the road network, built from OpenStreetMap, "
    "with the City of Berkeley's SB 99 single-route table loaded beside it. A road marked "
    "'only way out' is a segment whose closure cuts homes off from every through road. "
    "Cite road ids and street names from tool results. This is a planning aid, not an "
    "evacuation order: in an emergency, follow official instructions."
)


def build_server(region="berkeley"):
    # Relate connections are thread-affine, so every tool is async and runs on the
    # event-loop thread that opened this connection.
    db = relate.connect(str(REGIONS[region]["store"]), read_only=True)
    srv = MCPServer("one-way-out", instructions=INSTRUCTIONS)

    @srv.tool(description="Is any stretch of this street single-route? Returns its only way out, "
                          "the homes that depend on it, the route out, and the city's SB 99 rows.")
    async def check_street(name: str) -> dict:
        return Q.street(db, name)

    @srv.tool(description="Nearest road junction to a latitude/longitude (point index), whether it "
                          "has one way out, and its shortest route to a through road.")
    async def check_location(latitude: float, longitude: float) -> dict:
        return Q.near(db, latitude, longitude)

    @srv.tool(description="What if these roads were closed (fire, crash, fallen tree)? Give road ids "
                          "or a street name. Returns homes and streets cut off. Rolled back.")
    async def simulate_closure(road_ids: list[int] | None = None, street: str | None = None) -> dict:
        return Q.close(db, road_ids=road_ids, street_name=street)

    @srv.tool(description="What if a wildfire starts here? Closes every road within radius_m of the "
                          "point (found through the point index) and returns the homes inside the fire "
                          "and the homes outside it that lose every route to safety. Rolled back.")
    async def simulate_fire(latitude: float, longitude: float, radius_m: float = 400) -> dict:
        return Q.fire(db, latitude, longitude, radius_m)

    @srv.tool(description="Where one new connector road would free the most homes behind a chokepoint road: "
                          "the shortest link from the cut-off pocket to the rest of the network, tried in a "
                          "transaction and rolled back. A straight line between junctions, not a design.")
    async def suggest_connector(road_id: int) -> dict:
        return connector(db, road_id)

    @srv.tool(description="The road segments whose single closure strands the most homes.")
    async def worst_chokepoints(limit: int = 10) -> list:
        return Q.top(db, limit)

    @srv.tool(description="Read-only Cypher over the graph. Labels: Junction(location point, safe), "
                          "ROAD(id, name, homes, bridge, trapped_homes, single_route, outlet), Street, "
                          "CityListing(zone, street, parcels)-[:NAMES]->Street, Safe. Always rolled back.")
    async def cypher(query: str) -> list:
        db.autocommit = False
        try:
            return [dict(r) for r in db.execute(query)][:200]
        finally:
            db.rollback()
            db.autocommit = True

    srv.relate_db = db  # so a host or a test can close it
    return srv


def serve(region="berkeley"):
    build_server(region).run("stdio")


if __name__ == "__main__":
    serve()
