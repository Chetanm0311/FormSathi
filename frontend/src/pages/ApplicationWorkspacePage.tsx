import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { CheckCircle, AlertTriangle, ExternalLink, Clock, ChevronDown } from "lucide-react";
import api from "../services/api";
import type { Application, ApplicationStatus_Response } from "../types";
import toast from "react-hot-toast";
import clsx from "clsx";

const PORTAL_URL = "https://aaplesarkar.mahaonline.gov.in/";

export default function ApplicationWorkspacePage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [app, setApp] = useState<Application | null>(null);
  const [status, setStatus] = useState<ApplicationStatus_Response | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [showHistory, setShowHistory] = useState(false);

  useEffect(() => {
    if (!id) return;
    Promise.all([
      api.get<Application>(`/applications/${id}`),
      api.get<ApplicationStatus_Response>(`/applications/${id}/status`),
    ])
      .then(([appRes, statusRes]) => {
        setApp(appRes.data);
        setStatus(statusRes.data);
      })
      .finally(() => setLoading(false));
  }, [id]);

  const handleApprove = async () => {
    if (!id) return;
    try {
      const res = await api.post<Application>(`/applications/${id}/approve`, { approved: true });
      setApp(res.data);
      toast.success("Application approved!");
    } catch {
      toast.error("Approval failed");
    }
  };

  const handleSubmit = async () => {
    if (!id) return;
    setSubmitting(true);
    try {
      const res = await api.post(`/applications/${id}/submit`);
      toast.success("Demo submission successful!");
      toast(
        "⚠️ This is a SIMULATED submission for demo purposes only. Real submission must be done on Aaple Sarkar.",
        { duration: 6000, icon: "⚠️" }
      );
      setApp((a) => a ? { ...a, application_status: "SUBMISSION_SIMULATED" } : a);
      console.log("Mock submission response:", res.data);
    } catch {
      toast.error("Submission failed");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="p-8 text-center text-gray-400">Loading application…</div>
    );
  }

  if (!app) {
    return (
      <div className="p-8 text-center">
        <p className="text-gray-500">Application not found</p>
        <button onClick={() => navigate("/app")} className="btn-primary mt-4">
          Back to Dashboard
        </button>
      </div>
    );
  }

  const formFields = (app.application_data as Record<string, unknown>) || {};
  const isSimulated = status?.is_simulated;
  const canApprove = ["DRAFT_READY"].includes(app.application_status);
  const canSubmit = ["AWAITING_USER_APPROVAL"].includes(app.application_status);
  const isComplete = app.application_status === "SUBMISSION_SIMULATED";

  return (
    <div className="p-8 max-w-4xl mx-auto">
      <div className="mb-6">
        <button
          onClick={() => navigate("/app")}
          className="text-sm text-gray-500 hover:text-gray-700 mb-3 inline-flex items-center gap-1"
        >
          ← Dashboard
        </button>
        <h1 className="text-2xl font-bold text-gray-900">{app.service_name}</h1>
        <div className="flex items-center gap-3 mt-2">
          <span className={clsx(
            "badge",
            isComplete ? "bg-green-100 text-green-700" : "bg-brand-100 text-brand-700"
          )}>
            {app.application_status.replace(/_/g, " ")}
          </span>
          {isSimulated && (
            <span className="badge bg-yellow-100 text-yellow-700">⚠️ DEMO SIMULATION</span>
          )}
        </div>
      </div>

      {/* Simulated success banner */}
      {isComplete && (
        <div className="bg-green-50 border border-green-200 rounded-xl p-5 mb-6 flex items-start gap-3">
          <CheckCircle className="text-green-500 flex-shrink-0 mt-0.5" size={20} />
          <div>
            <p className="font-semibold text-green-800">Demo Submission Successful</p>
            <p className="text-green-700 text-sm mt-1">
              ⚠️ This is a <strong>simulated</strong> submission for demonstration. To submit the
              actual application, visit the official Aaple Sarkar portal.
            </p>
            <a
              href={PORTAL_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-sm text-green-700 font-medium hover:underline mt-2"
            >
              Open Aaple Sarkar <ExternalLink size={14} />
            </a>
          </div>
        </div>
      )}

      {/* Form fields */}
      <div className="card mb-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Application Draft</h2>
        {Object.keys(formFields).length === 0 ? (
          <div className="text-center py-8 text-gray-400">
            <p>No form data yet.</p>
            <p className="text-sm mt-1">
              Go to{" "}
              <button
                className="text-brand-600 hover:underline"
                onClick={() => navigate("/app/chat")}
              >
                AI Assistant
              </button>{" "}
              to complete your application
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {Object.entries(formFields)
              .filter(([k]) => k !== "extracted_from_documents")
              .map(([key, value]) => (
                <div key={key}>
                  <p className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-1">
                    {key.replace(/_/g, " ")}
                  </p>
                  <p className={clsx("text-sm", value ? "text-gray-900" : "text-red-400 italic")}>
                    {value !== null && value !== undefined ? String(value) : "Missing"}
                  </p>
                </div>
              ))}
          </div>
        )}
      </div>

      {/* Action buttons */}
      {!isComplete && (
        <div className="card mb-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Actions</h2>
          <div className="flex flex-wrap gap-3">
            {canApprove && (
              <button onClick={handleApprove} className="btn-primary flex items-center gap-2">
                <CheckCircle size={16} /> Approve Draft
              </button>
            )}
            {canSubmit && (
              <button
                onClick={handleSubmit}
                disabled={submitting}
                className="bg-saffron-500 hover:bg-saffron-600 text-white font-medium px-4 py-2 rounded-lg transition-colors flex items-center gap-2 disabled:opacity-50"
              >
                {submitting ? "Submitting…" : "Submit (Demo)"}
              </button>
            )}
            <a
              href={PORTAL_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-secondary flex items-center gap-2"
            >
              <ExternalLink size={16} /> Open Official Portal
            </a>
          </div>
          {canSubmit && (
            <div className="flex items-start gap-2 mt-3 text-yellow-700 bg-yellow-50 rounded-lg p-3">
              <AlertTriangle size={16} className="flex-shrink-0 mt-0.5" />
              <p className="text-xs">
                "Submit (Demo)" is a <strong>simulated</strong> submission for hackathon demonstration only.
                Actual applications must be submitted on the official Aaple Sarkar portal.
              </p>
            </div>
          )}
        </div>
      )}

      {/* Status history */}
      {status && (
        <div className="card">
          <button
            onClick={() => setShowHistory(!showHistory)}
            className="flex items-center justify-between w-full"
          >
            <h2 className="text-lg font-semibold text-gray-900">Status History</h2>
            <ChevronDown
              size={18}
              className={clsx(
                "text-gray-400 transition-transform",
                showHistory && "rotate-180"
              )}
            />
          </button>
          {showHistory && (
            <div className="mt-4 space-y-3">
              {status.history.map((h, i) => (
                <div key={i} className="flex items-start gap-3">
                  <div className="w-2 h-2 rounded-full bg-brand-400 mt-1.5 flex-shrink-0" />
                  <div>
                    <p className="text-sm text-gray-900 font-medium">
                      {h.old_status ? `${h.old_status} → ` : ""}
                      {h.new_status}
                    </p>
                    <p className="text-xs text-gray-500">
                      {h.source} · {new Date(h.timestamp).toLocaleString()}
                    </p>
                    {h.notes && <p className="text-xs text-gray-400 mt-0.5">{h.notes}</p>}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
