import type { Cart, ChatRequest, ChatResponse, EscalationRequest, EscalationTicket, Faq, KnowledgeStats, Order } from "../types";
import { ENDPOINTS } from "./endpoints";
import type { SupportApi } from "./index";

const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail ?? detail; // FastAPI puts errors in `detail`
    } catch {}
    throw new ApiError(res.status, String(detail));
  }
  return res.json() as Promise<T>;
}

const json = (body: unknown) => JSON.stringify(body);

export const httpApi: SupportApi = {
  sendMessage: (req: ChatRequest) => request<ChatResponse>(ENDPOINTS.chat, { method: "POST", body: json(req) }),
  listOrders: (email) => request<Order[]>(`${ENDPOINTS.orders}?email=${encodeURIComponent(email)}`),
  getOrder: (id) => request<Order>(ENDPOINTS.order(id)),
  getCart: () => request<Cart>(ENDPOINTS.cart),
  addToCart: (product_id, quantity = 1) =>
    request<Cart>(ENDPOINTS.cartItems, { method: "POST", body: json({ product_id, quantity }) }),
  updateCartItem: (item_id, quantity) =>
    request<Cart>(ENDPOINTS.cartItem(item_id), { method: "PUT", body: json({ quantity }) }),
  removeCartItem: (item_id) => request<Cart>(ENDPOINTS.cartItem(item_id), { method: "DELETE" }),
  searchFaqs: (q = "") => request<Faq[]>(`${ENDPOINTS.faqs}?q=${encodeURIComponent(q)}`),
  faqStats: () => request<KnowledgeStats>(ENDPOINTS.faqStats),
  escalate: (req: EscalationRequest) =>
    request<EscalationTicket>(ENDPOINTS.escalations, { method: "POST", body: json(req) }),
};
