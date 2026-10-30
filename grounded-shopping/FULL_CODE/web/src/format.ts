// Display helpers. They format values from the API; they never compute new facts.

const inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });

export function rupees(value: number): string {
  return `₹${inr.format(value)}`;
}

export const STOCK_LABEL: Record<string, string> = {
  in_stock: "In stock",
  low_stock: "Few left",
  out_of_stock: "Out of stock",
};

export function attributeLabel(key: string): string {
  return key
    .replace(/_(inr|l|ml|mm|cm|in|w|g|kg|m|mah|months|hours|min)$/, (_, unit) => ` (${unit})`)
    .replace(/_/g, " ");
}

export function attributeValue(value: string | number | boolean | string[]): string {
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (Array.isArray(value)) return value.join(", ");
  return String(value);
}

export function seconds(ms: number): string {
  return `${(ms / 1000).toFixed(1)}s`;
}

export function compact(n: number): string {
  return n >= 1000 ? `${(n / 1000).toFixed(1)}k` : String(n);
}

const NAMED_COLOURS: Record<string, string> = {
  beige: "#d8c3a5",
  charcoal: "#36454f",
  cream: "#f3e9d2",
  lavender: "#b9a7e0",
  maroon: "#7a1f2b",
  mustard: "#d4a017",
  navy: "#1f2f5a",
  olive: "#6b7a2f",
  peach: "#f4b894",
  teal: "#1b7f7a",
  wine: "#6d1a36",
  assorted: "conic-gradient(#e8820c, #1b7f7a, #6d5bd0, #e8820c)",
  multicolour: "conic-gradient(#e8820c, #1b7f7a, #6d5bd0, #e8820c)",
};

/** CSS background for a catalogue colour name; unknown names fall back to a neutral tone. */
export function swatch(colour: string | null): string {
  if (!colour) return "var(--surface-3)";
  const key = colour.toLowerCase();
  if (NAMED_COLOURS[key]) return NAMED_COLOURS[key];
  return CSS.supports("color", key) ? key : "var(--surface-3)";
}
