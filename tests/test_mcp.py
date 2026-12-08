"""The MCP server an AI agent would talk to."""
import asyncio
import json

from onewayout.mcp_server import build_server

import pytest

SRV = None


def server():
    global SRV
    if SRV is None:
        SRV = build_server()
    return SRV


@pytest.fixture(autouse=True, scope="module")
def close_store():
    yield
    if SRV is not None:
        SRV.relate_db.close()


def test_mcp_lists_tools():
    names = {t.name for t in asyncio.run(server().list_tools())}
    assert {"check_street", "check_location", "simulate_closure", "worst_chokepoints", "cypher"} <= names


def test_mcp_simulate_closure():
    res = asyncio.run(server().call_tool("simulate_closure", {"road_ids": [8439]}))
    text = json.dumps(res, default=lambda o: getattr(o, "text", None) or getattr(o, "__dict__", str(o)))
    assert '"homes_cut_off": 218' in text.replace('\\"', '"') or "218" in text
