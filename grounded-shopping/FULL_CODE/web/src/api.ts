// Typed client for the FastAPI backend. All facts shown in the UI come from these payloads.

export type Action = "answer" | "clarify" | "refuse";

export interface Product {
  id: string;
  title: string;
  brand: string;
  category: string;
  price: number;
  mrp: number;
  discount: number;
  discount_pct: number;
  stock: "in_stock" | "low_stock" | "out_of_stock" | string;
  rating: number | null;
  reviews: number;
  colour: string | null;
  attributes: Record<string, string | number | boolean | string[]>;
}

export interface PolicyCitation {
  section: string;
  title: string;
  text: string;
}

/** Add or drop one requirement exactly, without re-reading text. */
export interface Adjustment {
  kind: "refine" | "relax";
  field: string;
  op?: "eq" | "lt" | "lte" | "gte" | "in";
  value?: string | number | boolean;
}

export interface QuickReply {
  label: string;
  message: string;
  /** Set when the option is a specific product; empty for suggestions like a category. */
  product_id: string;
  adjust?: Adjustment;
}

export interface ChatResponse {
  conversation_id: string;
  action: Action;
  text: string;
  text_source: "model_verified" | "template_fallback" | "template";
  text_check: string;
  template_text: string;
  products: Product[];
  total_matches: number;
  policy: PolicyCitation[];
  options: QuickReply[];
  reason: string;
  carried_request: string;
  understood: {
    intent: string | null;
    category: string | null;
    brand: string | null;
    product_line: string | null;
    constraints: string[];
    asked: string[];
  };
  metrics: {
    engine_ms: number;
    reply_ms: number;
    total_ms: number;
    tokens_in: number;
    tokens_out: number;
  };
}

export interface Health {
  status: string;
  model_ready: boolean;
  products: number;
  policy_sections: number;
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.detail ?? `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export function sendMessage(
  conversationId: string,
  message: string,
  natural: boolean,
  productId?: string,
  adjust?: Adjustment,
) {
  return post<ChatResponse>("/api/chat", {
    conversation_id: conversationId,
    message,
    natural,
    product_id: productId,
    adjust,
  });
}

export function resetConversation(conversationId: string) {
  return post<{ status: string }>("/api/reset", { conversation_id: conversationId });
}

export async function fetchHealth(): Promise<Health> {
  const response = await fetch("/api/health");
  if (!response.ok) throw new Error("Backend unavailable");
  return response.json() as Promise<Health>;
}

export interface CatalogueCategory {
  name: string;
  count: number;
}

export interface CataloguePage {
  total: number;
  offset: number;
  items: Product[];
  categories: CatalogueCategory[];
}

export async function fetchProducts(
  query: string,
  category: string,
  offset: number,
  signal?: AbortSignal,
): Promise<CataloguePage> {
  const params = new URLSearchParams({ q: query, category, offset: String(offset), limit: "40" });
  const response = await fetch(`/api/products?${params}`, { signal });
  if (!response.ok) throw new Error("Could not load the catalogue");
  return response.json() as Promise<CataloguePage>;
}
