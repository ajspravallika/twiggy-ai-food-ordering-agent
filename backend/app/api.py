"""FastAPI REST API and Genie chat (SSE). /mcp, /health and /api/eval/token are mounted from main.py."""
import json
import os
from contextlib import asynccontextmanager

import jwt
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app.agent.genie import Genie
from app.agent.llm import GeminiLLM
from app.guardrails.rules import GuardrailError
from app.main import create_app
from app.mcp.server import make_token
from app.services.commerce import Commerce

EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class Register(BaseModel):
    email: str = Field(pattern=EMAIL)
    password: str = Field(min_length=8, max_length=128)
    diet: str = "nonveg"
    allergens: list[str] = []
    city: str
    budget: float = Field(500, gt=0)
    address: str = ""


class Login(BaseModel):
    email: str
    password: str


class Profile(BaseModel):
    diet: str | None = None
    allergens: list[str] | None = None
    city: str | None = None
    budget: float | None = Field(None, gt=0)
    address: str | None = None
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)


class CartItem(BaseModel):
    dish_id: str
    quantity: int = Field(1, ge=1, le=20)


class Quantity(BaseModel):
    quantity: int = Field(ge=0, le=20)


class Confirm(BaseModel):
    confirmation_id: str


class Chat(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    session_id: str = Field("default", max_length=64)


def create_api(store, secret: str, public_url: str, internal_url: str):
    commerce = Commerce(store, enforce_hours=os.environ.get("ENFORCE_OPEN_HOURS") == "true")
    mcp_app = create_app(store, secret, public_url, commerce)
    key = os.environ.get("GEMINI_API_KEY")
    genie = Genie(commerce, GeminiLLM(key, os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")),
                  f"{internal_url}/mcp") if key else None

    @asynccontextmanager
    async def lifespan(app):
        async with mcp_app.router.lifespan_context(mcp_app):
            yield

    app = FastAPI(title="Twiggy API", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_methods=["*"], allow_headers=["*"],
                       allow_origins=os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173").split(","))

    @app.exception_handler(GuardrailError)
    def guardrail_error(request: Request, error: GuardrailError):
        status = {"NOT_FOUND": 404, "BAD_LOGIN": 401, "UNKNOWN_USER": 401}.get(error.code, 400)
        return JSONResponse({"error": str(error), "code": error.code}, status_code=status)

    bearer = HTTPBearer()

    def auth(credentials: HTTPAuthorizationCredentials = Depends(bearer)) -> tuple[str, str]:
        try:
            data = jwt.decode(credentials.credentials, secret, algorithms=["HS256"],
                              options={"require": ["sub", "exp"]})
        except jwt.PyJWTError:
            raise HTTPException(401, "Invalid or expired token")
        return data["sub"], credentials.credentials

    def current_user(identity=Depends(auth)) -> str:
        return identity[0]

    @app.post("/api/auth/register")
    def register(body: Register):
        user_id = commerce.create_user(**body.model_dump())
        return {"token": make_token(user_id, secret)}

    @app.post("/api/auth/login")
    def login(body: Login):
        return {"token": make_token(commerce.login(body.email, body.password), secret)}

    @app.get("/api/profile")
    def profile(user=Depends(current_user)):
        return commerce.get_profile(user)

    @app.put("/api/profile")
    def update_profile(body: Profile, user=Depends(current_user)):
        return commerce.update_profile(user, body.model_dump(exclude_unset=True))

    @app.get("/api/restaurants")
    def restaurants(cuisine: str | None = None, veg_only: bool = False, max_price: float | None = None,
                    min_rating: float | None = None, max_eta: int | None = None,
                    open_only: bool = True, user=Depends(current_user)):
        return commerce.search_restaurants(user, cuisine, veg_only, max_price, min_rating, max_eta,
                                           open_only, 50)

    @app.get("/api/restaurants/{restaurant_id}/menu")
    def menu(restaurant_id: str, max_price: float | None = None, spice: int | None = None,
             user=Depends(current_user)):
        return commerce.get_menu(user, restaurant_id, max_price, spice)

    @app.get("/api/dishes")
    def dishes(q: str = "", max_price: float | None = None, spice: int | None = None,
               diet: str | None = None, user=Depends(current_user)):
        return commerce.search_dishes(user, q, max_price, spice, diet)

    @app.get("/api/dishes/{dish_id}")
    def dish(dish_id: str, user=Depends(current_user)):
        return commerce.get_dish(user, dish_id)

    @app.get("/api/cart")
    def cart(user=Depends(current_user)):
        return commerce.view_cart(user)

    @app.post("/api/cart/items")
    def add_item(body: CartItem, user=Depends(current_user)):
        return commerce.change_cart(user, body.dish_id, body.quantity)

    @app.put("/api/cart/items/{dish_id}")
    def set_quantity(dish_id: str, body: Quantity, user=Depends(current_user)):
        have = next((i["quantity"] for i in commerce.view_cart(user)["items"] if i["dish_id"] == dish_id), 0)
        if body.quantity == have:
            return commerce.view_cart(user)
        return commerce.change_cart(user, dish_id, body.quantity - have)

    @app.post("/api/orders/preview")
    def preview(user=Depends(current_user)):
        return commerce.preview_order(user)

    @app.post("/api/orders")
    def place(body: Confirm, user=Depends(current_user)):
        return commerce.place_order(user, body.confirmation_id)

    @app.get("/api/orders")
    def orders(user=Depends(current_user)):
        return commerce.list_orders(user)

    @app.get("/api/orders/{order_id}")
    def track(order_id: str, user=Depends(current_user)):
        return commerce.track_order(user, order_id)

    @app.post("/api/orders/{order_id}/cancel")
    def cancel(order_id: str, user=Depends(current_user)):
        return commerce.cancel_order(user, order_id)

    @app.post("/api/chat")
    async def chat(body: Chat, identity=Depends(auth)):
        if genie is None:
            raise HTTPException(503, "Genie is not configured: set GEMINI_API_KEY")
        user, token = identity
        commerce.get_profile(user)

        async def stream():
            try:
                async for event in genie.run(user, token, body.session_id, body.message):
                    if event["type"] != "usage":
                        yield f"data: {json.dumps(event)}\n\n"
            except Exception as error:
                print("chat error:", repr(error))
                yield f"data: {json.dumps({'type': 'reply', 'text': 'Genie had a problem. Please try again.'})}\n\n"

        return StreamingResponse(stream(), media_type="text/event-stream")

    app.mount("/", mcp_app)  # last, so the routes above win
    return app
