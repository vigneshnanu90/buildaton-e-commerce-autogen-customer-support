"use client";

import { useEffect, useState } from "react";
import { Loader2, Search } from "lucide-react";
import { api } from "@/lib/api";
import { ApiError } from "@/lib/api/http";
import { money } from "@/lib/format";
import type { Product } from "@/lib/types";
import { useCart } from "./providers";
import { Card } from "./ui";

export function StockPill({ product }: { product: Product }) {
  if (!product.in_stock)
    return <span className="rounded-full bg-red-400/15 px-2 py-0.5 text-[10.5px] font-medium text-red-300">Out of stock</span>;
  const low = product.stock != null && product.stock <= 10;
  return (
    <span className={`rounded-full px-2 py-0.5 text-[10.5px] font-medium ${low ? "bg-amber/15 text-amber" : "bg-mint/15 text-mint"}`}>
      {low ? `Only ${product.stock} left` : "In stock"}
    </span>
  );
}

/** One product with its stock and an Add to cart button. Out of stock: a button that lists substitutes. */
export function ProductCard({ product, compact = false }: { product: Product; compact?: boolean }) {
  const { setCart } = useCart();
  const [state, setState] = useState<"idle" | "adding" | "added">("idle");
  const [error, setError] = useState<string | null>(null);
  const [subs, setSubs] = useState<Product[] | null>(null);

  const add = async () => {
    setState("adding");
    setError(null);
    try {
      setCart(await api.addToCart(product.product_id));
      setState("added");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't add it. Please try again.");
      setState("idle");
    }
  };
  const alternatives = async () => setSubs(await api.substitutes(product.product_id).catch(() => []));

  return (
    <div className={compact ? "" : "flex h-full flex-col"} data-testid={`product-${product.product_id}`}>
      <div className="flex items-center gap-3">
        <span className={`grid shrink-0 place-items-center rounded-lg bg-white/10 ${compact ? "size-10 text-xl" : "size-12 text-2xl"}`}>{product.image}</span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium">{product.name}</p>
          <p className="flex flex-wrap items-center gap-1.5 text-xs text-muted">
            {product.brand} · {money(product.price)} <StockPill product={product} />
          </p>
        </div>
        {product.in_stock ? (
          <button onClick={add} disabled={state === "adding"} aria-label={`Add ${product.name} to cart`}
            className="shrink-0 rounded-lg border border-line px-2.5 py-1.5 text-xs hover:border-violet/50 hover:bg-violet/10 disabled:opacity-50">
            {state === "adding" ? <Loader2 className="size-3.5 animate-spin" /> : state === "added" ? "Added ✓" : "Add to cart"}
          </button>
        ) : subs === null ? (
          <button onClick={alternatives} aria-label={`Show alternatives to ${product.name}`}
            className="shrink-0 rounded-lg border border-amber/40 px-2.5 py-1.5 text-xs text-amber hover:bg-amber/10">Alternatives</button>
        ) : null}
      </div>
      {error && <p role="alert" className="mt-1.5 text-xs text-red-300">{error}</p>}
      {subs && (
        <div className="mt-2 rounded-lg border border-line bg-white/[0.03] p-2">
          <p className="mb-1.5 text-[11px] text-muted">{subs.length ? "In stock from other brands:" : "No alternatives in stock right now."}</p>
          <ul className="space-y-2">{subs.map((s) => <li key={s.product_id}><ProductCard product={s} compact /></li>)}</ul>
        </div>
      )}
    </div>
  );
}

const CATEGORIES = ["Bags", "Electronics", "Footwear", "Clothing", "Accessories", "Fitness", "Home", "Outdoors"];

/** Search the 200-product catalog; sold-out products offer substitutes from other brands. */
export function CatalogBrowser() {
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [results, setResults] = useState<Product[] | null>(null);
  const [total, setTotal] = useState<number | null>(null);

  useEffect(() => {
    const t = setTimeout(() => {
      api.searchProducts({ q, category }).then((r) => { setResults(r.slice(0, 12)); setTotal(r.length); })
        .catch(() => { setResults([]); setTotal(0); });
    }, 250);
    return () => clearTimeout(t);
  }, [q, category]);

  const field = "rounded-xl border border-line bg-white/[0.04] px-3 py-2 text-sm focus:border-violet/60 focus:outline-none";
  return (
    <section aria-label="Catalog">
      <div className="mb-3 flex flex-wrap items-end justify-between gap-3">
        <h2 className="font-semibold">Browse the catalog {total != null && <span className="text-sm font-normal text-muted">· {total} products</span>}</h2>
        <div className="flex flex-wrap gap-2">
          <label className="relative">
            <span className="sr-only">Search products</span>
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search, e.g. headphones or Sonora" className={`${field} w-60 pl-9`} />
          </label>
          <label>
            <span className="sr-only">Category</span>
            <select value={category} onChange={(e) => setCategory(e.target.value)} className={field}>
              <option value="">All categories</option>
              {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
            </select>
          </label>
        </div>
      </div>
      {results === null ? null : results.length === 0 ? (
        <p className="text-sm text-muted">No products match.</p>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {results.map((p) => <Card key={p.product_id} className="p-3"><ProductCard product={p} /></Card>)}
        </div>
      )}
      {total != null && total > 12 && <p className="mt-2 text-xs text-muted">Showing 12 of {total}. Refine the search to see others.</p>}
    </section>
  );
}
