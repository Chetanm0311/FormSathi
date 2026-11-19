/**
 * Admin – Application Detail Page
 *
 * Two-panel layout:
 *  Left  — applicant details, form fields, document list (with inline view), status history
 *  Right — AI review panel: findings, recommendation, and the approve/reject controls
 *
 * The admin never touches citizen-side filling. Their only actions are:
 *  1. Run AI Review (validation agent)
 *  2. Approve (issues certificate PDF)
 *  3. Reject (mandatory reason)
 */

import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  CheckCircle,
  Download,
  ExternalLink,
  RefreshCw,
  Sparkles,
  XCircle,
} from "lucide-react";
import toast from "react-hot-toast";
import clsx from "clsx";
import { adminService, errorMessage } from "../services/adminService";
import { downloadWithAuth } from "../services/downloadService";
import { apiUrl } from "../services/apiUrl";
import { FindingIcon, RecommendationBadge, StatusBadge } from "../components/admin/badges";
import type { AdminApplicationDetail, AiReview } from "../types";
import { useAuthStore } from "../store/authStore";

// ── Helpers ───────────────────────────────────────────────────────────────────

const fmt = (iso?: string | null) =>
  iso ? new Date(iso).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "—";

const fieldLabel = (key: string) =>
  key
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());

// Fields that are too noisy to surface directly
const SKIP_FIELDS = new Set(["documents", "extracted_from_documents"]);

// ── Sub-components ────────────────────────────────────────────────────────────

function SectionHeading({ children }: { children: React.ReactNode }) {
  return (
    <h2 className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-3">
      {children}
    </h2>
  );
}

function FormFields({ fields }: { fields: Record<string, unknown> }) {
  const entries = Object.entries(fields).filter(
    ([k, v]) => !SKIP_FIELDS.has(k) && v !== null && v !== undefined && v !== ""
  );
  if (entries.length === 0)
    return <p className="text-sm text-gray-400 italic">No form data recorded.</p>;
  return (
    <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-3">
      {entries.map(([key, value]) => (
        <div key={key}>
          <dt className="text-xs text-gray-500 mb-0.5">{fieldLabel(key)}</dt>
          <dd className="text-sm text-gray-900 font-medium">{String(value)}</dd>
        </div>
      ))}
    </dl>
  );
}

function DocumentRow({
  doc,
  token,
}: {
  doc: AdminApplicationDetail["documents"][number];
  token: string | null;
}) {
  const isDeleted = doc.filename.endsWith("(deleted by applicant)");

  const openDocument = async () => {
    if (!doc.download_url) return;
    // Fetch as blob with the auth header so the server can check ownership
    try {
      const res = await fetch(apiUrl(doc.download_url), {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) throw new Error(await res.text());
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      window.open(url, "_blank");
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch {
      toast.error("Could not open the document.");
    }
  };

  return (
    <div
      className={clsx(
        "flex items-center gap-3 p-3 rounded-lg border",
        isDeleted ? "border-red-100 bg-red-50" : "border-gray-100 bg-white"
      )}
    >
      <div className="flex-1 min-w-0">
        <p className={clsx("text-sm font-medium truncate", isDeleted ? "text-red-500" : "text-gray-900")}>
          {doc.filename}
        </p>
        <p className="text-xs text-gray-500 mt-0.5">
          {doc.document_type.replace(/_/g, " ")}
          {" · "}
          <span
            className={clsx(
              doc.verification_status === "VERIFIED"
                ? "text-green-600"
                : doc.verification_status === "REJECTED"
                ? "text-red-500"
                : "text-yellow-600"
            )}
          >
            {doc.verification_status.replace(/_/g, " ")}
          </span>
        </p>
      </div>
      {doc.download_url && !isDeleted && (
        <button
          onClick={openDocument}
          className="flex items-center gap-1 text-xs text-brand-600 hover:text-brand-800 font-medium flex-shrink-0"
        >
          <ExternalLink size={13} />
          View
        </button>
      )}
    </div>
  );
}

function AiReviewPanel({
  review,
  onRun,
  running,
}: {
  review: AiReview | null | undefined;
  onRun: () => void;
  running: boolean;
}) {
  if (!review) {
    return (
      <div className="text-center py-8">
        <Sparkles size={32} className="mx-auto text-gray-300 mb-3" />
        <p className="text-sm text-gray-500 mb-4">
          No AI check has run yet. Run it to get a validation report before deciding.
        </p>
        <button onClick={onRun} disabled={running} className="btn-primary flex items-center gap-2 mx-auto">
          <Sparkles size={14} />
          {running ? "Running check…" : "Run AI validation check"}
        </button>
      </div>
    );
  }

  const counts = {
    PASS: review.findings.filter((f) => f.status === "PASS").length,
    WARN: review.findings.filter((f) => f.status === "WARN").length,
    FAIL: review.findings.filter((f) => f.status === "FAIL").length,
    INFO: review.findings.filter((f) => f.status === "INFO").length,
  };

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <RecommendationBadge value={review.recommendation} />
        <button
          onClick={onRun}
          disabled={running}
          className="flex items-center gap-1.5 text-xs text-gray-400 hover:text-gray-600"
          title="Re-run the check"
        >
          <RefreshCw size={12} className={clsx(running && "animate-spin")} />
          Re-run
        </button>
      </div>

      {/* Summary */}
      {review.summary && (
        <div className="bg-gray-50 rounded-lg p-3 text-sm text-gray-700 leading-relaxed">
          {review.summary}
        </div>
      )}

      {/* Counts */}
      <div className="grid grid-cols-4 gap-2 text-center">
        {(["PASS", "WARN", "FAIL", "INFO"] as const).map((s) => (
          <div key={s} className="bg-white border border-gray-100 rounded-lg p-2">
            <p
              className={clsx(
                "text-lg font-bold",
                s === "PASS" ? "text-green-600" : s === "FAIL" ? "text-red-600" : s === "WARN" ? "text-yellow-600" : "text-gray-400"
              )}
            >
              {counts[s]}
            </p>
            <p className="text-xs text-gray-400">{s}</p>
          </div>
        ))}
      </div>

      {/* Findings list */}
      <div className="space-y-1.5 max-h-64 overflow-y-auto pr-1">
        {review.findings.map((f, i) => (
          <div key={i} className="flex items-start gap-2 text-xs p-2 rounded-lg bg-gray-50">
            <FindingIcon status={f.status as "PASS" | "WARN" | "FAIL" | "INFO"} />
            <div className="flex-1 min-w-0">
              <p className="font-medium text-gray-800 truncate">{f.check}</p>
              {f.detail && <p className="text-gray-500 mt-0.5">{f.detail}</p>}
            </div>
          </div>
        ))}
      </div>

      {review.suggested_note && (
        <div className="text-xs text-gray-500 bg-blue-50 rounded-lg p-2.5">
          <span className="font-medium text-blue-700">Suggested note: </span>
          {review.suggested_note}
        </div>
      )}

      <p className="text-xs text-gray-400">
        {review.used_llm ? "AI summary" : "Rule-based summary"} ·{" "}
        {fmt(review.generated_at)}
      </p>
    </div>
  );
}

function DecisionPanel({
  app,
  onApprove,
  onReject,
  deciding,
}: {
  app: AdminApplicationDetail;
  onApprove: (notes: string) => void;
  onReject: (reason: string) => void;
  deciding: boolean;
}) {
  const [mode, setMode] = useState<"idle" | "approve" | "reject">("idle");
  const [text, setText] = useState("");
  const isDecided = ["APPROVED", "REJECTED"].includes(app.application_status);

  if (isDecided) {
    const approved = app.application_status === "APPROVED";
    return (
      <div
        className={clsx(
          "rounded-xl p-4 border",
          approved ? "bg-green-50 border-green-200" : "bg-red-50 border-red-200"
        )}
      >
        <div className="flex items-center gap-2 mb-2">
          {approved ? (
            <CheckCircle className="text-green-600" size={18} />
          ) : (
            <XCircle className="text-red-600" size={18} />
          )}
          <p className={clsx("font-semibold", approved ? "text-green-800" : "text-red-800")}>
            {approved ? "Application approved" : "Application rejected"}
          </p>
        </div>
        <p className="text-sm text-gray-600">
          By {app.reviewed_by_name ?? "admin"} · {fmt(app.reviewed_at)}
        </p>
        {app.review_notes && (
          <p className="text-sm mt-2 text-gray-700">
            <span className="font-medium">Note: </span>
            {app.review_notes}
          </p>
        )}
        {approved && app.certificate_number && (
          <p className="text-sm mt-2 text-green-700 font-mono">{app.certificate_number}</p>
        )}
      </div>
    );
  }

  if (mode === "idle") {
    return (
      <div className="flex gap-3">
        <button
          onClick={() => setMode("approve")}
          className="flex-1 flex items-center justify-center gap-2 bg-green-600 hover:bg-green-700 text-white font-medium py-2.5 rounded-xl transition-colors"
        >
          <CheckCircle size={16} /> Approve
        </button>
        <button
          onClick={() => setMode("reject")}
          className="flex-1 flex items-center justify-center gap-2 bg-red-600 hover:bg-red-700 text-white font-medium py-2.5 rounded-xl transition-colors"
        >
          <XCircle size={16} /> Reject
        </button>
      </div>
    );
  }

  const isApproving = mode === "approve";
  return (
    <div className="space-y-3">
      <p className={clsx("font-medium text-sm", isApproving ? "text-green-700" : "text-red-700")}>
        {isApproving ? "Approving this application" : "Rejecting this application"}
      </p>
      <textarea
        rows={3}
        className="input text-sm resize-none"
        placeholder={isApproving ? "Optional approval note…" : "Reason for rejection (required)…"}
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      <div className="flex gap-2">
        <button
          disabled={deciding || (!isApproving && text.trim().length < 3)}
          onClick={() => (isApproving ? onApprove(text) : onReject(text))}
          className={clsx(
            "flex-1 font-medium py-2 rounded-xl text-sm text-white transition-colors disabled:opacity-50",
            isApproving ? "bg-green-600 hover:bg-green-700" : "bg-red-600 hover:bg-red-700"
          )}
        >
          {deciding ? "Saving…" : isApproving ? "Confirm approval" : "Confirm rejection"}
        </button>
        <button
          onClick={() => { setMode("idle"); setText(""); }}
          className="px-4 py-2 rounded-xl border border-gray-200 text-sm text-gray-600 hover:bg-gray-50"
        >
          Cancel
        </button>
      </div>
    </div>
  );
}

// ── Page ──────────────────────────────────────────────────────────────────────

export default function AdminApplicationDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  // Read the token from the Zustand store (not localStorage directly)
  const token = useAuthStore((s) => s.token);

  const [app, setApp] = useState<AdminApplicationDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [deciding, setDeciding] = useState(false);
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    if (!id) return;
    adminService
      .get(id)
      .then(setApp)
      .catch(() => toast.error("Could not load application."))
      .finally(() => setLoading(false));
  }, [id]);

  const runAiReview = async () => {
    if (!id) return;
    setRunning(true);
    try {
      const updated = await adminService.runAiReview(id);
      setApp(updated);
      toast.success("AI check complete.");
    } catch (err) {
      toast.error(errorMessage(err, "AI check failed."));
    } finally {
      setRunning(false);
    }
  };

  const handleApprove = async (notes: string) => {
    if (!id) return;
    setDeciding(true);
    try {
      const updated = await adminService.approve(id, notes);
      setApp(updated);
      toast.success("Application approved. Certificate issued.");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setDeciding(false);
    }
  };

  const handleReject = async (reason: string) => {
    if (!id) return;
    setDeciding(true);
    try {
      const updated = await adminService.reject(id, reason);
      setApp(updated);
      toast.success("Application rejected.");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setDeciding(false);
    }
  };

  const handleDownloadCertificate = async () => {
    if (!app) return;
    setDownloading(true);
    try {
      const filename = `certificate-${app.certificate_number ?? app.id}.pdf`;
      await downloadWithAuth(`/api/v1/applications/${app.id}/certificate`, filename);
    } catch (err) {
      toast.error(errorMessage(err, "Could not download certificate."));
    } finally {
      setDownloading(false);
    }
  };

  if (loading) return <div className="p-10 text-center text-gray-400">Loading…</div>;
  if (!app) return (
    <div className="p-10 text-center">
      <p className="text-gray-500 mb-4">Application not found.</p>
      <button onClick={() => navigate("/admin")} className="btn-primary">← Back</button>
    </div>
  );

  const isPending = ["SUBMISSION_SIMULATED", "UNDER_REVIEW"].includes(app.application_status);

  return (
    <div className="max-w-6xl mx-auto px-6 py-8">
      {/* Breadcrumb */}
      <button
        onClick={() => navigate("/admin")}
        className="flex items-center gap-2 text-sm text-gray-500 hover:text-gray-700 mb-6"
      >
        <ArrowLeft size={15} /> All applications
      </button>

      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4 mb-8">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <h1 className="text-2xl font-bold text-gray-900">
              {app.applicant_name || "—"}
            </h1>
            <StatusBadge status={app.application_status} />
            {app.is_simulated && (
              <span className="badge bg-yellow-100 text-yellow-700 text-xs">⚠️ DEMO</span>
            )}
          </div>
          <p className="text-gray-500 text-sm">
            {app.service_name}
            {app.applicant_email && ` · ${app.applicant_email}`}
            {app.external_application_id && (
              <span className="font-mono ml-1">· {app.external_application_id}</span>
            )}
          </p>
          {app.submitted_at && (
            <p className="text-xs text-gray-400 mt-0.5">Submitted {fmt(app.submitted_at)}</p>
          )}
        </div>
        {app.certificate_number && (
          <button
            onClick={handleDownloadCertificate}
            disabled={downloading}
            className="btn-secondary flex items-center gap-2 text-sm disabled:opacity-50"
          >
            <Download size={15} />
            {downloading ? "Downloading…" : "Download Certificate"}
          </button>
        )}
      </div>

      {/* Two-column layout */}
      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
        {/* ── Left column — evidence ───────────────────────────── */}
        <div className="lg:col-span-3 space-y-6">
          {/* Form fields */}
          <div className="card">
            <SectionHeading>Application details</SectionHeading>
            <FormFields fields={app.form_fields} />
          </div>

          {/* Documents */}
          <div className="card">
            <SectionHeading>
              Documents ({app.documents.length})
            </SectionHeading>
            {app.documents.length === 0 ? (
              <p className="text-sm text-gray-400 italic">No documents attached.</p>
            ) : (
              <div className="space-y-2">
                {app.documents.map((doc) => (
                  <DocumentRow key={doc.document_id} doc={doc} token={token} />
                ))}
              </div>
            )}
          </div>

          {/* Status history */}
          <div className="card">
            <SectionHeading>Status history</SectionHeading>
            <ol className="space-y-3">
              {app.history.map((h, i) => (
                <li key={i} className="flex items-start gap-3">
                  <span className="w-2 h-2 rounded-full bg-brand-400 mt-1.5 flex-shrink-0" />
                  <div>
                    <p className="text-sm font-medium text-gray-900">
                      {h.old_status ? `${h.old_status.replace(/_/g, " ")} → ` : ""}
                      {h.new_status.replace(/_/g, " ")}
                    </p>
                    <p className="text-xs text-gray-500">
                      {h.source} · {fmt(h.timestamp)}
                    </p>
                    {h.notes && <p className="text-xs text-gray-400 mt-0.5">{h.notes}</p>}
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </div>

        {/* ── Right column — AI review + decision ──────────────── */}
        <div className="lg:col-span-2 space-y-6">
          {/* AI check card */}
          <div className="card">
            <div className="flex items-center gap-2 mb-4">
              <Sparkles size={16} className="text-brand-600" />
              <SectionHeading>AI Validation Check</SectionHeading>
            </div>
            <AiReviewPanel
              review={app.ai_review}
              onRun={runAiReview}
              running={running}
            />
          </div>

          {/* Decision card — only for pending or decided */}
          <div className="card">
            <SectionHeading>
              {isPending ? "Decision" : "Decision recorded"}
            </SectionHeading>
            <DecisionPanel
              app={app}
              onApprove={handleApprove}
              onReject={handleReject}
              deciding={deciding}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
