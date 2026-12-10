"""The `onewayout ask` agent, run end to end against a stand-in for the
Anthropic API (no key needed). The stand-in asks for one tool call, then
answers with the number it got back, so this checks the whole loop: MCP server
started over stdio, tools handed to the model, the call run against the Relate
store, and the result sent back."""
import asyncio
import io
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

pytest.importorskip("anthropic")


def _msg(content, stop):
    return {"id": "msg_test", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
            "content": content, "stop_reason": stop, "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1}}


class FakeClaude(BaseHTTPRequestHandler):
    seen = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        FakeClaude.seen.append(body)
        last = body["messages"][-1]
        if last["role"] == "user" and isinstance(last["content"], str):
            reply = _msg([{"type": "tool_use", "id": "toolu_1", "name": "simulate_fire",
                           "input": {"latitude": 37.867, "longitude": -122.251}}], "tool_use")
        else:
            result = last["content"][0]["content"]
            text = result[0]["text"] if isinstance(result, list) else result
            n = json.loads(text)["homes_stranded_outside"]
            reply = _msg([{"type": "text", "text": f"{n} homes outside the fire are cut off."}], "end_turn")
        data = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


def test_ask_runs_the_tool_loop(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), FakeClaude)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("ANTHROPIC_BASE_URL", f"http://127.0.0.1:{srv.server_port}")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    from onewayout import agent

    log = io.StringIO()
    answer = asyncio.run(agent.ask("What if a fire starts below Panoramic Hill?", out=log))
    srv.shutdown()

    assert "simulate_fire" in log.getvalue()
    assert answer == "121 homes outside the fire are cut off."
    tools = {t["name"] for t in FakeClaude.seen[0]["tools"]}
    assert {"check_street", "simulate_closure", "simulate_fire", "cypher"} <= tools
    assert FakeClaude.seen[0]["model"] == agent.MODEL


def test_missing_sdk_fails_before_the_header(monkeypatch, capsys):
    import sys

    import pytest

    from onewayout import agent
    monkeypatch.setitem(sys.modules, "anthropic", None)
    with pytest.raises(SystemExit) as e:
        agent.main("hi")
    assert "pip install" in str(e.value)
    assert "Asking" not in capsys.readouterr().out


def test_gemini_is_picked_only_when_asked_or_when_it_is_the_only_key(monkeypatch):
    from onewayout import agent
    for k in ("ONEWAYOUT_PROVIDER", "GEMINI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert not agent._gemini()
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    assert agent._gemini()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "y")
    assert not agent._gemini()
    monkeypatch.setenv("ONEWAYOUT_PROVIDER", "gemini")
    assert agent._gemini()
