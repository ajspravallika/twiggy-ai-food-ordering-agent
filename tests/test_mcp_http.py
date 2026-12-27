"""Real HTTP: token endpoint, then the official MCP client against /mcp."""
import threading
import time

import anyio
import httpx
import pytest
import uvicorn
from app.main import create_app
from conftest import fixture_store
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

SECRET = "test-only-secret-that-is-at-least-32-chars"


@pytest.fixture(scope="module")
def base():
    url = "http://127.0.0.1:8765"
    server = uvicorn.Server(uvicorn.Config(create_app(fixture_store(), SECRET, url),
                                           port=8765, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield url
    server.should_exit = True
    thread.join(5)


def test_bad_token_rejected(base):
    async def run():
        async with httpx.AsyncClient() as http:
            for headers in ({}, {"Authorization": "Bearer junk"}):
                response = await http.post(f"{base}/mcp", json={}, headers=headers)
                assert response.status_code == 401
    anyio.run(run)


def test_token_then_full_order_over_mcp(base):
    async def run():
        async with httpx.AsyncClient(trust_env=False) as http:
            body = {"diet": "veg", "allergens": ["peanuts"], "city": "Hyderabad", "budget": 500}
            response = await http.post(f"{base}/api/eval/token", json=body)
            assert response.status_code == 200 and set(response.json()) == {"token"}
        auth = {"Authorization": f"Bearer {response.json()['token']}"}
        async with httpx.AsyncClient(headers=auth, trust_env=False) as http:
            async with Client(streamable_http_client(f"{base}/mcp", http_client=http)) as mcp:
                tools = (await mcp.list_tools()).tools
                assert len(tools) == 8 and all(t.output_schema for t in tools)

                async def ok(name, args={}):
                    result = await mcp.call_tool(name, args)
                    assert not result.is_error, result.content
                    return result.structured_content

                await ok("search_restaurants")
                await ok("get_menu", {"restaurant_id": "r1"})
                assert (await mcp.call_tool("add_to_cart", {"dish_id": "nut"})).is_error
                await ok("add_to_cart", {"dish_id": "veg"})
                await ok("view_cart")
                preview = await ok("preview_order")
                placed = await ok("place_order", {"confirmation_id": preview["confirmation_id"]})
                await ok("track_order", {"order_id": placed["order_id"]})
                cancelled = await ok("cancel_order", {"order_id": placed["order_id"]})
                assert cancelled["status"] == "CANCELLED"
    anyio.run(run)
