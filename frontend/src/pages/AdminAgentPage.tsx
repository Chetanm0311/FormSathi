/**
 * Admin – AI Agent Page
 *
 * Shows the AI validation agent controls:
 *  • Run batch triage on all pending applications (fast, rule-based, no LLM)
 *  • Explains what the agent checks and how it works
 *
 * Individual application AI reviews are done from the detail page.
 */

import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, CheckCircle, Info, Sparkles, XCircle, AlertTriangle } from "lucide-react";
import toast from "react-hot-toast";
import { adminService, errorMessage } from "../services/adminService";
import type { TriageResult } from "../types";

const CHECKS = [
  {
    icon: <CheckCircle size={16} className="text-green-500" />,
    label: "Required documents",
    detail: "Verifies that each group in the official document checklist has at least one uploaded file.",
  },
  {
    icon: <CheckCircle size={16} className="text-green-500" />,
    label: "Application completeness",
    detail: "Every mandatory form field (name, state, district, caste, income where needed) is filled.",
  },
  {
    icon: <CheckCircle size={16} className="text-green-500" />,
    label: "Eligibility re-check",
    detail: "Runs the same deterministic rules as the citizen chat — Maharashtra residency, income ceiling for NCL, caste category for Caste cert.",
  },
  {
    icon: <AlertTriangle size={16} className="text-yellow-500" />,
    label: "Name match in documents",
    detail: "Checks whether the applicant's name appears in the OCR text of each uploaded document.",
  },
  {
    icon: <AlertTriangle size={16} className="text-yellow-500" />,
    label: "Document readability",
    detail: "Flags documents where OCR confidence is below 60% so the admin can check them by eye.",
  },
  {
    icon: <Info size={16} className="text-gray-400" />,
    label: "Duplicate detection",
    detail: "Warns when the same applicant already has another application for the same certificate in a submitted or approved state.",
  },
];

const OUTCOME_RULES = [
  { icon: <CheckCircle size={15} className="text-green-500" />, label: "APPROVE", detail: "All checks passed." },
  { icon: <AlertTriangle size={15} className="text-yellow-500" />, label: "NEEDS ATTENTION", detail: "No failures, but at least one warning (name match, readability, duplicate)." },
  { icon: <XCircle size={15} className="text-red-500" />, label: "REJECT", detail: "At least one check failed (missing document, incomplete form, ineligible)." },
];

export default function AdminAgentPage() {
  const navigate = useNavigate();
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<TriageResult | null>(null);

  const runTriage = async () => {
    setRunning(true);
    setResult(null);
    try {
      const r = await adminService.triagePending();
      setResult(r);
      toast.success(
        r.reviewed === 0
          ? "All pending applications already have an AI check."
          : `Checked ${r.reviewed} application${r.reviewed === 1 ? "" : "s"}.`
      );
    } catch (err) {
      toast.error(errorMessage(err, "Triage failed."));
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto px-6 py-8">
      <div className="mb-8">
        <div className="flex items-center gap-2 mb-1">
          <Sparkles size={20} className="text-brand-600" />
          <h1 className="text-2xl font-bold text-gray-900">AI Validation Agent</h1>
        </div>
        <p className="text-gray-500 text-sm mt-1">
          The agent runs deterministic rule checks on submitted applications and produces an
          advisory report. It never approves or rejects — you do.
        </p>
      </div>

      {/* Triage action */}
      <div className="card mb-6">
        <h2 className="font-semibold text-gray-900 mb-1">Batch triage</h2>
        <p className="text-sm text-gray-500 mb-4">
          Run fast rule-based checks (no LLM) on all pending applications that don't have a
          report yet — up to 50 at a time. Use this to pre-screen the queue before opening
          individual applications.
        </p>
        <div className="flex items-center gap-4 flex-wrap">
          <button
            onClick={runTriage}
            disabled={running}
            className="btn-primary flex items-center gap-2"
          >
            <Sparkles size={15} />
            {running ? "Running…" : "Run triage on pending queue"}
          </button>
          {result && (
            <p className="text-sm text-gray-600">
              ✓ Checked <strong>{result.reviewed}</strong> · Skipped (already checked){" "}
              <strong>{result.skipped}</strong>
            </p>
          )}
        </div>
        {result && result.reviewed > 0 && (
          <button
            onClick={() => navigate("/admin")}
            className="mt-3 flex items-center gap-1 text-sm text-brand-600 hover:text-brand-800 font-medium"
          >
            Go to application queue <ArrowRight size={13} />
          </button>
        )}
      </div>

      {/* What the agent checks */}
      <div className="card mb-6">
        <h2 className="font-semibold text-gray-900 mb-4">What the agent checks</h2>
        <ul className="space-y-4">
          {CHECKS.map((c) => (
            <li key={c.label} className="flex items-start gap-3">
              <span className="mt-0.5 flex-shrink-0">{c.icon}</span>
              <div>
                <p className="text-sm font-medium text-gray-900">{c.label}</p>
                <p className="text-xs text-gray-500 mt-0.5">{c.detail}</p>
              </div>
            </li>
          ))}
        </ul>
      </div>

      {/* How recommendations are made */}
      <div className="card">
        <h2 className="font-semibold text-gray-900 mb-4">How the recommendation is made</h2>
        <ul className="space-y-3">
          {OUTCOME_RULES.map((r) => (
            <li key={r.label} className="flex items-start gap-3">
              <span className="mt-0.5 flex-shrink-0">{r.icon}</span>
              <div>
                <p className="text-sm font-semibold text-gray-800">{r.label}</p>
                <p className="text-xs text-gray-500">{r.detail}</p>
              </div>
            </li>
          ))}
        </ul>
        <p className="text-xs text-gray-400 mt-4 border-t border-gray-100 pt-3">
          For individual applications the agent also writes a short plain-language summary using
          the local LLM. It only sees check names and PASS/WARN/FAIL results — no names,
          addresses, income figures or document text.
        </p>
      </div>
    </div>
  );
}
