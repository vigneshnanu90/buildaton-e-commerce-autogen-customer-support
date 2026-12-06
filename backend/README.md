# NovaShop Support API (FastAPI)

```
UI ──► FastAPI ──► Managing Agent ──┬─► Order Agent   → cart (append) · orders (.xlsx)
                                    └─► Support Agent → FAQ documents · Gmail escalation
```

The API stores its data in Excel workbooks and Markdown FAQ documents in `data/`. The services in `app/services/` are plain Python functions with no FastAPI code. In phase 3, the AutoGen agents will call them directly as tools.

## Setup and run (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env               # optional: Gmail credentials, CORS origins
uvicorn app.main:app --reload --port 8000
```

- Swagger UI: http://localhost:8000/docs (try every route here)
- If a data file is missing on startup, it is created with sample data. To rebuild all files: `python scripts/seed_data.py --reset`
- Tests: `pytest`. They use a temporary copy of the data and never touch `data/`.

## Structure

```
backend/
  app/
    main.py            app, CORS, error mapping (404 / 409 / 503), routers, seeding on startup
    config.py          settings from env / .env
    errors.py          NotFoundError, ConflictError, StoreUnavailableError
    seed.py            sample data (same as the UI's mock data)
    schemas/           Pydantic models = frontend/src/lib/types.ts
    storage/           xlsx_store.py (sheet = table, per-file lock, atomic save), stores.py (workbook layouts)
    services/          orders, cart, catalog, faq, escalation, chat (picks agents or rules)
    agents/            team.py (Swarm + prompts), tools.py, runner.py (run → ChatResponse), rules_router.py
    routers/           HTTP layer only
  data/
    orders.xlsx        sheets: orders · order_events (timeline) · catalog
    cart.xlsx          sheets: cart (current items) · cart_log (append-only history)
    escalations.xlsx   sheet: tickets
    faqs/*.md          FAQ documents ("Category:" line + "## question" sections)
  scripts/seed_data.py
  tests/
```

## Routes

| Method | Route | Body / query | Returns | Agent · source |
|---|---|---|---|---|
| POST | `/api/chat` | `{conversation_id, message}` | `ChatResponse` | AutoGen team (Managing → Order / Support) |
| GET | `/api/chat/engine` | | `{engine, model}` | `agents` or `rules` |
| GET | `/api/orders` | `?email=` | `Order[]` newest first | Order · orders.xlsx |
| GET | `/api/orders/{order_id}` | | `Order` | Order · orders.xlsx |
| POST | `/api/orders` | `{product_id, quantity, customer_email?, shipping_address?}` | `Order` (201) | Order · orders.xlsx |
| PUT | `/api/orders/{order_id}` | any of `{status, eta, quantity, shipping_address}` | `Order` | Order · orders.xlsx |
| DELETE | `/api/orders/{order_id}` | `?hard=false` | `Order` | cancels; `hard=true` deletes the rows |
| GET | `/api/cart` | | `Cart` | Order · cart.xlsx |
| POST | `/api/cart/items` | `{product_id, quantity}` | `Cart` (201) | **appends** a row (or raises the quantity) |
| PUT | `/api/cart/items/{item_id}` | `{quantity}` | `Cart` | quantity 0 removes the item |
| DELETE | `/api/cart/items/{item_id}` | | `Cart` | |
| DELETE | `/api/cart` | | `Cart` | empties the cart |
| GET | `/api/catalog` | | `Product[]` | catalog sheet |
| GET | `/api/faqs` | `?q=&category=` | `Faq[]` best match first | Support · faqs/*.md |
| POST | `/api/escalations` | `{name, email, subject, message, order_id?, conversation_id?}` | `EscalationTicket` (201) | Support · Gmail |
| GET | `/api/escalations` | `?email=` | `EscalationTicket[]` | escalations.xlsx |
| GET | `/api/escalations/{ticket_id}` | | `EscalationTicket` | escalations.xlsx |
| GET | `/health` | | `{status: "ok"}` | |

Errors always have the form `{"detail": "..."}`:
- **404**: the ID or product is unknown.
- **409**: the action isn't allowed in the order's current state, e.g. cancelling or changing the address of an order that has shipped, or changing a cancelled order.
- **422**: the request body failed validation.
- **503**: a workbook is open in Excel. Close it and retry.

### Business rules
- **Cart:** adding a product that is not in the cart appends a new row to the `cart` sheet. Adding one that is already there raises its quantity. Every change also appends a row to `cart_log`.
- **Order timeline:** a status change marks that step done, or adds it if it isn't on the timeline. Setting `delivered` clears the ETA. Cancelling removes the steps that never happened.
- **Changes after shipping:** quantity and address can change only while the order is `placed` or `processing`.

### Examples

```bash
curl -X POST localhost:8000/api/cart/items -H "Content-Type: application/json" -d '{"product_id":"P-3001","quantity":1}'
curl -X PUT  localhost:8000/api/orders/NV549870 -H "Content-Type: application/json" -d '{"status":"shipped"}'
curl -X DELETE localhost:8000/api/orders/NV549870
curl -X POST localhost:8000/api/chat -H "Content-Type: application/json" -d '{"conversation_id":"c1","message":"Where is order NV558721?"}'
```

## AutoGen agents (`POST /api/chat`)

```
Managing Agent ──┬─► Order Agent   tools: get_order, list_my_orders, place_order, update_shipping_address,
   (router)      │                        cancel_order, view_cart, list_products, add_to_cart,
                 │                        set_cart_quantity, remove_from_cart
                 └─► Support Agent tools: search_faqs, show_escalation_form, escalate_to_human
```

- **Team:** an AutoGen `Swarm` (autogen-agentchat 0.7.5) with three `AssistantAgent`s on OpenAI, defined in [app/agents/team.py](app/agents/team.py).
- **Routing:** every message starts at the Managing Agent. It either answers small talk itself, or hands off by calling `transfer_to_order_agent` or `transfer_to_support_agent`. The specialist calls its tools and writes the reply. If a request belongs to the other specialist, the specialist hands it over. The run stops at the first text reply.
- **Tools:** the tools in [app/agents/tools.py](app/agents/tools.py) call the same services as the REST routes. For example, `add_to_cart` appends to `cart.xlsx` exactly like `POST /api/cart/items`.
- **UI cards:** [app/agents/runner.py](app/agents/runner.py) turns tool results into the UI's cards (order, cart, FAQ, escalation). It fills `agent` and `tool`, which the UI uses for its "Behind the reply" trace. It also adds `route` (which agents took part) and `engine`.
- **Memory:** the last 10 exchanges of each `conversation_id` are kept in memory and passed in as context. They're lost when the server restarts.

Enable it in `backend/.env`:

```
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4.1-mini        # default; any OpenAI chat model with tool calling
```

`CHAT_ENGINE` picks who answers chat messages:

| Value | Behaviour |
|---|---|
| `auto` (default) | Agents when `OPENAI_API_KEY` is set, otherwise the offline keyword router ([app/agents/rules_router.py](app/agents/rules_router.py)). If the LLM call fails, the error is logged and the keyword router answers instead. |
| `agents` | Agents only. Errors are returned as HTTP 500. |
| `rules` | Keyword router only. No LLM is called. |

Check which one is active at `GET /api/chat/engine`.

The tests in `tests/test_agents.py` run the real team, handoffs, tools and xlsx writes with AutoGen's `ReplayChatCompletionClient`, which replays scripted model replies, so they need no API key and cost nothing.

## Gmail escalation

Set `GMAIL_USER`, `GMAIL_APP_PASSWORD` and optionally `SUPPORT_INBOX` in `.env`. `GMAIL_APP_PASSWORD` must be a Google App password, which needs 2-Step Verification on the account; your normal password won't work. With these set, tickets are emailed over SMTP and get status `sent`. Without them, or if sending fails, the ticket is still saved with status `queued`.

## Using it from the UI

Create `frontend/.env.local` with:

```
NEXT_PUBLIC_USE_MOCK=false
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

Then restart `npm run dev`.
