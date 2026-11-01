import { CheckCircle, XCircle, AlertTriangle, Info, Clock, Sparkles } from "lucide-react";
import clsx from "clsx";
import type { AiRecommendation, FindingStatus } from "../../types";

const STATUS: Record<string, { label: string; color: string }> = {
  SUBMISSION_SIMULATED: { label: "Awaiting review", color: "bg-yellow-100 text-yellow-700" },
  UNDER_REVIEW: { label: "Under review", color: "bg-blue-100 text-blue-700" },
  APPROVED: { label: "Approved", color: "bg-green-100 text-green-700" },
  REJECTED: { label: "Rejected", color: "bg-red-100 text-red-700" },
};

export function StatusBadge({ status }: { status: string }) {
  const s = STATUS[status] ?? { label: status.replace(/_/g, " "), color: "bg-gray-100 text-gray-600" };
  return <span className={clsx("badge", s.color)}>{s.label}</span>;
}

const RECOMMENDATION: Record<AiRecommendation, { label: string; color: string }> = {
  APPROVE: { label: "AI: looks good", color: "bg-green-50 text-green-700" },
  NEEDS_ATTENTION: { label: "AI: check closely", color: "bg-yellow-50 text-yellow-700" },
  REJECT: { label: "AI: issues found", color: "bg-red-50 text-red-700" },
};

export function RecommendationBadge({ value }: { value?: AiRecommendation | null }) {
  if (!value) {
    return (
      <span className="badge bg-gray-50 text-gray-400 flex items-center gap-1 w-fit">
        <Clock size={11} /> Not checked
      </span>
    );
  }
  const r = RECOMMENDATION[value];
  return (
    <span className={clsx("badge flex items-center gap-1 w-fit", r.color)}>
      <Sparkles size={11} /> {r.label}
    </span>
  );
}

export function FindingIcon({ status }: { status: FindingStatus }) {
  switch (status) {
    case "PASS":
      return <CheckCircle size={16} className="text-green-500 flex-shrink-0" />;
    case "FAIL":
      return <XCircle size={16} className="text-red-500 flex-shrink-0" />;
    case "WARN":
      return <AlertTriangle size={16} className="text-yellow-500 flex-shrink-0" />;
    default:
      return <Info size={16} className="text-gray-400 flex-shrink-0" />;
  }
}
