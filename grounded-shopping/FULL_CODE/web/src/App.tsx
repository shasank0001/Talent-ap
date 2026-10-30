import { useCallback, useEffect, useRef, useState } from "react";
import { fetchHealth, type Health, type QuickReply } from "./api";
import { AssistantMessage } from "./components/AssistantMessage";
import { Composer } from "./components/Composer";
import { DevStrip } from "./components/DevStrip";
import { EmptyState } from "./components/EmptyState";
import { ProductsDrawer } from "./components/ProductsDrawer";
import { useChat } from "./useChat";
import { usePreference } from "./usePreference";

function useHealth() {
  const [health, setHealth] = useState<Health | null>(null);
  const [offline, setOffline] = useState(false);
  useEffect(() => {
    const check = () =>
      fetchHealth()
        .then((value) => {
          setHealth(value);
          setOffline(false);
        })
        .catch(() => setOffline(true));
    check();
    const timer = window.setInterval(check, 15000);
    return () => window.clearInterval(timer);
  }, []);
  return { health, offline };
}

export default function App() {
  const { messages, pending, natural, setNatural, send, reset } = useChat();
  const { health, offline } = useHealth();
  const [dev, setDev] = usePreference("pucho.devMode", false);
  const [catalogueOpen, setCatalogueOpen] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);
  const responses = messages.flatMap((m) => (m.response ? [m.response] : []));
  const closeCatalogue = useCallback(() => setCatalogueOpen(false), []);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, pending]);

  function choose(option: QuickReply) {
    // Products resolve by ID and refinements apply exactly; plain suggestions are sent as text.
    if (option.product_id) send(option.label, option.product_id);
    else if (option.adjust) send(option.message, undefined, option.adjust);
    else send(option.message);
  }

  return (
    <div className="app">
      <header className="bar">
        <button type="button" className="wordmark" onClick={reset} title="New conversation">
          <span className="dot" aria-hidden />
          pucho
          <small>by Saffron</small>
        </button>
        <nav className="bar-actions">
          {offline && <span className="offline">offline</span>}
          <button
            type="button"
            className="text-button primary"
            onClick={() => setCatalogueOpen(true)}
          >
            Products
          </button>
          <button type="button" className="text-button" onClick={reset} disabled={!messages.length}>
            New chat
          </button>
          <button
            type="button"
            className={`icon-button${dev ? " on" : ""}`}
            aria-pressed={dev}
            aria-label="Developer details"
            title="Developer details"
            onClick={() => setDev(!dev)}
          >
            {"</>"}
          </button>
        </nav>
      </header>

      {dev && (
        <DevStrip responses={responses} health={health} natural={natural} onNatural={setNatural} />
      )}

      <main className="conversation" aria-live="polite">
        {messages.length === 0 ? (
          <EmptyState onPick={send} />
        ) : (
          <div className="thread">
            {messages.map((message) =>
              message.role === "user" ? (
                <p key={message.id} className="user">
                  {message.text}
                </p>
              ) : message.error ? (
                <p key={message.id} className="error" role="alert">
                  {message.error}. Please try again.
                </p>
              ) : (
                <AssistantMessage
                  key={message.id}
                  response={message.response!}
                  onOption={choose}
                  disabled={pending}
                  dev={dev}
                />
              ),
            )}
            {pending && (
              <p className="thinking" aria-label="Looking">
                <span />
                <span />
                <span />
              </p>
            )}
            <div ref={bottom} />
          </div>
        )}
      </main>

      <footer className="dock">
        <Composer onSend={send} disabled={pending || offline} />
      </footer>

      {catalogueOpen && <ProductsDrawer onClose={closeCatalogue} />}
    </div>
  );
}
