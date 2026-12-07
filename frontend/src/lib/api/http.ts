import type {
  Cart, ChatRequest, ChatResponse, EscalationRequest, EscalationTicket, Faq, KnowledgeStats, Order, Product, Profile, UploadedFile,
} from "../types";
import { getUserId } from "../session";
import { ENDPOINTS } from "./endpoints";
import type { SupportApi } from "./index";

const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  /** `body` is the full JSON error, e.g. {detail, ticket} for a duplicate escalation or {detail, substitutes}. */
  constructor(public status: number, message: string, public body: Record<string, unknown> = {}) {
    super(message);
  }
}

// Fired on window whenever reachability changes, so the app shell can show an "API offline" banner.
export const API_STATUS_EVENT = "nova:api-status";
let online: boolean | null = null;
function setOnline(next: boolean) {
  if (online === next || typeof window === "undefined") return;
  online = next;
  window.dispatchEvent(new CustomEvent(API_STATUS_EVENT, { detail: { online: next, base: BASE } }));
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    const form = init?.body instanceof FormData; // the browser sets the multipart boundary itself
    res = await fetch(`${BASE}${path}`, {
      ...init,
      headers: { ...(form ? {} : { "Content-Type": "application/json" }), "X-User-Id": getUserId(), ...(init?.headers ?? {}) },
    });
  } catch {
    // Network failure (backend not running, wrong URL, CORS): no HTTP status to report.
    setOnline(false);
    throw new ApiError(0, `Can't reach the NovaShop API at ${BASE}. Is the backend running?`);
  }
  setOnline(true);
  if (!res.ok) {
    let detail: unknown = res.statusText;
    let body: Record<string, unknown> = {};
    try {
      body = await res.json();
      detail = body.detail ?? detail; // FastAPI puts errors in `detail`
    } catch {}
    throw new ApiError(res.status, typeof detail === "string" ? detail : "Please check the form and try again.", body);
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
  listUsers: () => request<Profile[]>(ENDPOINTS.users),
  searchProducts: ({ q = "", category = "", inStock } = {}) => {
    const params = new URLSearchParams({ q });
    if (category) params.set("category", category);
    if (inStock !== undefined) params.set("in_stock", String(inStock));
    return request<Product[]>(`${ENDPOINTS.catalog}?${params}`);
  },
  substitutes: (product_id) => request<Product[]>(ENDPOINTS.substitutes(product_id)),
  uploadAttachment: (file, conversation_id) => {
    const body = new FormData();
    body.append("file", file);
    if (conversation_id) body.append("conversation_id", conversation_id);
    return request<UploadedFile>(ENDPOINTS.attachments, { method: "POST", body });
  },
};
