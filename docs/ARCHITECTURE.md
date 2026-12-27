# Architecture

    React app ──REST / SSE──► FastAPI (api.py) ──► Genie (agent/genie.py) ──► Gemini
                                   │                      │ MCP over HTTP
    External AI ──MCP (/mcp)───────┼──────────────► MCP server (mcp/server.py)
                                   └──────► Commerce (services/commerce.py) ──► MongoDB
                                               └─ guardrails/rules.py

One Python process. REST and MCP both call `Commerce`, so rules exist in one place.

## Frontend
React Context holds the token, cart, current page and chat. Pages are switched by state (no router,
so a refresh returns to Genie). Chat reads Server-Sent Events with `fetch`: tool traces, cart,
preview, order and reply. Steps are streamed; reply text arrives whole.

## Backend
| File | Role |
|---|---|
| `services/commerce.py` | users, search, cart, confirmation, orders |
| `services/store.py` | `MemoryStore` (tests) and `MongoStore` |
| `services/catalog.py` | dataset field mapping and seeding |
| `guardrails/rules.py` | diet and allergen rules |
| `main.py` | MCP app, `/health`, `/api/eval/token` |
| `api.py` | REST, chat, CORS |

## MCP
Tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`,
`track_order`, `cancel_order`. Stateless Streamable HTTP. Inputs and outputs are typed.

## Genie
1. Code adds any allergy or stricter diet said in chat to the profile (it never removes one).
2. If a preview is waiting and the message is "yes", code calls `place_order`.
3. Otherwise the LLM loops over the MCP tools (without `place_order`), at most 8 rounds.
4. After `preview_order`, the summary and amounts are written by code.
History keeps the last 8 user turns, so references like "make it two" work.

## Authentication
Passwords are hashed with scrypt. JWTs (HS256, 24 h) carry the user id. Both REST and MCP take the
user from the token only; no tool accepts a user id.

## Database
| Collection | Contents |
|---|---|
| users | diet, allergens, city, budget, address, password hash |
| restaurants, dishes | from the dataset, original ids |
| carts | one per user: items and a `version` |
| confirmations | user, cart fingerprint and version, expiry, used, stage |
| orders | user, cart snapshot, created_at, cancelled |
| sessions | Genie history and pending confirmation |

## Confirmation ID lifecycle
Preview validates the cart and stores a random ID with a SHA-256 fingerprint, valid for 5 minutes.
Place checks owner, unused, unexpired, unchanged cart version, re-runs all rules and re-computes the
fingerprint. It then claims the confirmation and the cart with compare-and-set updates, so concurrent
requests create one order. Orders over ₹2,000 or over budget return a second ID that must be
confirmed again.

## Guardrails
Veg: only `veg`. Jain: `veg` and `jain_friendly`. Eggetarian: `veg` or `egg`. Unknown allergen data,
or an allergy the dataset does not track, blocks the dish. Descriptions are stored but never sent to
users or models, which is the main prompt-injection defence.

## Order lifecycle
PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED, computed from elapsed time.
Cancellation is allowed in PLACED and ACCEPTED.
