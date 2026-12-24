import { useState } from "react";
import { MessageSquareText, Sparkles, X } from "lucide-react";
import AiChatPanel from "./AiChatPanel";

export default function AiChatWidget() {
  const [open, setOpen] = useState(false);

  return (
    <>
      {open && (
        <div
          className="fixed bottom-20 right-5 z-50 w-[min(92vw,420px)] rounded-2xl border border-sky-400/40 bg-navy-900/95 p-4 shadow-glow backdrop-blur-md"
          role="dialog"
          aria-label="RUNWAY X AI Copilot"
        >
          <div className="mb-3 flex items-center justify-between border-b border-sky-400/20 pb-2">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
              <Sparkles className="h-4 w-4 text-brand-cyan" /> AI Financial Copilot
            </h2>
            <button type="button" onClick={() => setOpen(false)} aria-label="Close AI chat" className="text-slate-300 hover:text-white">
              <X className="h-4 w-4" />
            </button>
          </div>
          <AiChatPanel compact />
        </div>
      )}

      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-label={open ? "Close AI chat assistant" : "Open AI chat assistant"}
        className="fixed bottom-5 right-5 z-50 flex items-center gap-2 rounded-full bg-nav-active px-4 py-3 text-sm font-semibold text-white shadow-glow transition hover:brightness-110"
      >
        {open ? <X className="h-5 w-5" /> : <MessageSquareText className="h-5 w-5" />}
        <span className="hidden sm:inline">{open ? "Close AI" : "Ask AI"}</span>
      </button>
    </>
  );
}
