"""The command line, run the way a judge would run it."""
import json
import subprocess
import sys


def test_cli_json():
    out = subprocess.run([sys.executable, "-m", "onewayout.cli", "close", "--road", "8439", "--json"],
                         capture_output=True, text=True, check=True)
    assert json.loads(out.stdout)["homes_cut_off"] == 218


def test_cli_query_is_rolled_back():
    subprocess.run([sys.executable, "-m", "onewayout.cli", "query", "MATCH ()-[r:ROAD {id: 8439}]->() DELETE r"],
                   capture_output=True, text=True)
    out = subprocess.run([sys.executable, "-m", "onewayout.cli", "close", "--road", "8439", "--json"],
                         capture_output=True, text=True, check=True)
    assert json.loads(out.stdout)["homes_cut_off"] == 218
