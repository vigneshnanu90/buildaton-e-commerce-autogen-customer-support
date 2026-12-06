# NovaShop Support Assistant: frontend

Next.js 16 + React 19 + Tailwind 4 + Three.js (react-three-fiber) front end for the e-commerce support agent:

```
UI (this app) ──► FastAPI ──► Managing Agent ──┬─► Order Agent   → cart (append) · orders (.xlsx)
                                               └─► Support Agent → FAQ knowledge base (RAG) · Gmail escalation
```

By default the UI runs on **mock data in the browser**, so no backend is needed. To use the real FastAPI backend, see "Connecting the FastAPI backend" below.

## Run

```bash
cd frontend
npm install
npm run dev        # http://localhost:3000
```

Note: `three` is pinned to `0.182.x`. `@react-three/fiber` 9.x creates a `THREE.Clock`, which three r183+ deprecates with a console warning on every page load. Upgrade `three` once fiber 10 (which uses `THREE.Timer`) is stable.

## Structure

```
frontend/
  src/app/          routes: / · /orders · /cart · /faqs · /support (+ layout, globals.css)
  src/components/   app shell, chat panel + attachments, order timeline, escalation form, 3D hero, UI kit
  src/lib/          types.ts (API shapes), format.ts, mock-data.ts, api/ (client: mock or FastAPI)
  public/           static assets
```

## Pages

| Route      | What it does |
|------------|--------------|
| `/`        | Assistant: chat, quick actions, live "Behind the reply" agent routing and RAG step, current order, FAQs, 3D hero |
| `/orders`  | Order list, lookup by ID, product description, payment (method + status), tracking (carrier + number), ship-to address, timeline, actions that hand off to the chat |
| `/cart`    | Cart with quantity/remove, add suggestions (synced with chat "add X to my cart") |
| `/faqs`    | Vector search + category filter over the FAQ knowledge base, match %, answers learned from chat, index stats, "Ask Nova" fallback |
| `/support` | Escalation form (→ Gmail via Support Agent) with a "Related order" list of your orders. After Send, the form becomes a "Form sent: ticket created" card with the ticket ID, subject and order, and says whether the email went out (status `sent`) or the ticket is queued |

The chat follows you on every page through the "Ask Nova" drawer, and the conversation is kept.

Try in chat: `Where is order NV558721?`, `What's the tracking number for my fitness watch?`, `Which of my orders have a payment problem?`, `delete order NV512985`, `add packing cubes to my cart`, `refund`, `talk to a human`.

## Orders in the UI

With the backend connected, orders come from `backend/data/orders.xlsx`: 16 sample orders for the demo customer covering every order status and payment status. Mock mode has only the first three (NV558721, NV553104, NV549870), with the same values.

Each `Order` carries the product name and description, status and ETA, ship-to address, payment method and `payment_status` (`paid`, `pending` = cash on delivery, `failed`, `refunded`), and `carrier` + `tracking_number` once it ships (`null` before).

| Where | What you see |
|---|---|
| `/orders` list | Every order, newest first, with its status pill |
| `/orders` detail | Product description; Payment (method + paid / pending / failed / refunded pill); Tracking (carrier + number, or "Added when it ships"); Ship to; the timeline |
| Chat order card | Status and payment pills, carrier + tracking number, timeline; links to `/orders?id=…` |
| Chat, a question about several orders | One card per order the reply talks about (e.g. "orders on the way" shows each one) |
| Chat, an order deleted | No card; the order is gone from `/orders` the next time the page loads |
| "Behind the reply" panel | Order Agent → "Orders (.xlsx)" for order questions, "Cart (append)" for cart changes |

Estimated delivery dates (the ETA and "Est." timeline steps) are shown as a day in UTC with no time, so they match the day the agents mention in every time zone. Times that have happened are shown in local time.

Try: `What's the tracking number for my fitness watch?`, `Which of my orders have a payment problem?`, `Show me my orders that are on the way`, `Tell me about the product in order NV547812`, `delete order NV512985` (then reload `/orders`). In mock mode the chat answers order questions with a keyword router over the three mock orders, and nothing is deleted.

Components: `src/app/orders/page.tsx`, `src/components/chat/attachments.tsx` (order card), `src/components/order-timeline.tsx`, `PaymentPill` / `StatusPill` in `src/components/ui.tsx`, `etaDay` in `src/lib/format.ts`.

## FAQ knowledge base (RAG) in the UI

With the backend connected, the Support Agent answers from a vector store (ChromaDB) of the FAQ documents and adds its answers to new questions to it (see `../backend/README.md`). The UI shows each step:

| Where | What you see |
|---|---|
| Chat, question already in the FAQs | "Retrieved from the knowledge base" card: source document, match % (strong/weak), related FAQs |
| Chat, new question | "New answer added to the FAQ knowledge base" card with a link to it in the Help center; FAQs that were only related are shown as "Related in the knowledge base (didn't cover this question)" |
| Chat, a learned answer is reused | The retrieval card with a "Learned from chat" label |
| "Behind the reply" panel | "FAQ RAG (vector)" node and a status line: "Retrieved from vector store · N% match", "New Q&A embedded into the vector store" or "Searched vector store · no FAQ answered this" |
| `/faqs` | Stats line (answers, learned from chat, indexed in ChromaDB, embedding model); learned answers listed first with "Learned from chat · date"; search results with match % |

Try: ask `What does 'out for delivery' mean?` (saved as a new answer), then in a new chat `my tracking says out for delivery, what does that mean?` (answered from the learned entry), then open `/faqs`.

In mock mode, FAQ search is keyword-based, nothing is learned, and the stats line shows `mock (keyword search)`.

Components: `src/components/chat/attachments.tsx` (FAQ and knowledge-saved cards), `src/components/routing-trace.tsx` (RAG status), `src/app/faqs/page.tsx`, and `MatchChip` / `LearnedChip` in `src/components/ui.tsx`.

## Connecting the FastAPI backend

All network access goes through `src/lib/api`:

- `endpoints.ts`: the backend routes, in one place
- `http.ts`: real `fetch` client (reads FastAPI's `detail` errors)
- `mock.ts`: in-browser stand-in that imitates the Managing Agent's routing
- `index.ts`: picks one by `NEXT_PUBLIC_USE_MOCK`

If the backend isn't reachable (not started, wrong URL), requests fail with a clear `ApiError` instead of a bare "Failed to fetch", and a yellow banner under the header shows the API URL, the command to start it and a Retry button. Pages fall back to empty lists or loading placeholders instead of throwing errors.

Start the backend (see `../backend/README.md`), then copy `.env.example` to `.env.local` and set `NEXT_PUBLIC_USE_MOCK=false` and `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`. Restart `npm run dev` after changing env files. The backend already allows CORS from `http://localhost:3000`.

| Method | Route | Body / query | Returns | Agent |
|---|---|---|---|---|
| POST | `/api/chat` | `{conversation_id, message}` | `ChatResponse` (reply, agent, tool, attachments, suggestions) | Managing |
| GET | `/api/orders` | `?email=` | `Order[]` newest first (with description, payment, tracking) | Order (.xlsx) |
| GET | `/api/orders/{order_id}` | | `Order` | Order (.xlsx) |
| GET | `/api/cart` | | `Cart` | Order (cart) |
| POST | `/api/cart/items` | `{product_id, quantity}` | `Cart` | Order (cart append) |
| PUT / DELETE | `/api/cart/items/{item_id}` | `{quantity}` (PUT) | `Cart` | Order (cart) |
| GET | `/api/faqs` | `?q=&category=` | `Faq[]` (with match `score` when searching) | Support (FAQ vector search) |
| GET | `/api/faqs/stats` | | `KnowledgeStats` | Support (vector index size) |
| POST | `/api/escalations` | `EscalationRequest` | `EscalationTicket` | Support (Gmail) |

This table lists only the routes the UI calls. The backend has more, such as order create/update/cancel/delete, clearing the cart, and adding or deleting learned FAQs; see `../backend/README.md`. Shapes are in `src/lib/types.ts` and match the Pydantic models in `backend/app/schemas/`.

## End-to-end tests (Playwright)

The repo's [e2e/](../e2e/) suite tests this UI in a real browser against the real FastAPI and agents. Results: [TEST_REPORT.md](../TEST_REPORT.md) (32 UI cases, plus API and agent suites).

What the UI suite covers:

| Area | Cases |
|---|---|
| Home + chat | page loads with live data; order, cart, FAQ and new-question answers with their cards; "Behind the reply" highlights the agent and tool; human hand-off form sent from the chat; suggestion chips; long message; empty message blocked; a 500 from `/api/chat` shows the API's error and the chat keeps working |
| `/orders` | 16 orders listed; detail with description, payment, tracking, ship-to; find by ID (and not found); change/cancel disabled once shipped; failed / pending / refunded payments; "Ask Nova about this"; an order deleted in chat disappears |
| `/cart` | items and subtotal, free-shipping rule; + / − / remove saved to `cart.xlsx`; minus on quantity 1 removes; empty state; "Add to cart" appends a row |
| `/faqs` | stats line; semantic search with match %; category tabs; no-results state with "Ask Nova instead" |
| `/support` | form sends a ticket; required fields and email format; related-order list from the API |
| Layout | top navigation to every page; chat drawer open/close; mobile bottom navigation at 390×844 |

How the suite runs the UI: it builds and serves a production build itself (`next build && next start -p 3100`) with `NEXT_PUBLIC_USE_MOCK=false` and `NEXT_PUBLIC_API_BASE_URL=http://localhost:8100`, so your dev server on port 3000 keeps running. Changes made here for that:

- `next.config.ts`: `NEXT_DIST_DIR` sets the build folder; the suite uses `.next-e2e`, so it never overwrites `.next`.
- `.gitignore` and `eslint.config.mjs` ignore `.next-e2e/`.
- `tsconfig.json`: Next.js adds `.next-e2e/types` to `include` on the first e2e build; that change is committed so runs don't modify the file.

The tests find elements by their accessible names, so keep these stable (or update `e2e/helpers/ui.ts` and the specs when you change them):

- Chat: the region / dialog "Chat with Nova", `#chat-input`, the "Send" button, "Nova is typing", `role="alert"` for errors, "Behind the reply" (the active node has `font-medium`)
- Navigation: `nav` "Main" and "Main mobile", the "Ask Nova" and "Close chat" buttons
- Orders: the "Find order by ID" input, "Change or cancel", "Ask Nova about this"
- Cart: "Increase …", "Decrease …" and "Remove …" buttons named after the product, "Add to cart", "Checkout"
- FAQs: the "Search FAQs" input, category `tab`s, question buttons with `aria-expanded`, "Ask Nova instead"
- Support: the "Name", "Email", "Subject", "Related order" and "Message" fields, "Send to support"

Run only the UI suite (from the repo root):

```bash
cd e2e
npm install
npx playwright install chromium   # or PW_CHANNEL=chrome to use an installed Chrome
npx playwright test --project=ui  # also starts its own API; needs OPENAI_API_KEY in backend/.env
npm run report                    # rewrite ../TEST_REPORT.md
```

## Static build

`STATIC_EXPORT=1 npm run build` writes a plain static site to `out/`.
