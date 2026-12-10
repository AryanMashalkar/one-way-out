import os

from onewayout.cli import load_dotenv


def test_dotenv_fills_missing_keeps_existing_skips_empty(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text(
        "# comment\nNEO4J_URI=\"neo4j+s://x.example\"\nNEO4J_PASSWORD=pw\n"
        "ANTHROPIC_API_KEY=\nOWO_KEEP=from-file\n", encoding="utf-8")
    for k in ("NEO4J_URI", "NEO4J_PASSWORD", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("OWO_KEEP", "from-shell")
    load_dotenv(tmp_path)
    assert os.environ["NEO4J_URI"] == "neo4j+s://x.example"
    assert os.environ["NEO4J_PASSWORD"] == "pw"
    assert "ANTHROPIC_API_KEY" not in os.environ
    assert os.environ["OWO_KEEP"] == "from-shell"
    monkeypatch.delenv("NEO4J_URI"); monkeypatch.delenv("NEO4J_PASSWORD")
