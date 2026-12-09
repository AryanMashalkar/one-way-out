"""push-neo4j against a real Neo4j. Skipped unless NEO4J_URI and NEO4J_PASSWORD
are set, e.g. after
    docker run -d -p 7687:7687 -e NEO4J_AUTH=neo4j/testtest123 neo4j:5-community
It writes into that database, so point it at a scratch instance."""
import os

import pytest

pytest.importorskip("neo4j")
pytestmark = pytest.mark.skipif(not (os.environ.get("NEO4J_URI") and os.environ.get("NEO4J_PASSWORD")),
                                reason="needs a scratch Neo4j (NEO4J_URI, NEO4J_PASSWORD)")


def test_push_gives_the_same_answers_in_neo4j():
    from onewayout.push_neo4j import push
    r = push(os.environ["NEO4J_URI"], os.environ.get("NEO4J_USERNAME", "neo4j"),
             os.environ["NEO4J_PASSWORD"], wipe=True, out=open(os.devnull, "w"))
    assert (r["neo4j_nodes"], r["neo4j_relationships"]) == (r["nodes"], r["relationships"])
    assert r["parity"]
