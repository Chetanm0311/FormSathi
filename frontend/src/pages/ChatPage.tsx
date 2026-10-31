import { useEffect, useRef, useState } from "react";
import { Send, RotateCcw, Globe, FileText, ChevronRight } from "lucide-react";
import { useChatStore } from "../store/chatStore";
import clsx from "clsx";

const QUICK_PROMPTS = [
  "I need an Income Certificate",
  "मला जात प्रमाणपत्र हवे आहे",
  "NCL certificate ke liye apply karna hai",
  "I need a Non-Creamy Layer certificate for college",
];

const LANG_OPTIONS = [
  { code: "en", label: "English" },
  { code: "hi", label: "हिंदी" },
  { code: "mr", label: "मराठी" },
];

const STEP_LABELS: Record<string, string> = {
  GREETING: "Getting started",
  SERVICE_IDENTIFIED: "Certificate identified",
  ELIGIBILITY_PENDING: "Checking eligibility…",
  ELIGIBILITY_ASSESSED: "Eligibility confirmed ✓",
  DOCUMENTS_PENDING: "Documents needed",
  DOCUMENTS_UPLOADED: "Documents uploaded",
  DOCUMENTS_VALIDATED: "Documents validated ✓",
  DRAFT_READY: "Draft ready",
  AWAITING_APPROVAL: "Awaiting your approval",
  READY_FOR_PORTAL: "Ready for submission",
  COMPLETE: "Complete ✓",
};

export default function ChatPage() {
  const {
    messages,
    isLoading,
    send,
    reset,
    language,
    setLanguage,
    currentStep,
    certificateType,
    pendingQuestions,
    suggestedDocuments,
  } = useChatStore();

  const [input, setInput] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = async () => {
    if (!input.trim() || isLoading) return;
    const msg = input.trim();
    setInput("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";
    await send(msg);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleTextareaChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInput(e.target.value);
    // Auto-grow textarea
    e.target.style.height = "auto";
    e.target.style.height = `${Math.min(e.target.scrollHeight, 128)}px`;
  };

  const handleReset = async () => {
    await reset();
  };

  const certLabel = certificateType
    ? certificateType.replace(/_/g, " ").replace("CERT", "Certificate")
    : null;

  return (
    <div className="flex h-full">
      {/* ── Main chat area ─────────────────────────────────── */}
      <div className="flex flex-col flex-1 min-w-0">
        {/* Header */}
        <div className="bg-white border-b border-gray-100 px-6 py-3 flex items-center justify-between flex-shrink-0">
          <div className="flex items-center gap-3">
            <div>
              <h1 className="font-semibold text-gray-900 text-sm">AI Certificate Assistant</h1>
              {certLabel && currentStep && (
                <p className="text-xs text-brand-600 mt-0.5">
                  {certLabel} · {STEP_LABELS[currentStep] ?? currentStep}
                </p>
              )}
            </div>
          </div>
          <div className="flex items-center gap-3">
            {/* Language switcher */}
            <div className="flex items-center gap-0.5 bg-gray-100 rounded-lg p-1">
              <Globe size={13} className="text-gray-400 ml-1" />
              {LANG_OPTIONS.map((l) => (
                <button
                  key={l.code}
                  onClick={() => setLanguage(l.code)}
                  className={clsx(
                    "px-2 py-1 text-xs rounded-md font-medium transition-colors",
                    language === l.code
                      ? "bg-white text-brand-700 shadow-sm"
                      : "text-gray-500 hover:text-gray-700"
                  )}
                >
                  {l.label}
                </button>
              ))}
            </div>
            <button
              onClick={handleReset}
              className="text-gray-400 hover:text-gray-600 transition-colors p-1 rounded"
              title="Start new conversation"
            >
              <RotateCcw size={16} />
            </button>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-auto px-6 py-6 space-y-4 bg-gray-50">
          {messages.length === 0 && (
            <div className="text-center py-12">
              <div className="text-5xl mb-4">🪔</div>
              <h2 className="text-xl font-semibold text-gray-900 mb-2">
                Namaste! I'm FormSathi
              </h2>
              <p className="text-gray-500 mb-8 max-w-md mx-auto text-sm leading-relaxed">
                I help you prepare applications for Maharashtra government
                certificates — Income, Caste, and Non-Creamy Layer. Just tell
                me what you need!
              </p>
              <div className="flex flex-wrap gap-2 justify-center max-w-xl mx-auto">
                {QUICK_PROMPTS.map((p) => (
                  <button
                    key={p}
                    onClick={() => send(p)}
                    className="bg-white hover:bg-brand-50 hover:text-brand-700 hover:border-brand-300 text-gray-700 text-sm px-4 py-2 rounded-full border border-gray-200 transition-all shadow-sm"
                  >
                    {p}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg) => (
            <div
              key={msg.id}
              className={clsx("flex", msg.role === "user" ? "justify-end" : "justify-start")}
            >
              {msg.role === "assistant" && (
                <div className="w-8 h-8 rounded-full bg-brand-600 flex items-center justify-center text-sm flex-shrink-0 mr-2 mt-1 shadow-sm">
                  🪔
                </div>
              )}
              <div
                className={clsx(
                  "max-w-[72%] rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-sm",
                  msg.role === "user"
                    ? "bg-brand-600 text-white rounded-br-sm"
                    : "bg-white text-gray-800 border border-gray-100 rounded-bl-sm"
                )}
              >
                <p className="whitespace-pre-wrap">{msg.content}</p>
                <p
                  className={clsx(
                    "text-xs mt-1.5",
                    msg.role === "user" ? "text-brand-200" : "text-gray-400"
                  )}
                >
                  {msg.timestamp.toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </p>
              </div>
            </div>
          ))}

          {/* Typing indicator */}
          {isLoading && (
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-full bg-brand-600 flex items-center justify-center text-sm shadow-sm">
                🪔
              </div>
              <div className="bg-white border border-gray-100 shadow-sm rounded-2xl rounded-bl-sm px-4 py-3">
                <div className="flex gap-1 items-center">
                  {[0, 1, 2].map((i) => (
                    <span
                      key={i}
                      className="w-2 h-2 bg-gray-300 rounded-full animate-bounce"
                      style={{ animationDelay: `${i * 160}ms` }}
                    />
                  ))}
                </div>
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Input */}
        <div className="bg-white border-t border-gray-100 px-4 py-3 flex-shrink-0">
          <div className="flex gap-2 items-end">
            <textarea
              ref={textareaRef}
              value={input}
              onChange={handleTextareaChange}
              onKeyDown={handleKeyDown}
              placeholder="Type your message… (English / हिंदी / मराठी)"
              rows={1}
              className="flex-1 input resize-none min-h-[42px] max-h-32 py-2.5 text-sm"
            />
            <button
              onClick={handleSend}
              disabled={!input.trim() || isLoading}
              className="btn-primary p-2.5 flex-shrink-0 rounded-xl"
              aria-label="Send message"
            >
              <Send size={18} />
            </button>
          </div>
          <p className="text-xs text-gray-400 mt-1.5 px-1">
            Enter to send · FormSathi is a preparation assistant, not the official portal
          </p>
        </div>
      </div>

      {/* ── Right sidebar — context panel ──────────────────── */}
      {(pendingQuestions.length > 0 || suggestedDocuments.length > 0 || certLabel) && (
        <div className="w-64 border-l border-gray-100 bg-white flex-shrink-0 overflow-auto">
          <div className="p-4 space-y-5">
            {/* Certificate badge */}
            {certLabel && (
              <div>
                <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">
                  Certificate
                </p>
                <span className="badge bg-brand-100 text-brand-700 text-xs px-3 py-1">
                  {certLabel}
                </span>
                {currentStep && (
                  <p className="text-xs text-gray-500 mt-1.5">
                    {STEP_LABELS[currentStep] ?? currentStep}
                  </p>
                )}
              </div>
            )}

            {/* Pending questions */}
            {pendingQuestions.length > 0 && (
              <div>
                <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">
                  Still needed
                </p>
                <ul className="space-y-1.5">
                  {pendingQuestions.map((q) => (
                    <li
                      key={q}
                      className="flex items-center gap-2 text-xs text-amber-700 bg-amber-50 rounded-lg px-2.5 py-1.5"
                    >
                      <ChevronRight size={12} className="flex-shrink-0" />
                      {q}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Suggested documents */}
            {suggestedDocuments.length > 0 && (
              <div>
                <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">
                  Documents needed
                </p>
                <ul className="space-y-1.5">
                  {suggestedDocuments.map((d) => (
                    <li
                      key={d}
                      className="flex items-start gap-2 text-xs text-gray-600 bg-gray-50 rounded-lg px-2.5 py-1.5"
                    >
                      <FileText size={12} className="flex-shrink-0 mt-0.5 text-brand-500" />
                      {d}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
