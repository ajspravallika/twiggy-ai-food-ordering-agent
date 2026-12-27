"""HTTP app: /mcp, /health and the evaluation token endpoint.

app/api.py wraps this in FastAPI and adds the REST API and Genie.
"""
import os

from starlette.requests import Request
from starlette.responses import JSONResponse

from app.guardrails.rules import GuardrailError
from app.mcp.server import build_mcp, make_token
from app.services.commerce import Commerce


def create_app(store, secret: str, public_url: str, commerce: Commerce | None = None):
    if len(secret) < 32:
        raise ValueError("JWT_SECRET must be at least 32 characters")
    commerce = commerce or Commerce(store)
    mcp = build_mcp(commerce, secret, public_url)

    @mcp.custom_route("/health", methods=["GET"])
    async def health(request: Request):
        return JSONResponse({"status": "ok"})

    @mcp.custom_route("/api/eval/token", methods=["POST"])
    async def eval_token(request: Request):
        try:
            body = await request.json()
            user_id = commerce.create_user(body["diet"], body["allergens"], body["city"], body["budget"])
        except (ValueError, KeyError, TypeError, GuardrailError) as error:
            return JSONResponse({"error": str(error)}, status_code=422)
        return JSONResponse({"token": make_token(user_id, secret)})

    # host 0.0.0.0 lets external Host headers reach the server when deployed
    return mcp.streamable_http_app(host="0.0.0.0", stateless_http=True)


def factory():
    """uvicorn app.main:factory --factory"""
    from app.api import create_api
    from app.services.store import MongoStore
    port = os.environ.get("PORT", "8000")
    public = os.environ.get("PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL") or f"http://localhost:{port}"
    return create_api(MongoStore(os.environ["MONGODB_URI"]), os.environ["JWT_SECRET"], public.rstrip("/"),
                      internal_url=f"http://127.0.0.1:{port}")
