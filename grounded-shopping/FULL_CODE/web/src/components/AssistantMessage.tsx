import type { ChatResponse, QuickReply } from "../api";
import { compact, seconds } from "../format";
import { PolicyText } from "./PolicyText";
import { ProductCard } from "./ProductCard";

const ACTION_LABEL = {
  answer: "Answer",
  clarify: "Which one?",
  refuse: "Not available",
} as const;

interface Props {
  response: ChatResponse;
  onOption: (option: QuickReply) => void;
  disabled: boolean;
  dev: boolean;
}

function Trace({ response }: { response: ChatResponse }) {
  const { understood, metrics } = response;
  const plan = [
    understood.intent,
    understood.category,
    understood.brand,
    understood.product_line,
    ...understood.constraints,
  ].filter(Boolean);
  return (
    <details className="trace">
      <summary className="mono">
        {response.action} · {response.reason.replace(/_/g, " ") || "—"} ·{" "}
        {response.text_source.replace(/_/g, " ")} · {seconds(metrics.total_ms)} ·{" "}
        {compact(metrics.tokens_in)}/{compact(metrics.tokens_out)} tok
      </summary>
      <dl className="mono">
        {response.carried_request && (
          <>
            <dt>read as</dt>
            <dd>{response.carried_request}</dd>
          </>
        )}
        <dt>understood</dt>
        <dd>{plan.join(" · ") || "—"}</dd>
        <dt>timing</dt>
        <dd>
          engine {seconds(metrics.engine_ms)} · wording {seconds(metrics.reply_ms)}
        </dd>
        {response.text_check && (
          <>
            <dt>wording check</dt>
            <dd>{response.text_check}</dd>
          </>
        )}
        <dt>exact text</dt>
        <dd className="pre">{response.template_text}</dd>
      </dl>
    </details>
  );
}

export function AssistantMessage({ response, onOption, disabled, dev }: Props) {
  const { products, policy, options } = response;
  const more =
    response.reason === "matching_options" ? response.total_matches - products.length : 0;
  return (
    <article className="assistant">
      <span className={`label label-${response.action}`}>{ACTION_LABEL[response.action]}</span>
      <p className="reply">{response.text}</p>

      {products.length > 0 && (
        <div className="product-grid" aria-label="Products">
          {products.map((product) => (
            <ProductCard key={product.id} product={product} />
          ))}
        </div>
      )}
      {more > 0 && (
        <p className="note">+{more} more match. Narrow it down below or keep chatting.</p>
      )}

      {policy.map((citation) => (
        <blockquote key={citation.section} className="policy">
          <cite>
            §{citation.section} {citation.title}
          </cite>
          <PolicyText text={citation.text} />
        </blockquote>
      ))}

      {options.length > 0 && (
        <div className="options" role="group" aria-label="Suggestions">
          {options.map((option) => (
            <button
              key={option.label}
              type="button"
              disabled={disabled}
              onClick={() => onOption(option)}
            >
              {option.label}
            </button>
          ))}
        </div>
      )}

      {dev && <Trace response={response} />}
    </article>
  );
}
