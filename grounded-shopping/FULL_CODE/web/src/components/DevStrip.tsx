import type { ChatResponse, Health } from "../api";
import { compact, seconds } from "../format";

interface Props {
  responses: ChatResponse[];
  health: Health | null;
  natural: boolean;
  onNatural: (value: boolean) => void;
}

function percentile(values: number[], p: number): number {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.min(sorted.length - 1, Math.ceil((p / 100) * sorted.length) - 1)] ?? 0;
}

/** Developer view: session metrics and switches, hidden from shoppers by default. */
export function DevStrip({ responses, health, natural, onNatural }: Props) {
  const latencies = responses.map((r) => r.metrics.total_ms);
  const mean = latencies.length ? latencies.reduce((a, b) => a + b, 0) / latencies.length : 0;
  const tokensIn = responses.reduce((sum, r) => sum + r.metrics.tokens_in, 0);
  const tokensOut = responses.reduce((sum, r) => sum + r.metrics.tokens_out, 0);
  const verified = responses.filter((r) => r.text_source === "model_verified").length;
  return (
    <div className="dev-strip mono" role="region" aria-label="Developer details">
      <span>
        model {health?.model_ready ? "ready" : "offline"} · {health?.products ?? "—"} products ·{" "}
        {health?.policy_sections ?? "—"} policy sections
      </span>
      <span>
        {responses.length} replies · mean {seconds(mean)} · p95 {seconds(percentile(latencies, 95))}{" "}
        · {compact(tokensIn)}/{compact(tokensOut)} tok · wording verified {verified}/
        {responses.length} · ₹0 local
      </span>
      <label className="switch">
        <input
          type="checkbox"
          checked={natural}
          onChange={(event) => onNatural(event.target.checked)}
        />
        natural wording
      </label>
    </div>
  );
}
