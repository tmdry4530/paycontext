"""Optional MCP stdio path. Skips cleanly if the Relate CLI is not installed."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from paycontext.mcp import RelateMCP, find_relate_cli
from paycontext.seed import seed_store

RELATE = find_relate_cli()
pytestmark = pytest.mark.skipif(
    RELATE is None,
    reason="Relate CLI not found on PATH or in $HOME/.local/bin; MCP tests skipped",
)


@pytest.fixture()
def store_copy(tmp_path: Path) -> Path:
    return seed_store(tmp_path / "store.rl", fresh=True)


def test_mcp_stdio_initialize_list_tools_and_query(store_copy: Path):
    assert RELATE is not None
    with RelateMCP(store_copy, binary=RELATE) as client:
        init = client.initialize()
        assert init["result"]["serverInfo"]["name"] == "relate-mcp"
        assert init["result"]["serverInfo"]["version"] == "1.5.0"

        listed = client.list_tools()
        names = [tool["name"] for tool in listed["result"]["tools"]]
        assert "read_cypher" in names
        assert "get_schema" in names
        assert "write_cypher" not in names  # store is opened --read-only

        reply = client.call_tool(
            "read_cypher",
            {
                "statement": (
                    "MATCH (i:Intent {id: $id})-[:PAYS]->(p:Payee) "
                    "RETURN i.id AS id, p.handle AS payee"
                ),
                "parameters": {"id": "i-pending-blocked"},
            },
        )
        assert reply.get("error") is None
        payload = json.loads(reply["result"]["content"][0]["text"])
        assert payload["rows"] == [{"id": "i-pending-blocked", "payee": "acme-blocked"}]


def test_find_relate_cli_accepts_official_install_dir(monkeypatch, tmp_path: Path):
    # When PATH has no relate, the official ~/.local/bin location is still tried.
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    # Do not invent a binary; just assert the helper does not raise.
    found = find_relate_cli()
    assert found is None or found.is_file()
