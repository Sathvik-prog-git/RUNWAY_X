import { useEffect, useRef, useState, type FormEvent } from "react";
import { Bot, Loader2, Send, Trash2, User } from "lucide-react";
import {
  clearAiChatHistory,
  getAiChatHistory,
  sendAiChatMessage,
  type AiChatMessage,
} from "../../services/operationsApi";
import { BTN_PRIMARY, FIELD } from "../transactions/fieldStyles.js";

const QUICK_PROMPTS = [
  "What is my cash runway?",
  "Which invoices are overdue?",
  "What are my upcoming bills?",
  "Summarize orders & manufacturing",
  "What should I do next?",
];

function renderFormatted(text: string) {
  return text.split("\n").map((line, i) => (
    <p key={i} className={i > 0 ? "mt-1" : ""}>
      {line.split(/(\*\*[^*]+\*\*)/g).map((part, j) =>
        part.startsWith("**") && part.endsWith("**") ? (
          <strong key={j} className="font-semibold text-white">{part.slice(2, -2)}</strong>
        ) : (
          <span key={j}>{part}</span>
        )
      )}
    </p>
  ));
}

export default function AiChatPanel({ compact = false }: { compact?: boolean }) {
  const [messages, setMessages] = useState<AiChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    getAiChatHistory()
      .then((res) => setMessages(res.messages))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  async function submitText(text: string) {
    const trimmed = text.trim();
    if (!trimmed || sending) return;
    setError("");
    setInput("");
    const tempUser: AiChatMessage = {
      id: Date.now(),
      role: "user",
      content: trimmed,
      createdAt: Math.floor(Date.now() / 1000),
    };
    setMessages((prev) => [...prev, tempUser]);
    setSending(true);
    try {
      const reply = await sendAiChatMessage(trimmed);
      setMessages((prev) => [...prev, reply]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not reach AI copilot.");
    } finally {
      setSending(false);
    }
  }

  async function handleClear() {
    try {
      await clearAiChatHistory();
      setMessages([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not clear chat.");
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    submitText(input);
  }

  return (
    <div className={`flex flex-col ${compact ? "h-[460px]" : "h-[440px]"}`}>
      <div className="mb-2 flex items-center justify-between gap-2 text-xs text-slate-400">
        <span>RUNWAY X Financial Copilot · live company data</span>
        {messages.length > 0 && (
          <button type="button" onClick={handleClear} className="inline-flex items-center gap-1 hover:text-bad">
            <Trash2 className="h-3.5 w-3.5" /> Clear
          </button>
        )}
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto rounded-xl border border-sky-400/15 bg-navy-950/60 p-3">
        {loading ? (
          <p className="flex items-center gap-2 text-xs text-slate-400"><Loader2 className="h-3.5 w-3.5 animate-spin" /> Loading conversation…</p>
        ) : messages.length === 0 ? (
          <div className="space-y-3 py-4 text-center">
            <Bot className="mx-auto h-9 w-9 text-brand-sky" strokeWidth={1.5} />
            <p className="text-sm font-medium text-slate-200">Ask me anything about your cash flow, invoices, orders, or manufacturing.</p>
            <div className="flex flex-wrap justify-center gap-2">
              {QUICK_PROMPTS.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => submitText(q)}
                  className="rounded-full border border-sky-400/30 bg-navy-900/70 px-3 py-1 text-xs text-brand-sky transition hover:border-brand-cyan hover:text-white"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((m) => (
            <div key={m.id} className={`flex gap-2.5 ${m.role === "user" ? "justify-end" : "justify-start"}`}>
              {m.role === "assistant" && (
                <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-sky/20 text-brand-sky">
                  <Bot className="h-4 w-4" />
                </span>
              )}
              <div
                className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed ${
                  m.role === "user"
                    ? "bg-nav-active text-white"
                    : "border border-sky-400/20 bg-navy-900/90 text-slate-200"
                }`}
              >
                {renderFormatted(m.content)}
                {m.sources && m.sources.length > 0 && (
                  <p className="mt-2 border-t border-sky-400/15 pt-1 text-[10px] text-slate-400">
                    Sources: {m.sources.join(" · ")}
                  </p>
                )}
              </div>
              {m.role === "user" && (
                <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-blue/30 text-brand-sky">
                  <User className="h-4 w-4" />
                </span>
              )}
            </div>
          ))
        )}
        {sending && (
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-brand-sky" /> Analyzing live data…
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {error && <p role="alert" className="mt-2 text-xs text-red-200">{error}</p>}

      {messages.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {QUICK_PROMPTS.slice(0, 3).map((q) => (
            <button
              key={q}
              type="button"
              disabled={sending}
              onClick={() => submitText(q)}
              className="rounded-full border border-sky-400/20 px-2.5 py-0.5 text-[11px] text-slate-300 hover:border-brand-cyan hover:text-white"
            >
              {q}
            </button>
          ))}
        </div>
      )}

      <form onSubmit={onSubmit} className="mt-3 flex gap-2">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about cash runway, overdue invoices, orders, production…"
          className={`${FIELD} flex-1`}
          disabled={sending}
        />
        <button type="submit" disabled={sending || !input.trim()} className={BTN_PRIMARY} aria-label="Send message">
          <Send className="h-4 w-4" />
        </button>
      </form>
    </div>
  );
}
