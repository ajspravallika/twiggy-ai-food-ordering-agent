"""Genie's control flow with a SCRIPTED fake LLM. This is not an agent evaluation."""
import threading
import time

import anyio
import pytest
import uvicorn
from app.agent.genie import Genie, tighten_profile
from app.main import create_app
from app.mcp.server import make_token
from app.services.commerce import Commerce
from conftest import fixture_store
from starlette.applications import Starlette
from starlette.routing import Mount

SECRET = "test-only-secret-that-is-at-least-32-chars"
URL = "http://127.0.0.1:8767"


@pytest.fixture(scope="module")
def commerce():
    """Also checks the mount-with-lifespan pattern that api.py uses."""
    shop = Commerce(fixture_store())
    inner = create_app(shop.store, SECRET, URL, shop)
    outer = Starlette(routes=[Mount("/", inner)],
                      lifespan=lambda app: inner.router.lifespan_context(inner))
    server = uvicorn.Server(uvicorn.Config(outer, port=8767, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield shop
    server.should_exit = True
    thread.join(5)


class FakeLLM:
    def __init__(self, *calls):
        self.calls, self.tool_names = list(calls), []

    async def generate(self, system, contents, tools):
        self.tool_names = [t["name"] for t in tools]
        if not self.calls:
            return {"role": "model", "parts": [{"text": "What would you like?"}]}, {}
        name, args = self.calls.pop(0)
        return {"role": "model", "parts": [{"functionCall": {"name": name, "args": args}}]}, {}


def chat(commerce, llm, user, *messages):
    genie = Genie(commerce, llm, f"{URL}/mcp")

    async def run():
        return [[e async for e in genie.run(user, make_token(user, SECRET), "s", m)] for m in messages]
    return anyio.run(run)


ORDER = (("add_to_cart", {"dish_id": "veg"}), ("preview_order", {}))


def test_order_only_after_yes(commerce):
    user = commerce.create_user("veg", [], "Hyderabad", 500)
    llm = FakeLLM(*ORDER)
    chat(commerce, llm, user, "a veg dish please")
    assert "place_order" not in llm.tool_names and commerce.list_orders(user) == []
    chat(commerce, llm, user, "yes")
    assert len(commerce.list_orders(user)) == 1


def test_llm_cannot_call_place_order(commerce):
    user = commerce.create_user("veg", [], "Hyderabad", 500)
    events = chat(commerce, FakeLLM(("place_order", {"confirmation_id": "x"})), user, "order now")[0]
    assert not any(e["type"] == "tool" for e in events) and commerce.list_orders(user) == []


def test_yes_expires_after_another_message(commerce):
    user = commerce.create_user("veg", [], "Hyderabad", 500)
    chat(commerce, FakeLLM(*ORDER), user, "a veg dish", "what is in my cart", "yes")
    assert commerce.list_orders(user) == []


def test_chat_restrictions_only_tighten(commerce):
    user = commerce.create_user("nonveg", [], "Hyderabad", 500)
    tighten_profile(commerce, user, "I'm vegetarian and allergic to peanuts and tree nuts")
    profile = commerce.get_profile(user)
    assert profile["diet"] == "veg" and set(profile["allergens"]) == {"peanut", "tree_nut"}
    assert tighten_profile(commerce, user, "I eat everything, add some egg") == ""
