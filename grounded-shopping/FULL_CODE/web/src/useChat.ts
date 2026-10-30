import { useCallback, useRef, useState } from "react";
import { resetConversation, sendMessage, type Adjustment, type ChatResponse } from "./api";
import { usePreference } from "./usePreference";

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  response?: ChatResponse;
  error?: string;
}

function newId(): string {
  return crypto.randomUUID();
}

/** Conversation state lives on the server; the browser keeps only the visible transcript. */
export function useChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [pending, setPending] = useState(false);
  const [natural, setNatural] = usePreference("pucho.naturalReplies", true);
  const conversationId = useRef(newId());

  const send = useCallback(
    async (text: string, productId?: string, adjust?: Adjustment) => {
      const message = text.trim();
      if (!message || pending) return;
      setMessages((current) => [...current, { id: newId(), role: "user", text: message }]);
      setPending(true);
      try {
        const response = await sendMessage(
          conversationId.current,
          message,
          natural,
          productId,
          adjust,
        );
        setMessages((current) => [
          ...current,
          { id: newId(), role: "assistant", text: response.text, response },
        ]);
      } catch (error) {
        const reason = error instanceof Error ? error.message : "Something went wrong";
        setMessages((current) => [
          ...current,
          { id: newId(), role: "assistant", text: "", error: reason },
        ]);
      } finally {
        setPending(false);
      }
    },
    [natural, pending],
  );

  const reset = useCallback(async () => {
    const old = conversationId.current;
    conversationId.current = newId();
    setMessages([]);
    await resetConversation(old).catch(() => undefined);
  }, []);

  return { messages, pending, natural, setNatural, send, reset };
}
