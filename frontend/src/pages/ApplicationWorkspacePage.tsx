import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { CheckCircle, Download, ExternalLink, FileText } from "lucide-react";
import toast from "react-hot-toast";
import api from "../services/api";
import { downloadWithAuth } from "../services/downloadService";
import type { Application, ApplicationStatus_Response } from "../types";
import clsx from "clsx";

const PORTAL_URL = "https://aaplesarkar.mahaonline.gov.in/";

// Keys that are shown elsewhere on the page or are internal.
const HIDDEN_KEYS = new Set(["documents", "extracted_from_documents"]);

const LABELS: Record<string, string> = {
  applicant_name: "Applicant name",
  applicant_email: "Email",
  annual_family_income: "Annual family income",
  has_caste_certificate: "Has caste certificate",
  certificate_purpose: "Purpose",
};

const label = (key: string) => LABELS[key] ?? key.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());

function formatValue(key: string, value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (key === "annual_family_income" && typeof value === "number") {
    return "₹" + value.toLocaleString("en-IN");
  }
  return String(value);
}

interface DocRef {
  document_id: string;
  document_type: string;
  filename: string;
}

export default function ApplicationWorkspacePage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [app, setApp] = useState<Application | null>(null);
  const [status, setStatus] = useState<ApplicationStatus_Response | null>(null);
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState(false);

  const handleDownloadCertificate = async () => {
    if (!id || !status?.certificate_number) return;
    setDownloading(true);
    try {
      await downloadWithAuth(
        `/api/v1/applications/${id}/certificate`,
        `certificate-${status.certificate_number}.pdf`
      );
    } catch {
      toast.error("Could not download certificate. Please try again.");
    } finally {
      setDownloading(false);
    }
  };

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
      .catch(() => setApp(null))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) {
    return <div className="p-8 text-center text-gray-400">Loading application…</div>;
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

  const data = (app.application_data ?? {}) as Record<string, unknown>;
  const fields = Object.entries(data).filter(([k]) => !HIDDEN_KEYS.has(k));
  const documents: DocRef[] = Array.isArray(data.documents) ? (data.documents as DocRef[]) : [];
  const isSubmitted = ["SUBMISSION_SIMULATED", "SUBMITTED_CONFIRMED"].includes(app.application_status);
  const isApproved = app.application_status === "APPROVED";
  const isSimulated = status?.is_simulated ?? false;
  const history = status?.history ?? [];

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
          <span
            className={clsx(
              "badge",
              isSubmitted ? "bg-green-100 text-green-700" : "bg-brand-100 text-brand-700"
            )}
          >
            {app.application_status.replace(/_/g, " ")}
          </span>
          {isSimulated && <span className="badge bg-yellow-100 text-yellow-700">DEMO SIMULATION</span>}
        </div>
      </div>

      {/* Approved — certificate available */}
      {isApproved && status?.certificate_number && (
        <div className="bg-green-50 border border-green-200 rounded-xl p-5 mb-6 flex items-start gap-3">
          <CheckCircle className="text-green-500 flex-shrink-0 mt-0.5" size={20} />
          <div className="flex-1">
            <p className="font-semibold text-green-800">Your certificate has been issued!</p>
            <p className="text-sm text-green-700 mt-1">
              Certificate number:{" "}
              <span className="font-mono font-semibold">{status.certificate_number}</span>
            </p>
            {status.reviewed_at && (
              <p className="text-xs text-green-700 mt-0.5">
                Issued on {new Date(status.reviewed_at).toLocaleString()}
              </p>
            )}
            <button
              onClick={handleDownloadCertificate}
              disabled={downloading}
              className="mt-3 inline-flex items-center gap-2 bg-green-600 hover:bg-green-700 text-white text-sm font-medium px-4 py-2 rounded-lg transition-colors disabled:opacity-50"
            >
              <Download size={15} />
              {downloading ? "Downloading…" : "Download Certificate PDF"}
            </button>
          </div>
        </div>
      )}

      {/* Rejected */}
      {app.application_status === "REJECTED" && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-5 mb-6">
          <p className="font-semibold text-red-800 mb-1">Application rejected</p>
          {status?.review_notes && (
            <p className="text-sm text-red-700">Reason: {status.review_notes}</p>
          )}
          {status?.reviewed_at && (
            <p className="text-xs text-red-600 mt-1">
              Reviewed on {new Date(status.reviewed_at).toLocaleString()}
            </p>
          )}
        </div>
      )}

      {/* Submission receipt */}
      {isSubmitted && status?.external_application_id && (
        <div className="bg-green-50 border border-green-200 rounded-xl p-5 mb-6 flex items-start gap-3">
          <CheckCircle className="text-green-500 flex-shrink-0 mt-0.5" size={20} />
          <div className="min-w-0">
            <p className="font-semibold text-green-800">
              {isSimulated ? "Demo submission recorded" : "Submitted to the government portal"}
            </p>
            <p className="text-sm text-green-700 mt-1">
              Reference number:{" "}
              <span className="font-mono font-semibold">{status.external_application_id}</span>
            </p>
            <p className="text-xs text-green-700 mt-1">
              {status.portal}
              {status.submitted_at && ` · ${new Date(status.submitted_at).toLocaleString()}`}
            </p>
            {isSimulated && (
              <>
                <p className="text-xs text-green-700 mt-2">
                  This is a <strong>simulated</strong> submission. A real application must be filed on
                  the official portal.
                </p>
                <a
                  href={PORTAL_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-sm text-green-700 font-medium hover:underline mt-2"
                >
                  Open Aaple Sarkar <ExternalLink size={14} />
                </a>
              </>
            )}
          </div>
        </div>
      )}

      {/* Submitted details */}
      <div className="card mb-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Application details</h2>
        {fields.length === 0 ? (
          <p className="text-sm text-gray-400">No details were saved for this application.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {fields.map(([key, value]) => (
              <div key={key}>
                <p className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-1">{label(key)}</p>
                <p className="text-sm text-gray-900 break-words">{formatValue(key, value)}</p>
              </div>
            ))}
          </div>
        )}

        {documents.length > 0 && (
          <div className="mt-5 pt-4 border-t border-gray-100">
            <p className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">Documents</p>
            <ul className="space-y-1.5">
              {documents.map((d) => (
                <li key={d.document_id} className="flex items-center gap-2 text-sm text-gray-700">
                  <FileText size={14} className="text-brand-500 flex-shrink-0" />
                  <span className="truncate">
                    {d.document_type} — {d.filename}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Status timeline */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Progress</h2>
        <div className="space-y-3">
          {history.map((h, i) => (
            <div key={i} className="flex items-start gap-3">
              <div className="w-2 h-2 rounded-full bg-brand-400 mt-1.5 flex-shrink-0" />
              <div>
                <p className="text-sm text-gray-900 font-medium">{h.new_status.replace(/_/g, " ")}</p>
                <p className="text-xs text-gray-500">
                  {h.source} · {new Date(h.timestamp).toLocaleString()}
                </p>
                {h.notes && <p className="text-xs text-gray-400 mt-0.5">{h.notes}</p>}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
