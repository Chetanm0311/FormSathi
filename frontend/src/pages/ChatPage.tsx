import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  Send,
  RotateCcw,
  Globe,
  Paperclip,
  CheckCircle,
  Circle,
  X,
  Loader2,
  ExternalLink,
  FileText,
} from "lucide-react";
import toast from "react-hot-toast";
import clsx from "clsx";
import { useChatStore } from "../store/chatStore";
import type { ChatStage, ChecklistItem } from "../types";

const PORTAL_URL = "https://aaplesarkar.mahaonline.gov.in/";
const MAX_UPLOAD_MB = 10;

const START_CHIPS = [
  { label: "Income Certificate", message: "I need an Income Certificate" },
  { label: "Caste Certificate", message: "I need a Caste Certificate" },
  { label: "Non-Creamy Layer Certificate", message: "I need a Non-Creamy Layer certificate" },
];

const LANG_OPTIONS = [
  { code: "en", label: "English" },
  { code: "hi", label: "हिंदी" },
  { code: "mr", label: "मराठी" },
];

const STAGE_LABELS: Record<ChatStage, string> = {
  IDENTIFYING: "Choosing a certificate",
  COLLECTING: "Collecting your details",
  AWAITING_DOCUMENTS: "Waiting for documents",
  READY_TO_SUBMIT: "Ready to submit",
  SUBMITTED: "Submitted (demo)",
  NOT_ELIGIBLE: "Not eligible",
};

const prettyType = (t: string) => t.toLowerCase().replace(/(^|\s)\S/g, (c) => c.toUpperCase());

export default function ChatPage() {
  const {
    messages,
    isLoading,
    isUploading,
    isSubmitting,
    isRestoring,
    send,
    upload,
    removeDocument,
    submit,
    reset,
    language,
    setLanguage,
    certificateType,
    stage,
    collected,
    checklist,
    documents,
    canUpload,
    readyToSubmit,
    submission,
  } = useChatStore();

  const [input, setInput] = useState("");
  const [showAttach, setShowAttach] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const pendingType = useRef<string>("");
  const handledStartKey = useRef<string | null>(null);

  const location = useLocation();
  const navigate = useNavigate();

  const finished = stage === "SUBMITTED" || stage === "NOT_ELIGIBLE";
  const busy = isLoading || isUploading || isSubmitting;
  const missing = checklist.filter((c) => c.status === "MISSING");

  // Coming back to the page (or refreshing it): reload the saved conversation from the server.
  // A dashboard card starts a new conversation instead, so skip the reload in that case.
  useEffect(() => {
    const start = (location.state as { start?: string } | null)?.start;
    if (!start) void useChatStore.getState().restore();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Dashboard cards open the chat with a certificate already chosen.
  useEffect(() => {
    const start = (location.state as { start?: string } | null)?.start;
    if (!start || handledStartKey.current === location.key) return; // StrictMode runs effects twice
    handledStartKey.current = location.key;
    navigate(location.pathname, { replace: true, state: null }); // don't resend on refresh
    const { messages: existing, reset: resetChat, send: sendMsg } = useChatStore.getState();
    void (async () => {
      if (existing.length > 0) await resetChat();
      await sendMsg(start);
    })();
  }, [location, navigate]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading, stage, isSubmitting]);

  // Open the attach tray when documents become the next step; close it when they aren't.
  useEffect(() => {
    setShowAttach(stage === "AWAITING_DOCUMENTS");
  }, [stage]);

  const handleSend = async () => {
    if (!input.trim() || busy || finished) return;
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
    e.target.style.height = "auto";
    e.target.style.height = `${Math.min(e.target.scrollHeight, 128)}px`;
  };

  const chooseFile = (documentType: string) => {
    pendingType.current = documentType;
    fileInputRef.current?.click();
  };

  const handleFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = ""; // allow choosing the same file again
    if (!file || !pendingType.current) return;
    if (file.size > MAX_UPLOAD_MB * 1024 * 1024) {
      toast.error(`File too large. Maximum size is ${MAX_UPLOAD_MB} MB.`);
      return;
    }
    await upload(pendingType.current, file);
  };

  const certLabel = certificateType
    ? certificateType.replace(/_CERT$/, "").replace(/_/g, " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase()) +
      " certificate"
    : null;

  const placeholder =
    stage === "SUBMITTED"
      ? "Application submitted — start a new conversation to apply for another"
      : stage === "NOT_ELIGIBLE"
        ? "Start a new conversation to try again"
        : "Type your message… (English / हिंदी / मराठी)";

  return (
    <div className="flex h-full">
      {/* ── Main chat area ─────────────────────────────────── */}
      <div className="flex flex-col flex-1 min-w-0">
        {/* Header */}
        <div className="bg-white border-b border-gray-100 px-6 py-3 flex items-center justify-between flex-shrink-0">
          <div>
            <h1 className="font-semibold text-gray-900 text-sm">AI Certificate Assistant</h1>
            {certLabel && (
              <p className="text-xs text-brand-600 mt-0.5">
                {certLabel} · {STAGE_LABELS[stage] ?? stage}
              </p>
            )}
          </div>
          <div className="flex items-center gap-3">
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
            {messages.length > 0 && (
              <button
                onClick={() => void reset()}
                className="text-gray-400 hover:text-gray-600 transition-colors p-1 rounded"
                title="New conversation"
                aria-label="New conversation"
              >
                <RotateCcw size={16} />
              </button>
            )}
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-auto px-6 py-6 space-y-4 bg-gray-50">
          {messages.length === 0 && isRestoring && (
            <p className="text-center text-sm text-gray-400 py-12">Loading your conversation…</p>
          )}

          {messages.length === 0 && !isRestoring && (
            <div className="text-center py-12">
              <div className="text-5xl mb-4">🪔</div>
              <h2 className="text-xl font-semibold text-gray-900 mb-2">Namaste! I'm FormSathi</h2>
              <p className="text-gray-500 mb-8 max-w-md mx-auto text-sm leading-relaxed">
                I'll collect your details, take your documents right here in the chat, and prepare
                your application. Which certificate do you need?
              </p>
              <div className="flex flex-wrap gap-2 justify-center max-w-xl mx-auto">
                {START_CHIPS.map((c) => (
                  <button
                    key={c.label}
                    onClick={() => void send(c.message)}
                    className="bg-white hover:bg-brand-50 hover:text-brand-700 hover:border-brand-300 text-gray-700 text-sm px-4 py-2 rounded-full border border-gray-200 transition-all shadow-sm"
                  >
                    {c.label}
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
                  {msg.timestamp.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                </p>
              </div>
            </div>
          ))}

          {/* Typing / working indicator */}
          {busy && (
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-full bg-brand-600 flex items-center justify-center text-sm shadow-sm">
                🪔
              </div>
              <div className="bg-white border border-gray-100 shadow-sm rounded-2xl rounded-bl-sm px-4 py-3 text-xs text-gray-500">
                {isUploading ? (
                  <span className="flex items-center gap-2">
                    <Loader2 size={14} className="animate-spin" /> Reading your document…
                  </span>
                ) : isSubmitting ? (
                  <span className="flex items-center gap-2">
                    <Loader2 size={14} className="animate-spin" /> Submitting…
                  </span>
                ) : (
                  <div className="flex gap-1 items-center">
                    {[0, 1, 2].map((i) => (
                      <span
                        key={i}
                        className="w-2 h-2 bg-gray-300 rounded-full animate-bounce"
                        style={{ animationDelay: `${i * 160}ms` }}
                      />
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Review & submit */}
          {readyToSubmit && !busy && (
            <div className="card max-w-xl ml-10">
              <h3 className="font-semibold text-gray-900 text-sm mb-3">Review your application</h3>
              <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
                {collected.map((f) => (
                  <div key={f.key} className="contents">
                    <dt className="text-gray-500">{f.label}</dt>
                    <dd className="text-gray-900 font-medium break-words">{f.value}</dd>
                  </div>
                ))}
              </dl>
              {documents.length > 0 && (
                <ul className="mt-3 pt-3 border-t border-gray-100 space-y-1">
                  {documents.map((d) => (
                    <li key={d.document_id} className="flex items-center gap-2 text-xs text-gray-600">
                      <FileText size={12} className="text-brand-500 flex-shrink-0" />
                      <span className="truncate">
                        {prettyType(d.document_type)} — {d.filename}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
              <button onClick={() => void submit()} className="btn-primary w-full mt-4">
                Submit application
              </button>
              <p className="text-xs text-gray-400 mt-2 text-center">
                Demo mode: saved to FormSathi's database and sent to a simulated portal — not a real
                government submission.
              </p>
            </div>
          )}

          {/* Receipt */}
          {stage === "SUBMITTED" && submission && (
            <div className="bg-green-50 border border-green-200 rounded-xl p-5 max-w-xl ml-10">
              <div className="flex items-start gap-3">
                <CheckCircle className="text-green-500 flex-shrink-0 mt-0.5" size={20} />
                <div className="min-w-0">
                  <p className="font-semibold text-green-800">Application submitted (demo)</p>
                  <p className="text-sm text-green-700 mt-1">
                    Reference: <span className="font-mono font-semibold">{submission.external_application_id}</span>
                  </p>
                  <p className="text-xs text-green-700 mt-1">
                    {submission.portal} · simulated — a real application must still be filed on Aaple
                    Sarkar.
                  </p>
                  <div className="flex flex-wrap gap-4 mt-3 text-sm">
                    <Link
                      to={`/app/applications/${submission.application_id}`}
                      className="text-green-800 font-medium hover:underline"
                    >
                      Track application →
                    </Link>
                    <a
                      href={PORTAL_URL}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-green-700 hover:underline"
                    >
                      Aaple Sarkar <ExternalLink size={13} />
                    </a>
                  </div>
                </div>
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Attach tray */}
        {canUpload && showAttach && missing.length > 0 && (
          <div className="bg-white border-t border-gray-100 px-4 py-3 flex-shrink-0 max-h-56 overflow-auto">
            <div className="flex items-center justify-between mb-2">
              <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide">
                Attach documents · PDF, JPG or PNG, up to {MAX_UPLOAD_MB} MB
              </p>
              <button
                onClick={() => setShowAttach(false)}
                className="text-gray-400 hover:text-gray-600"
                aria-label="Close"
              >
                <X size={14} />
              </button>
            </div>
            <div className="space-y-2">
              {missing.map((item) => (
                <AttachRow key={item.requirement_type + item.document_name} item={item} disabled={busy} onChoose={chooseFile} />
              ))}
            </div>
          </div>
        )}

        {/* Input */}
        <div className="bg-white border-t border-gray-100 px-4 py-3 flex-shrink-0">
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
            className="hidden"
            onChange={handleFile}
          />
          <div className="flex gap-2 items-end">
            {canUpload && (
              <button
                onClick={() => setShowAttach((v) => !v)}
                disabled={busy || missing.length === 0}
                className={clsx(
                  "p-2.5 flex-shrink-0 rounded-xl border transition-colors disabled:opacity-40",
                  showAttach
                    ? "bg-brand-50 border-brand-300 text-brand-700"
                    : "border-gray-200 text-gray-500 hover:text-gray-700 hover:bg-gray-50"
                )}
                title={missing.length === 0 ? "All documents attached" : "Attach documents"}
                aria-label="Attach documents"
              >
                <Paperclip size={18} />
              </button>
            )}
            <textarea
              ref={textareaRef}
              value={input}
              onChange={handleTextareaChange}
              onKeyDown={handleKeyDown}
              placeholder={placeholder}
              disabled={finished}
              rows={1}
              className="flex-1 input resize-none min-h-[42px] max-h-32 py-2.5 text-sm disabled:bg-gray-50 disabled:text-gray-400"
            />
            <button
              onClick={handleSend}
              disabled={!input.trim() || busy || finished}
              className="btn-primary p-2.5 flex-shrink-0 rounded-xl"
              aria-label="Send message"
            >
              <Send size={18} />
            </button>
          </div>
          <p className="text-xs text-gray-400 mt-1.5 px-1">
            FormSathi is a preparation assistant, not the official portal
          </p>
        </div>
      </div>

      {/* ── Right sidebar — progress ───────────────────────── */}
      {certificateType && (collected.length > 0 || checklist.length > 0) && (
        <div className="hidden lg:block w-72 border-l border-gray-100 bg-white flex-shrink-0 overflow-auto">
          <div className="p-4 space-y-5">
            {collected.length > 0 && (
              <div>
                <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">
                  Your details
                </p>
                <dl className="space-y-1.5">
                  {collected.map((f) => (
                    <div key={f.key} className="text-xs bg-gray-50 rounded-lg px-2.5 py-1.5">
                      <dt className="text-gray-400">{f.label}</dt>
                      <dd className="text-gray-800 font-medium break-words">{f.value}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            )}

            {checklist.length > 0 && (
              <div>
                <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">
                  Documents
                </p>
                <ul className="space-y-1.5">
                  {checklist.map((c) => (
                    <li
                      key={c.requirement_type + c.document_name}
                      className="flex items-start gap-2 text-xs text-gray-700"
                    >
                      {c.status === "AVAILABLE" ? (
                        <CheckCircle size={14} className="text-green-500 flex-shrink-0 mt-0.5" />
                      ) : (
                        <Circle size={14} className="text-gray-300 flex-shrink-0 mt-0.5" />
                      )}
                      {c.document_name}
                    </li>
                  ))}
                </ul>

                {documents.length > 0 && (
                  <ul className="mt-3 space-y-1.5">
                    {documents.map((d) => (
                      <li
                        key={d.document_id}
                        className="flex items-center gap-2 text-xs bg-gray-50 rounded-lg px-2.5 py-1.5"
                      >
                        <FileText size={12} className="text-brand-500 flex-shrink-0" />
                        <span className="flex-1 min-w-0 truncate" title={d.filename}>
                          {prettyType(d.document_type)}
                        </span>
                        {stage !== "SUBMITTED" && (
                          <button
                            onClick={() => void removeDocument(d.document_id)}
                            disabled={busy}
                            className="text-gray-400 hover:text-red-500 disabled:opacity-40"
                            title="Remove"
                            aria-label={`Remove ${d.filename}`}
                          >
                            <X size={13} />
                          </button>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

/** One checklist requirement in the attach tray: pick which document you're providing, then choose the file. */
function AttachRow({
  item,
  disabled,
  onChoose,
}: {
  item: ChecklistItem;
  disabled: boolean;
  onChoose: (documentType: string) => void;
}) {
  const [selected, setSelected] = useState(item.options[0] ?? "");
  const single = item.options.length <= 1;

  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 min-w-0">
        <p className="text-xs font-medium text-gray-700 truncate">{item.document_name}</p>
        {!single && (
          <select
            value={selected}
            onChange={(e) => setSelected(e.target.value)}
            className="input mt-1 py-1 text-xs"
            aria-label={`Which document for ${item.document_name}`}
          >
            {item.options.map((o) => (
              <option key={o} value={o}>
                {o}
              </option>
            ))}
          </select>
        )}
      </div>
      <button
        onClick={() => onChoose(selected)}
        disabled={disabled || !selected}
        className="btn-secondary text-xs py-1.5 flex-shrink-0 flex items-center gap-1 disabled:opacity-50"
      >
        <Paperclip size={13} /> Choose file
      </button>
    </div>
  );
}
