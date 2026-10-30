import { useEffect, useRef, useState } from "react";
import { fetchProducts, type CatalogueCategory, type Product } from "../api";
import { ProductCard } from "./ProductCard";

/** The whole catalogue, exactly as stored, searchable and paged. */
export function ProductsDrawer({ onClose }: { onClose: () => void }) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [items, setItems] = useState<Product[]>([]);
  const [categories, setCategories] = useState<CatalogueCategory[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const search = useRef<HTMLInputElement>(null);

  useEffect(() => {
    search.current?.focus();
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setLoading(true);
      fetchProducts(query, category, 0, controller.signal)
        .then((page) => {
          setItems(page.items);
          setTotal(page.total);
          setCategories(page.categories);
          setError("");
        })
        .catch((reason) => reason.name !== "AbortError" && setError("Couldn't load products."))
        .finally(() => setLoading(false));
    }, 200);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [query, category]);

  function loadMore() {
    setLoading(true);
    fetchProducts(query, category, items.length)
      .then((page) => setItems((current) => [...current, ...page.items]))
      .catch(() => setError("Couldn't load more products."))
      .finally(() => setLoading(false));
  }

  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <aside
        className="sheet"
        role="dialog"
        aria-modal="true"
        aria-label="Products"
        onClick={(event) => event.stopPropagation()}
      >
        <header className="sheet-head">
          <div>
            <h2>Products</h2>
            <span className="muted">
              {total.toLocaleString("en-IN")} {query || category ? "matching" : "items"}
            </span>
          </div>
          <button type="button" className="text-button" onClick={onClose}>
            Close
          </button>
        </header>
        <div className="sheet-filters">
          <input
            ref={search}
            type="search"
            value={query}
            maxLength={80}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search name, brand or SKU"
            aria-label="Search products"
          />
          <select
            value={category}
            onChange={(event) => setCategory(event.target.value)}
            aria-label="Category"
          >
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c.name} value={c.name}>
                {c.name} ({c.count})
              </option>
            ))}
          </select>
        </div>
        {error && <p className="note">{error}</p>}
        <div className="product-grid catalogue-grid">
          {items.map((product) => (
            <ProductCard key={product.id} product={product} />
          ))}
        </div>
        {!loading && items.length === 0 && !error && <p className="note">No products match.</p>}
        {items.length < total && (
          <button type="button" className="more" disabled={loading} onClick={loadMore}>
            {loading
              ? "Loading…"
              : `Show more (${(total - items.length).toLocaleString("en-IN")} left)`}
          </button>
        )}
      </aside>
    </div>
  );
}
