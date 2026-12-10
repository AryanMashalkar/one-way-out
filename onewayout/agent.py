"""Ask the evacuation graph a question in plain English.

    onewayout ask "If Dwight Way closes, which streets lose their only way out?"

This is a small AI agent. It starts the One Way Out MCP server (the same one
Claude Code or Cursor would use), hands its tools to Claude, and lets Claude
call them until it can answer. Every number in the answer comes from a tool
call against the Relate store, and the agent prints each call as it happens so
you can see where the answer came from.

Needs an Anthropic credential: `ant auth login`, or ANTHROPIC_API_KEY in the
environment (see .env.example). Nothing else in the project needs one.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys

SYSTEM = (
    "You answer questions about evacuation routes in Berkeley, California, using only "
    "the One Way Out tools, which read a Relate graph of the road network built from "
    "OpenStreetMap and the City of Berkeley's SB 99 single-route table. Call tools to "
    "get facts; never estimate numbers yourself. Name the streets and give the home "
    "counts the tools return. Answer in a few short paragraphs of plain prose for a "
    "resident or a city planner, no tables. End with one line saying this is a planning "
    "aid, not an evacuation order."
)

MODEL = os.environ.get("ONEWAYOUT_MODEL", "claude-opus-5-5")


def _short(obj, n=160):
    s = json.dumps(obj, default=str)
    return s if len(s) <= n else s[: n - 1] + "…"


async def ask(question: str, region: str = "berkeley", out=sys.stdout) -> str:
    try:
        from anthropic import AsyncAnthropic
        from anthropic.lib.tools.mcp import async_mcp_tool
    except ImportError:
        sys.exit("The agent needs the Anthropic SDK: pip install -e '.[agent]'")
    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "onewayout.cli", "--region", region, "serve-mcp"],
    )
    client = AsyncAnthropic()
    answer = ""
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            tools = [async_mcp_tool(t, session) for t in listed.tools]
            runner = client.beta.messages.tool_runner(
                model=MODEL,
                max_tokens=16000,
                system=SYSTEM,
                tools=tools,
                messages=[{"role": "user", "content": question}],
                max_iterations=12,
            )
            async for message in runner:
                for block in message.content:
                    if block.type == "tool_use":
                        print(f"  → {block.name} {_short(block.input)}", file=out, flush=True)
                    elif block.type == "text" and message.stop_reason != "tool_use":
                        answer += block.text
            if message.stop_reason not in ("end_turn", "stop_sequence"):
                answer += f"\n\n(Stopped early: {message.stop_reason}.)"
    return answer.strip()


def main(question: str, region: str = "berkeley") -> None:
    try:  # fail before the header, not after it
        import anthropic  # noqa: F401
    except ImportError:
        sys.exit("The agent needs the Anthropic SDK: pip install -e '.[agent]'")
    # Windows pipes default to cp1252, which cannot print the arrow in tool-call lines.
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"Asking {MODEL}, with the One Way Out MCP tools:\n", flush=True)
    text = asyncio.run(ask(question, region))
    print("\n" + text)
