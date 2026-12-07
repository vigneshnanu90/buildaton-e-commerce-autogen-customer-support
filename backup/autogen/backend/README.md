# NovaShop Support API (FastAPI)

```
UI ──► FastAPI ──► Managing Agent ──┬─► Order Agent   → cart (append) · orders (.xlsx)
                                    └─► Support Agent → FAQ knowledge base (RAG: ChromaDB) · Gmail escalation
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
- Tests: `pytest`. They use a temporary copy of the data and never touch `data/`. End-to-end tests (UI + API + live agents) are in [../e2e](../e2e/); results in [TEST_REPORT.md](../TEST_REPORT.md). See "End-to-end tests" below.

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
    rag/               embeddings.py (OpenAI / offline hash), vector_store.py (ChromaDB index of the FAQs)
    agents/            team.py (Swarm + prompts), tools.py, runner.py (run → ChatResponse), rules_router.py
    routers/           HTTP layer only
  data/
    orders.xlsx        sheets: orders · order_events (timeline) · catalog (15 products with descriptions)
    cart.xlsx          sheets: cart (current items) · cart_log (append-only history)
    escalations.xlsx   sheet: tickets
    faqs/*.md          FAQ documents ("Category:" line + "## question" sections), 50 sample FAQs in 7 categories
    faqs/learned_faq.md answers the Support Agent learned from chat (created on first save)
    vector_db/         ChromaDB index, rebuilt from the documents (git-ignored)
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
| POST | `/api/orders` | `{product_id, quantity, customer_email?, shipping_address?, payment_method?}` | `Order` (201) | Order · orders.xlsx |
| PUT | `/api/orders/{order_id}` | any of `{status, eta, quantity, shipping_address, payment_status}` | `Order` | Order · orders.xlsx |
| DELETE | `/api/orders/{order_id}` | `?hard=false` | `Order` | cancels; `hard=true` deletes the rows |
| GET | `/api/cart` | | `Cart` | Order · cart.xlsx |
| POST | `/api/cart/items` | `{product_id, quantity}` | `Cart` (201) | **appends** a row (or raises the quantity) |
| PUT | `/api/cart/items/{item_id}` | `{quantity}` | `Cart` | quantity 0 removes the item |
| DELETE | `/api/cart/items/{item_id}` | | `Cart` | |
| DELETE | `/api/cart` | | `Cart` | empties the cart |
| GET | `/api/catalog` | | `Product[]` | catalog sheet |
| GET | `/api/faqs` | `?q=&category=` | `Faq[]` | all FAQs, or vector search (best first, with `score`) |
| GET | `/api/faqs/stats` | | `KnowledgeStats` | answers, learned, indexed, embedder |
| POST | `/api/faqs` | `{question, answer, category}` | `FaqSaveResult` (201) | adds a learned FAQ unless an equivalent question exists |
| DELETE | `/api/faqs/{faq_id}` | | `Faq` | learned FAQs only (409 for document FAQs) |
| POST | `/api/escalations` | `{name, email, subject, message, order_id?, conversation_id?}` | `EscalationTicket` (201) | Support · Gmail |
| GET | `/api/escalations` | `?email=` | `EscalationTicket[]` | escalations.xlsx |
| GET | `/api/escalations/{ticket_id}` | | `EscalationTicket` | escalations.xlsx |
| GET | `/health` | | `{status: "ok"}` | |

Errors always have the form `{"detail": "..."}`:
- **404**: the ID or product is unknown.
- **409**: the action isn't allowed in the order's current state, e.g. cancelling or changing the address of an order that has shipped, or changing a cancelled order.
- **422**: the request body failed validation.
- **503**: a workbook is open in Excel. Close it and retry.

### Where the data lives

All data is in `backend/data/` (or `DATA_DIR`). You can open the workbooks in Excel to watch the agents change them; close Excel before the API writes, or the API answers 503.

| File · sheet | Columns | Written by |
|---|---|---|
| `orders.xlsx` · `orders` | order_id, customer_email, product_id, product_name, product_image, product_description, quantity, unit_price, total, currency, ordered_at, status, eta, shipping_address, payment_method, payment_status, carrier, tracking_number, updated_at | place / update / cancel / delete order |
| `orders.xlsx` · `order_events` | order_id, status, label, at, estimated (the timeline) | status changes |
| `orders.xlsx` · `catalog` | product_id, name, image, price, category, description | seed only |
| `cart.xlsx` · `cart` | item_id, product_id, name, image, price, quantity, added_at, updated_at | add (appends a row), quantity, remove (deletes the row) |
| `cart.xlsx` · `cart_log` | at, action, item_id, product_id, quantity, subtotal | every cart change (append-only) |
| `escalations.xlsx` · `tickets` | ticket_id, created_at, status, …, order_id | escalations |

Sample data (`python scripts/seed_data.py --reset` restores it): 16 orders for the demo customer `alex@example.com` covering every status (placed, processing, shipped, out for delivery, delivered, cancelled) and payment status (paid, pending = cash on delivery, failed, refunded), with carriers and tracking numbers on shipped orders. Workbooks from an older version get the new columns added automatically (empty for old rows).

### Business rules
- **Cart:** adding a product that is not in the cart appends a new row to the `cart` sheet. Adding one that is already there raises its quantity. Every change also appends a row to `cart_log`.
- **Order timeline:** a status change marks that step done, or adds it if it isn't on the timeline. Setting `delivered` clears the ETA. Cancelling removes the steps that never happened.
- **Changes after shipping:** quantity and address can change only while the order is `placed` or `processing`.
- **Payment and tracking:** new orders are `paid`, or `pending` with cash on delivery. Cancelling a paid order sets it to `refunded`. When an order ships without a tracking number, it gets a carrier and one.
- **Cancel vs delete:** `DELETE /api/orders/{id}` cancels (keeps the record); `?hard=true`, or the agent's `delete_order`, removes the order's rows from `orders` and `order_events`.

### Examples

```bash
curl -X POST localhost:8000/api/cart/items -H "Content-Type: application/json" -d '{"product_id":"P-3001","quantity":1}'
curl -X PUT  localhost:8000/api/orders/NV549870 -H "Content-Type: application/json" -d '{"status":"shipped"}'
curl -X DELETE localhost:8000/api/orders/NV549870
curl -X POST localhost:8000/api/chat -H "Content-Type: application/json" -d '{"conversation_id":"c1","message":"Where is order NV558721?"}'
```

## AutoGen agents (`POST /api/chat`)

```
Managing Agent ──┬─► Order Agent   tools: get_order, list_my_orders, find_orders, place_order,
   (router)      │                        update_shipping_address, cancel_order, delete_order,
                 │                        view_cart, list_products, add_to_cart, set_cart_quantity,
                 │                        remove_from_cart
                 └─► Support Agent tools: search_faqs, record_answer, show_escalation_form, escalate_to_human
```

- **Team:** an AutoGen `Swarm` (autogen-agentchat 0.7.5) with three `AssistantAgent`s on OpenAI, defined in [app/agents/team.py](app/agents/team.py).
- **Routing:** every message starts at the Managing Agent. It either answers small talk itself, or hands off by calling `transfer_to_order_agent` or `transfer_to_support_agent`. The specialist calls its tools and writes the reply. If a request belongs to the other specialist, the specialist hands it over. The run stops at the first text reply.
- **Off-topic and follow-ups:** questions unrelated to shopping ("what's the capital of France?") are declined by the Managing Agent and never reach the FAQ knowledge base. Short follow-ups that ask for an action ("remove it", "cancel it") go back to the specialist of the previous turn.
- **Changes only through tools:** the Order Agent must call the tool for every cart or order change in that turn, resolves "it" from the conversation, and never says something was added, removed, cancelled or deleted unless a tool call succeeded. The Managing Agent never claims an action itself.
- **Tools:** the tools in [app/agents/tools.py](app/agents/tools.py) call the same services as the REST routes. For example, `add_to_cart` appends to `cart.xlsx` exactly like `POST /api/cart/items`.
- **Order questions:** with an order ID the Order Agent calls `get_order`; without one it calls `find_orders`, which searches `orders.xlsx` by product, description, carrier, tracking number or payment method, filtered by order and payment status ("my headphones order", "orders on the way", "payment problems"). It answers from the row: status, ETA, product description, payment method and status, carrier and tracking number.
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

## FAQ knowledge base (RAG)

The Support Agent answers from a vector store, and adds answers to new questions to it.

```
data/faqs/*.md ──embed──► ChromaDB (data/vector_db) ◄── search_faqs(question) ── Support Agent
      ▲                                                                              │
      └──────────── learned_faq.md ◄── record_answer(based_on="general_knowledge") ──┘
```

- **Why vectors, not a knowledge graph:** FAQs are independent question/answer pairs with no entities or relations to traverse. The hard part is matching wording ("money back" ~ "refund"), which is what embeddings do well.
- **Source of truth:** the Markdown documents. Each FAQ gets two vectors, the question alone and question + answer; a search keeps the best score per FAQ. The index syncs by content hash, so editing a document re-embeds only what changed.
- **Embeddings:** `text-embedding-3-small` when `OPENAI_API_KEY` is set, otherwise an offline hashing embedder (word overlap only; used in tests). Each has its own thresholds; for OpenAI: strong match >= 0.60, related >= 0.40, duplicate question >= 0.78.
- **Agent flow:** for every question the Support Agent calls `search_faqs` (returns the matches, a `strong`/`weak`/`none` verdict and a next step), then `record_answer` saying what its answer is based on:
  - `faq`: answered from a match; nothing is saved.
  - `general_knowledge`: a general shopping answer with no invented NovaShop facts; it is appended to `learned_faq.md` and embedded, so the next customer gets it from the vector store. Equivalent questions aren't saved twice.
  - `unknown`: it needs a store fact the agent doesn't have; nothing is saved and the escalation form is shown.
  - `off_topic`: not about shopping or the store at all; nothing is saved and the agent says what it can help with.
- **In the UI:** the chat shows a "Retrieved from the knowledge base · N% match" card (with "Learned from chat" for learned answers) or a "New answer added to the FAQ knowledge base" card, and the "Behind the reply" panel shows the RAG step. The FAQ page lists learned answers first and shows the index stats.
- Delete a wrong learned answer with `DELETE /api/faqs/{id}` (or edit `learned_faq.md`). `python scripts/seed_data.py --reset` restores the sample FAQs and removes learned ones.

## End-to-end tests

The Playwright suite in [../e2e](../e2e/) tests this API end to end: 51 API cases (every route, 422 / 404 / 409, CORS) and 33 agent cases that send real messages to `POST /api/chat` on OpenAI, plus 32 UI cases. Each case checks the agent route, the tool, the cards, and the rows in `orders.xlsx`, `cart.xlsx` and `escalations.xlsx` read straight from disk. Results: [TEST_REPORT.md](../TEST_REPORT.md).

How it runs this backend (see `e2e/playwright.config.ts`):

- `python scripts/seed_data.py --reset`, then `uvicorn app.main:app --port 8100`, with `DATA_DIR=e2e/.data`, so `data/` and a server on port 8000 are not touched.
- `CHAT_ENGINE=agents` (the keyword fallback never answers silently), `CORS_ORIGINS=http://localhost:3100` (the test UI), and empty `GMAIL_USER` / `GMAIL_APP_PASSWORD`, so tickets are stored as `queued` and no email is sent.
- Before every test the suite runs `seed_data.py --reset` with the same `DATA_DIR`; the running server picks up the files on the next request. The `OPENAI_API_KEY` comes from `backend/.env`.

Defects the suite found in the agents, now fixed (details in the report):

| ID | Defect | Fix |
|---|---|---|
| DEF-01 | An off-topic question was saved to the FAQ knowledge base as a learned answer | Managing Agent declines off-topic questions; `record_answer` has an `off_topic` basis that is never saved; unit test `test_off_topic_answer_is_not_saved` |
| DEF-02 | After "add a yoga mat", "remove it again" could get "removed" in the reply with no tool call, leaving the row in `cart.xlsx` | Prompt rules in [app/agents/team.py](app/agents/team.py): every change through a tool in that turn, follow-ups go to the previous specialist, no claimed actions without a tool; 12/12 correct when re-measured |

Run it from the repo root: `cd e2e && npm install && npx playwright install chromium && npx playwright test` (`--project=api` for the API cases only: no chat-model calls, only embeddings for the FAQ searches; the UI build still starts, because Playwright starts every configured server). A full run makes about 45 chat calls and takes about 8 minutes.

## Gmail escalation

Set `GMAIL_USER`, `GMAIL_APP_PASSWORD` and optionally `SUPPORT_INBOX` in `.env`. `GMAIL_APP_PASSWORD` must be a Google App password (16 letters, created at https://myaccount.google.com/apppasswords), which needs 2-Step Verification on the account. Your normal password won't work: Gmail closes the connection at login ("Connection unexpectedly closed"). Google shows the app password in groups of four; spaces are removed before login, so either form works.

- With working credentials, tickets are emailed over SMTP and get status `sent`.
- Without credentials, or if sending fails, the ticket is still saved with status `queued`, and the SMTP error is kept in the `error` column of `escalations.xlsx`. The UI's confirmation card says the email couldn't be sent instead of claiming it was.
- On startup the API logs a warning if `GMAIL_APP_PASSWORD` doesn't look like an app password, so a wrong value shows up before the first ticket.

## Using it from the UI

Create `frontend/.env.local` with:

```
NEXT_PUBLIC_USE_MOCK=false
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

Then restart `npm run dev`.
