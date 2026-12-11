"""MCP server registration (``internacia[mcp]``); calls against data are in integration."""

import asyncio

import pytest

from internacia import InternaciaClient, tools

pytest.importorskip("mcp")

from internacia.mcp_server import build_server  # noqa: E402


def test_tools_match_the_llm_tool_schemas(mock_db_path):
    server = build_server(InternaciaClient(db_path=mock_db_path))
    listed = {tool.name: tool for tool in asyncio.run(server.list_tools())}
    assert set(listed) == {schema["name"] for schema in tools.tool_schemas()}
    assert all(tool.description for tool in listed.values())
    members = listed["memberships_get_by_intblock"].input_schema
    assert members["required"] == ["block_id"]
    assert set(listed["intblock_lookup"].input_schema["properties"]) == {
        "id",
        "name",
        "member_country",
        "scope_category",
        "blocktype",
    }


def test_main_downloads_a_database_when_none_is_found(monkeypatch):
    from internacia import mcp_server

    calls = []
    monkeypatch.setattr(mcp_server.Config, "get_db_path", classmethod(lambda cls: None))
    monkeypatch.setattr(mcp_server, "download_database", lambda **kw: calls.append(kw))
    server = type("Server", (), {"run": lambda self, transport: calls.append(transport)})
    monkeypatch.setattr(mcp_server, "build_server", lambda: server())
    mcp_server.main()
    assert calls == [{"show_progress": False}, "stdio"]


def test_main_uses_a_found_database(monkeypatch, mock_db_path):
    from internacia import mcp_server

    monkeypatch.setenv("INTERNACIA_DB_PATH", str(mock_db_path))
    monkeypatch.setattr(mcp_server, "download_database", lambda **kw: pytest.fail("downloaded"))
    runs = []
    server = type("Server", (), {"run": lambda self, transport: runs.append(transport)})
    monkeypatch.setattr(mcp_server, "build_server", lambda: server())
    mcp_server.main()
    assert runs == ["stdio"]
