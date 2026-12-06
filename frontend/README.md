# NovaShop Support Assistant: frontend

Next.js 16 + React 19 + Tailwind 4 + Three.js (react-three-fiber) front end for the e-commerce support agent:

```
UI (this app) ──► FastAPI ──► Managing Agent ──┬─► Order Agent   → cart (append) · orders (.xlsx)
                                               └─► Support Agent → FAQ documents · Gmail escalation
```

By default the UI runs on **mock data in the browser**, so no backend is needed. To use the real FastAPI backend, see "Connecting the FastAPI backend" below.

## Run

```bash
cd frontend
npm install
npm run dev        # http://localhost:3000
```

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
| `/`        | Assistant: chat, quick actions, live "Behind the reply" agent routing, current order, FAQs, 3D hero |
| `/orders`  | Order list, lookup by ID, timeline, actions that hand off to the chat |
| `/cart`    | Cart with quantity/remove, add suggestions (synced with chat "add X to my cart") |
| `/faqs`    | Search + category filter over FAQ documents, "Ask Nova" fallback |
| `/support` | Escalation form (→ Gmail via Support Agent), ticket confirmation |

The chat follows you on every page through the "Ask Nova" drawer, and the conversation is kept.

Try in chat: `Where is order NV558721?`, `add packing cubes to my cart`, `refund`, `talk to a human`.

## Connecting the FastAPI backend

All network access goes through `src/lib/api`:

- `endpoints.ts`: the backend routes, in one place
- `http.ts`: real `fetch` client (reads FastAPI's `detail` errors)
- `mock.ts`: in-browser stand-in that imitates the Managing Agent's routing
- `index.ts`: picks one by `NEXT_PUBLIC_USE_MOCK`

Start the backend (see `../backend/README.md`), then copy `.env.example` to `.env.local` and set `NEXT_PUBLIC_USE_MOCK=false` and `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`. Restart `npm run dev` after changing env files. The backend already allows CORS from `http://localhost:3000`.

| Method | Route | Body / query | Returns | Agent |
|---|---|---|---|---|
| POST | `/api/chat` | `{conversation_id, message}` | `ChatResponse` (reply, agent, tool, attachments, suggestions) | Managing |
| GET | `/api/orders` | `?email=` | `Order[]` | Order (.xlsx) |
| GET | `/api/orders/{order_id}` | | `Order` | Order (.xlsx) |
| GET | `/api/cart` | | `Cart` | Order (cart) |
| POST | `/api/cart/items` | `{product_id, quantity}` | `Cart` | Order (cart append) |
| PUT / DELETE | `/api/cart/items/{item_id}` | `{quantity}` (PUT) | `Cart` | Order (cart) |
| GET | `/api/faqs` | `?q=` | `Faq[]` | Support (FAQ docs) |
| POST | `/api/escalations` | `EscalationRequest` | `EscalationTicket` | Support (Gmail) |

This table lists only the routes the UI calls. The backend has more, such as order create/update/cancel and clearing the cart; see `../backend/README.md`. Shapes are in `src/lib/types.ts` and match the Pydantic models in `backend/app/schemas/`.

## Static build

`STATIC_EXPORT=1 npm run build` writes a plain static site to `out/`.
