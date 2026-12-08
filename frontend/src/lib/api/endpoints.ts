/**
 * Single source of truth for backend routes.
 * Every request also carries the X-User-Id header (the chosen test profile, lib/session.ts).
 *
 *   UI ──► FastAPI ──► safety gate ──► Managing Agent ──┬─► Order Agent   (cart · orders .xlsx · catalog)
 *                                                       └─► Support Agent (FAQ RAG · Gmail escalation)
 */
export const ENDPOINTS = {
  chat: "/api/chat",                                   // POST  ChatRequest -> ChatResponse (Managing Agent routes it)
  chatStream: "/api/chat/stream",                      // POST  ChatRequest -> SSE: step / delta events, then done (ChatResponse)
  orders: "/api/orders",                               // GET   ?email=  -> Order[]          (Order Agent, xlsx)
  order: (id: string) => `/api/orders/${encodeURIComponent(id)}`, // GET -> Order
  cart: "/api/cart",                                   // GET   -> Cart                      (Order Agent, cart)
  cartItems: "/api/cart/items",                        // POST  {product_id, quantity} -> Cart (append)
  cartItem: (id: string) => `/api/cart/items/${encodeURIComponent(id)}`, // PUT {quantity} / DELETE -> Cart
  faqStats: "/api/faqs/stats",                        // GET   -> KnowledgeStats         (vector index size)
  faqs: "/api/faqs",                                   // GET   ?q= -> Faq[]                 (Support Agent, FAQ docs)
  escalations: "/api/escalations",                     // POST  EscalationRequest -> EscalationTicket (Gmail; 409 = duplicate)
  attachments: "/api/attachments",                     // POST  multipart file (+conversation_id) -> UploadedFile
  users: "/api/users",                                 // GET   -> Profile[]                  (10 test profiles)
  catalog: "/api/catalog",                             // GET   ?q=&category=&in_stock= -> Product[]
  substitutes: (id: string) => `/api/catalog/${encodeURIComponent(id)}/substitutes`, // GET -> Product[]
} as const;
