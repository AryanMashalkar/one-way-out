"""Ask Gemini about the graph through Neo4j's OFFICIAL MCP server (mcp-neo4j-cypher), against AuraDB.

    # use a separate venv: mcp-neo4j-cypher needs mcp<1.23, One Way Out needs mcp>=2
    pip install mcp-neo4j-cypher google-genai
    export NEO4J_URI=... NEO4J_USERNAME=... NEO4J_PASSWORD=... NEO4J_DATABASE=... GEMINI_API_KEY=...
    python scripts/neo4j_official_mcp.py "How many homes are behind Panoramic Way's one road out?"

The server runs read-only, so the model can only read. It has to find the answer in the
pushed graph (Junction, ROAD, Street) with Cypher it writes itself.
"""
import asyncio, json, os, shutil, sys

from google import genai
from google.genai import types
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

SYSTEM = ("You answer questions about evacuation routes using only the Neo4j MCP tools. The graph has "
          "(:Street {key,name})-[:TOUCHES]->(:Junction) and (:Junction)-[:ROAD {name, homes, single_route, "
          "outlet, outlet_homes, trapped_homes, bridge}]-(:Junction). ROAD.outlet_homes is the number of homes whose only way out is that "
          "road; CityListing.parcels is the City of Berkeley's own parcel count, a different number. First read the schema, then write read-only Cypher. "
          "Never guess a number. Name the street and the count you got. Plain prose, three sentences at most.")


async def main(question):
    exe = shutil.which("mcp-neo4j-cypher") or os.path.join(os.path.dirname(sys.executable), "mcp-neo4j-cypher")
    env = {k: os.environ[k] for k in ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "NEO4J_DATABASE") if k in os.environ}
    env.update(PATH=os.environ.get("PATH", ""), SYSTEMROOT=os.environ.get("SYSTEMROOT", ""), PYTHONIOENCODING="utf-8")
    server = StdioServerParameters(command=exe, args=["--read-only"], env=env)
    async with stdio_client(server) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            print("official server tools:", ", ".join(t.name for t in (await s.list_tools()).tools))

            # google-genai cannot read one of the server's tool schemas (a bare `true`), so the two
            # tools it needs are exposed as plain functions that forward to the server over MCP.
            async def get_neo4j_schema() -> str:
                """Read the graph schema: labels, properties, relationship types."""
                res = await s.call_tool("get_neo4j_schema", {})
                return "".join(c.text for c in res.content if hasattr(c, "text"))

            async def read_neo4j_cypher(query: str) -> str:
                """Run one read-only Cypher query and return the rows as JSON."""
                res = await s.call_tool("read_neo4j_cypher", {"query": query})
                return "".join(c.text for c in res.content if hasattr(c, "text"))

            resp = await genai.Client().aio.models.generate_content(
                model=os.environ.get("ONEWAYOUT_MODEL", "gemini-3.5-flash"), contents=question,
                config=types.GenerateContentConfig(system_instruction=SYSTEM, tools=[get_neo4j_schema, read_neo4j_cypher]))
    for c in resp.automatic_function_calling_history or []:
        for p in c.parts or []:
            if p.function_call:
                print("  ->", p.function_call.name, json.dumps(dict(p.function_call.args or {}), default=str)[:230])
    print(resp.text.strip())


if __name__ == "__main__":
    asyncio.run(main(" ".join(sys.argv[1:]) or "How many homes are behind Panoramic Way's one road out?"))
