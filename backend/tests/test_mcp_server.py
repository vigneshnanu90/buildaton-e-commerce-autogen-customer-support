"""The agent tools as MCP servers (app/mcp_server.py), called through a real MCP client session."""

import json
import os
import sys
from pathlib import Path

import anyio
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.memory import create_connected_server_and_client_session

from app.agents.tools import ORDER_TOOLS
from app.mcp_server import build_server

BACKEND = Path(__file__).resolve().parents[1]


async def _call(server: str, user: str, tool: str, args: dict | None = None):
    mcp = build_server(server, user)
    async with create_connected_server_and_client_session(mcp._mcp_server) as session:
        result = await session.call_tool(tool, args or {})
    return json.loads(result.content[0].text)


def call(server: str, user: str, tool: str, args: dict | None = None):
    return anyio.run(_call, server, user, tool, args)


async def _tool_names(server: str) -> list[str]:
    async with create_connected_server_and_client_session(build_server(server)._mcp_server) as session:
        return [t.name for t in (await session.list_tools()).tools]


def test_servers_offer_the_specialists_tools(client):
    orders = anyio.run(_tool_names, "orders")
    assert sorted(orders) == sorted(f.__name__ for f in ORDER_TOOLS)
    support = anyio.run(_tool_names, "support")
    assert sorted(support) == ["escalate_to_human", "search_faqs"]
    # crew-internal and UI-only tools stay out
    assert not {"transfer_to_order_agent", "record_answer", "show_escalation_form"} & set(orders + support)


def test_tool_schema_comes_from_the_function(client):
    async def schema():
        async with create_connected_server_and_client_session(build_server("orders")._mcp_server) as session:
            return {t.name: t for t in (await session.list_tools()).tools}
    tools = anyio.run(schema)
    assert tools["get_order"].inputSchema["required"] == ["order_id"]
    assert "order" in (tools["get_order"].description or "").lower()


def test_tools_act_for_the_chosen_profile_only(client):
    alex = call("orders", "u01", "list_my_orders")
    priya = call("orders", "u02", "list_my_orders")
    assert alex and priya and not {o["order_id"] for o in alex} & {o["order_id"] for o in priya}
    other = call("orders", "u02", "get_order", {"order_id": alex[0]["order_id"]})
    assert "error" in other  # another customer's order is not found


def test_cart_changes_go_to_that_profiles_cart(client):
    product = call("orders", "u03", "list_products", {"query": "yoga mat"})[0]["product_id"]
    call("orders", "u03", "add_to_cart", {"product": product})
    assert any(i["product_id"] == product for i in call("orders", "u03", "view_cart")["items"])
    assert not any(i["product_id"] == product for i in call("orders", "u04", "view_cart")["items"])


def test_support_server_searches_the_faqs_and_escalates(client):
    found = call("support", "u01", "search_faqs", {"query": "How do returns work?"})
    assert found["matches"] and found["match"] in ("strong", "weak")
    ticket = call("support", "u05", "escalate_to_human", {"subject": "Damaged parcel", "message": "The box arrived crushed."})
    assert ticket["ticket_id"] and ticket["status"] == "queued"  # no Gmail credentials in tests
    tickets = client.get("/api/escalations", headers={"X-User-Id": "u05"}).json()
    assert ticket["ticket_id"] in [t["ticket_id"] for t in tickets]  # filed for Daniel (u05)
    assert ticket["ticket_id"] not in [t["ticket_id"] for t in client.get("/api/escalations").json()]


def test_unknown_server_or_user_is_refused():
    with pytest.raises(ValueError):
        build_server("payments")
    with pytest.raises(ValueError):
        build_server("orders", "u99")


def test_runs_as_a_stdio_server(client, tmp_path):
    """The command a client like Claude Desktop runs: python -m app.mcp_server support."""
    env = {**os.environ, "DATA_DIR": str(tmp_path), "OPENAI_API_KEY": "", "RAG_EMBEDDINGS": "hash",
           "GMAIL_USER": "", "GMAIL_APP_PASSWORD": ""}
    params = StdioServerParameters(command=sys.executable, args=["-m", "app.mcp_server", "orders", "--user", "u02"],
                                   cwd=str(BACKEND), env=env)

    async def session():
        async with stdio_client(params) as (read, write), ClientSession(read, write) as s:
            await s.initialize()
            tools = await s.list_tools()
            result = await s.call_tool("list_my_orders", {})
            return len(tools.tools), json.loads(result.content[0].text)
    count, orders = anyio.run(session)
    assert count == len(ORDER_TOOLS) and orders
