import { useState } from "react";
import type { Product } from "../api";
import { STOCK_LABEL, attributeLabel, attributeValue, rupees, swatch } from "../format";

const MAX_ATTRIBUTES = 4;

/** Front-end only for now: confirms the request visually; nothing is sent or stored. */
function NotifyButton() {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      className={`notify${done ? " done" : ""}`}
      onClick={() => setDone(true)}
      disabled={done}
      aria-live="polite"
    >
      {done ? (
        <>
          <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden>
            <path className="tick" d="M5 12.5l4.5 4.5L19 7.5" />
          </svg>
          We'll notify you
        </>
      ) : (
        "Notify me"
      )}
    </button>
  );
}

/** A catalogue product exactly as stored. Out-of-stock items stay visible but are marked. */
export function ProductCard({ product }: { product: Product }) {
  const soldOut = product.stock === "out_of_stock";
  const attributes = Object.entries(product.attributes).slice(0, MAX_ATTRIBUTES);
  return (
    <article className={`product${soldOut ? " sold-out" : ""}`}>
      <header className="product-head">
        <span
          className="swatch"
          style={{ background: swatch(product.colour) }}
          title={product.colour ?? "No colour listed"}
          aria-hidden
        />
        <div>
          <span className="kicker">
            {product.brand} · {product.category}
          </span>
          <h3>{product.title}</h3>
        </div>
      </header>

      <div className="price-line">
        <strong>{rupees(product.price)}</strong>
        {product.discount > 0 && (
          <>
            <s>{rupees(product.mrp)}</s>
            <span className="off">{product.discount_pct}% off</span>
          </>
        )}
      </div>

      <div className="badges">
        <span className={`badge stock-${product.stock}`}>
          {STOCK_LABEL[product.stock] ?? product.stock}
        </span>
        {product.rating !== null && (
          <span className="badge rating" title={`${product.reviews} reviews`}>
            ★ {product.rating.toFixed(1)} <small>({product.reviews})</small>
          </span>
        )}
      </div>

      {soldOut && (
        <div className="sold-out-row">
          <p className="sold-out-note">Can't be ordered right now (policy 2.5).</p>
          <NotifyButton />
        </div>
      )}

      {attributes.length > 0 && (
        <dl className="specs">
          {attributes.map(([key, value]) => (
            <div key={key}>
              <dt>{attributeLabel(key)}</dt>
              <dd>{attributeValue(value)}</dd>
            </div>
          ))}
        </dl>
      )}
      <code className="sku">{product.id}</code>
    </article>
  );
}
