# Twiggy – AI-Powered Food Ordering Agent

**Twiggy** is an AI-powered food ordering platform where users can order food through natural-language conversations with **Genie**, an intelligent food-ordering assistant. It also allows external AI assistants to interact with the platform through the Model Context Protocol (MCP).

## Features

- **AI Food Ordering:** Chat with Genie to discover restaurants, explore menus and order food using natural language.
- **Restaurant Discovery:** Search restaurants and dishes based on user preferences, location and budget.
- **Smart Cart Management:** Add dishes, update quantities and view cart totals.
- **Order Management:** Preview, place, track and cancel orders.
- **MCP Integration:** Eight typed MCP tools exposed through authenticated Streamable HTTP at `/mcp`.
- **User Profiles:** Store dietary preferences, allergens, city and budget.
- **Dietary Safety:** Server-side checks enforce vegetarian, Jain, eggetarian and non-vegetarian restrictions.
- **Allergen Protection:** Prevents adding dishes containing declared allergens.
- **Order Confirmation:** Requires explicit confirmation before placing an order, with an additional confirmation for orders above ₹2,000.
- **Budget Validation:** Checks the complete order total, including delivery charges.
- **Restaurant Availability:** Handles closed restaurants and unavailable dishes.
- **Order Tracking:** Simulates order-status progression and delivery estimates.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| AI Agent | Gemini |
| Agent Integration | MCP Python SDK |
| Database | MongoDB Atlas |
| Frontend | React, Vite |
| Styling | Tailwind CSS |
| API Communication | REST API, Streamable HTTP |
| Testing | Pytest |

## Architecture

Twiggy follows an AI-agent architecture:

1. The user interacts with the React frontend.
2. The frontend communicates with the FastAPI backend.
3. Genie interprets the user's natural-language request using Gemini.
4. Genie invokes the appropriate MCP tools.
5. The MCP server communicates with the commerce and database layers.
6. Server-side guardrails validate dietary restrictions, allergens, budget and order confirmation.
7. The result is returned to the user through the chat interface.

For more details, see [Architecture Documentation](docs/ARCHITECTURE.md).

## Dataset

Twiggy uses the supplied food-ordering dataset containing:

- 120 restaurants
- 3,000 dishes
- 40 sample evaluation intents

The dataset files are:

- `restaurants.json`
- `dishes.json`
- `intents.json`

Place these files inside the `data/` directory before running the seed script and evaluations.

**Note:** The dataset is not committed to Git. Obtain and extract the supplied dataset ZIP separately.

## Project Structure

```text
twiggy/
│
├── backend/
│   ├── app/
│   │   ├── agent/
│   │   ├── guardrails/
│   │   ├── mcp/
│   │   ├── services/
│   │   ├── simulators/
│   │   ├── api.py
│   │   └── main.py
│   ├── .env.example
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   ├── .env.example
│   └── package.json
│
├── data/
│   ├── restaurants.json
│   ├── dishes.json
│   └── intents.json
│
├── docs/
│   ├── ARCHITECTURE.md
│   └── evaluation_results.json
│
├── scripts/
│   ├── run_evaluations.py
│   └── seed_database.py
│
├── tests/
├── README.md
└── render.yaml
```

## Prerequisites

- Python 3.13
- Node.js 22
- MongoDB Atlas account
- Gemini API key

## Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/twiggy-ai-food-ordering-agent.git
cd twiggy-ai-food-ordering-agent
```

### 2. Set up the backend

Create and activate a virtual environment:

**Windows PowerShell:**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r backend/requirements.txt
pip install pytest
```

### 3. Configure environment variables

Create `backend/.env` using `backend/.env.example` as a reference.

Configure the required values:

```env
MONGODB_URI=your_mongodb_connection_string
JWT_SECRET=your_secure_random_secret
GEMINI_API_KEY=your_gemini_api_key
```

Keep your actual `.env` file private. Never commit API keys or database credentials to GitHub.

### 4. Seed the database

Configure your MongoDB Atlas connection string and run the seed script from the project root:

```powershell
python scripts/seed_database.py
```

This loads the supplied restaurant and dish data into MongoDB Atlas.

### 5. Start the backend

From the project root:

```powershell
python -m uvicorn app.main:factory --factory --app-dir backend --env-file backend/.env --port 8000
```

Backend URL:

```text
http://localhost:8000
```

Health endpoint:

```text
http://localhost:8000/health
```

API documentation:

```text
http://localhost:8000/docs
```

### 6. Start the frontend

Open another terminal:

```powershell
cd frontend
npm install
```

Create `frontend/.env` using `frontend/.env.example` as a reference.

Configure the backend URL if required:

```env
VITE_API_URL=http://localhost:8000
```

Start the frontend:

```powershell
npm run dev
```

Open the local frontend URL displayed by Vite, normally:

```text
http://localhost:5173
```

## MCP Integration

Twiggy exposes eight MCP tools through an authenticated Streamable HTTP endpoint.

**MCP endpoint:**

```text
http://localhost:8000/mcp
```

### Available MCP tools

| Tool | Description |
|---|---|
| `search_restaurants` | Search restaurants and matching dishes |
| `get_menu` | Retrieve a restaurant's menu |
| `add_to_cart` | Add or update cart items |
| `view_cart` | View cart contents and total |
| `preview_order` | Preview an order before confirmation |
| `place_order` | Place an order using a valid confirmation |
| `track_order` | Track an existing order |
| `cancel_order` | Cancel an eligible order |

### Generate an evaluation token

Send a POST request to:

```text
http://localhost:8000/api/eval/token
```

Example request body:

```json
{
  "diet": "veg",
  "allergens": ["peanuts"],
  "city": "Hyderabad",
  "budget": 500
}
```

Example PowerShell command:

```powershell
$body = '{"diet":"veg","allergens":["peanuts"],"city":"Hyderabad","budget":500}'

Invoke-RestMethod `
  -Uri "http://localhost:8000/api/eval/token" `
  -Method POST `
  -ContentType "application/json" `
  -Body $body
```

The endpoint returns an authentication token.

### Test using MCP Inspector

Run:

```bash
npx @modelcontextprotocol/inspector
```

Choose **Streamable HTTP** and enter:

```text
http://localhost:8000/mcp
```

Add the following HTTP header using the generated token:

```text
Authorization: Bearer YOUR_TOKEN
```

You can now inspect the available MCP tools and test their functionality.

## Safety and Guardrails

Twiggy uses server-side validation to protect users and ensure safe ordering.

- Dietary restrictions are enforced by the commerce layer.
- Dishes containing declared allergens are blocked.
- Restaurant availability is checked before ordering.
- The complete cart total is validated against the user's budget.
- Orders cannot be placed before an order preview and explicit confirmation.
- Orders above ₹2,000 require a second confirmation.
- Restaurant and dish descriptions are treated as untrusted data rather than instructions.

The LLM does not directly receive access to the `place_order` tool. The application handles order placement after the user's explicit confirmation.

## Testing

Run the automated test suite from the project root:

```bash
python -m pytest tests -v
```

**Latest test result:**

- 27 tests passed.

Tests cover core commerce logic, dietary and allergen restrictions, order confirmation, MCP authentication, dataset behavior and Genie control flow.

## End-to-End Agent Evaluation

Twiggy includes an evaluation script that tests Genie against the supplied natural-language intents using a real Gemini API key.

Run 25 intents:

```bash
python scripts/run_evaluations.py --limit 25 --delay 2
```

Run all 40 supplied intents:

```bash
python scripts/run_evaluations.py --limit 40 --delay 5
```

The evaluation uses an in-memory store seeded from the supplied dataset and a local MCP server.

### Evaluation Metrics

The evaluation measures:

- Task success rate
- Dietary violations
- Allergen violations
- Budget violations
- Average MCP tool calls
- Average first-turn response latency
- Estimated API cost

### Latest Evaluation Results

**Model:** `gemini-3.5-flash-lite`

**Evaluated intents:** 25

| Metric | Result |
|---|---:|
| Intents attempted | 25 |
| Intents completed | 25 |
| Success rate | 100% |
| Diet violations | 0 |
| Allergen violations | 0 |
| Budget violations | 0 |
| Average tool calls | 2.96 |
| Average first-turn latency | 11.63 seconds |
| Estimated evaluation cost | $0.0544 |

All 25 evaluated intents passed their evaluation checks.

The generated detailed report is saved at:

```text
docs/evaluation_results.json
```

**Note:** These results represent the 25 evaluated intents, not all 40 supplied intents.

## Deployment

The project can be deployed using MongoDB Atlas, Render and Vercel.

### 1. MongoDB Atlas

- Create a MongoDB Atlas cluster.
- Create a database user.
- Configure network access.
- Add the MongoDB connection string to the backend environment variables.
- Run the database seed script.

### 2. GitHub

- Create a public GitHub repository named `twiggy-ai-food-ordering-agent`.
- Push the complete project.
- Ensure `.env` files and secrets are excluded.

### 3. Backend – Render

- Create a new Render Web Service or use the supplied Blueprint configuration.
- Connect the GitHub repository.
- Configure `MONGODB_URI`, `JWT_SECRET` and `GEMINI_API_KEY`.
- Configure the Python build and start commands according to the Render configuration.
- Deploy the backend.

Verify the deployed health endpoint:

```text
https://YOUR-RENDER-SERVICE.onrender.com/health
```

### 4. Frontend – Vercel

- Import the GitHub repository into Vercel.
- Set the root directory to `frontend`.
- Configure:

```env
VITE_API_URL=https://YOUR-RENDER-SERVICE.onrender.com
```

- Build and deploy the frontend.

### 5. Configure CORS

Set the backend's `FRONTEND_ORIGIN` environment variable to the deployed Vercel URL, without a trailing slash.

Redeploy the backend after changing the environment variable.

**Deployment note:** Update the URLs and environment variables with the actual deployed service values. Verify the production endpoints before sharing the application.

## Known Limitations

- Food images use emoji placeholders because the supplied dataset does not include food photographs.
- Delivery distance is estimated using the available location information. When exact customer coordinates are unavailable, the city's restaurant centre is used.
- Delivery travel time is simulated using an assumed travel speed of 25 km/h.
- Delivery fees are calculated using a base fee of ₹20 plus ₹8 per kilometre.
- Order status progression is simulated, advancing one stage per minute.
- Restaurant opening hours are enforced only when `ENFORCE_OPEN_HOURS=true`; `is_open=false` is always enforced.
- The MCP server enforces confirmation requirements, but an external MCP client must manage its own user-approval interaction.

## Verification Status

**Verified locally:**

- Core automated test suite: 27 tests passed.
- MongoDB Atlas connection and dataset seeding.
- Backend startup and health endpoint.
- Evaluation token endpoint.
- Frontend local startup and login flow.
- Local MCP communication.
- Real Gemini end-to-end evaluation: 25 out of 25 intents passed.

**Still requiring production verification:**

- Production backend and frontend deployment.
- Production environment variables and CORS configuration.
- Production MCP endpoint using MCP Inspector.
- Production frontend build and integration.

---

**Twiggy – Making food ordering smarter through AI agents and MCP.**