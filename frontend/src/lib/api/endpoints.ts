/**
 * Single source of truth for backend routes.
 * GUESS: these are the proposed FastAPI routes; rename here when the backend lands and the whole UI follows.
 *
 *   UI ──► FastAPI ──► Managing Agent ──┬─► Order Agent   (cart: append · orders: .xlsx)
 *                                       └─► Support Agent (FAQ docs · Gmail escalation)
 */
export const ENDPOINTS = {
  chat: "/api/chat",                                   // POST  ChatRequest -> ChatResponse (Managing Agent routes it)
  orders: "/api/orders",                               // GET   ?email=  -> Order[]          (Order Agent, xlsx)
  order: (id: string) => `/api/orders/${encodeURIComponent(id)}`, // GET -> Order
  cart: "/api/cart",                                   // GET   -> Cart                      (Order Agent, cart)
  cartItems: "/api/cart/items",                        // POST  {product_id, quantity} -> Cart (append)
  cartItem: (id: string) => `/api/cart/items/${encodeURIComponent(id)}`, // PUT {quantity} / DELETE -> Cart
  faqStats: "/api/faqs/stats",                        // GET   -> KnowledgeStats         (vector index size)
  faqs: "/api/faqs",                                   // GET   ?q= -> Faq[]                 (Support Agent, FAQ docs)
  escalations: "/api/escalations",                     // POST  EscalationRequest -> EscalationTicket (Gmail)
} as const;
