import { useCallback, useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ArrowRight, Sparkles } from "lucide-react";
import toast from "react-hot-toast";
import clsx from "clsx";
import { adminService, errorMessage } from "../services/adminService";
import { RecommendationBadge, StatusBadge } from "../components/admin/badges";
import type { AdminApplicationSummary, AdminQueueFilter, AdminStats } from "../types";

const TABS: { key: AdminQueueFilter; label: string }[] = [
  { key: "pending", label: "Pending" },
  { key: "approved", label: "Approved" },
  { key: "rejected", label: "Rejected" },
  { key: "all", label: "All" },
];

const EMPTY_TEXT: Record<AdminQueueFilter, string> = {
  pending: "No applications are waiting for review.",
  approved: "No approved applications yet.",
  rejected: "No rejected applications yet.",
  all: "No applications have been submitted yet.",
};

const formatDate = (iso?: string | null) => (iso ? new Date(iso).toLocaleString() : "—");

export default function AdminDashboardPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  // Read filter from ?status=… so the sidebar NavLinks work
  const paramStatus = searchParams.get("status") as AdminQueueFilter | null;
  const [filter, setFilter] = useState<AdminQueueFilter>(paramStatus ?? "pending");
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [rows, setRows] = useState<AdminApplicationSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [triaging, setTriaging] = useState(false);

  const load = useCallback(async (which: AdminQueueFilter) => {
    setLoading(true);
    try {
      const [s, list] = await Promise.all([adminService.stats(), adminService.list(which)]);
      setStats(s);
      setRows(list);
    } catch (err) {
      toast.error(errorMessage(err, "Could not load applications."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // Sync with URL query param so sidebar links work
    const p = (searchParams.get("status") as AdminQueueFilter) ?? "pending";
    if (p !== filter) setFilter(p);
  }, [searchParams]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    load(filter);
  }, [filter, load]);

  const runTriage = async () => {
    setTriaging(true);
    try {
      const result = await adminService.triagePending();
      toast.success(
        result.reviewed === 0
          ? "Every pending application already has an AI check."
          : `AI checked ${result.reviewed} application${result.reviewed === 1 ? "" : "s"}.`
      );
      await load(filter);
    } catch (err) {
      toast.error(errorMessage(err, "The AI check failed."));
    } finally {
      setTriaging(false);
    }
  };

  const statCards: { label: string; value: number | undefined; color: string }[] = [
    { label: "Pending review", value: stats?.pending, color: "text-yellow-600" },
    { label: "Approved", value: stats?.approved, color: "text-green-600" },
    { label: "Rejected", value: stats?.rejected, color: "text-red-600" },
  ];

  return (
    <div className="max-w-6xl mx-auto px-6 py-8">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Application reviews</h1>
        <p className="text-gray-500 mt-1">
          Check each submitted application and its documents, then approve it (this issues the
          certificate PDF) or reject it with a reason.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
        {statCards.map((c) => (
          <div key={c.label} className="card">
            <p className="text-sm text-gray-500">{c.label}</p>
            <p className={clsx("text-3xl font-bold mt-1", c.color)}>{c.value ?? "–"}</p>
          </div>
        ))}
      </div>

      <div className="card">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div className="flex rounded-lg bg-gray-100 p-1">
            {TABS.map((t) => (
              <button
                key={t.key}
                onClick={() => setFilter(t.key)}
                className={clsx(
                  "px-4 py-1.5 text-sm font-medium rounded-md transition-colors",
                  filter === t.key ? "bg-white text-gray-900 shadow-sm" : "text-gray-500 hover:text-gray-700"
                )}
              >
                {t.label}
              </button>
            ))}
          </div>

          {filter === "pending" && rows.length > 0 && (
            <button onClick={runTriage} disabled={triaging} className="btn-secondary flex items-center gap-2 text-sm">
              <Sparkles size={14} />
              {triaging ? "Checking…" : "Run AI check on all pending"}
            </button>
          )}
        </div>

        {loading ? (
          <p className="py-12 text-center text-gray-400">Loading…</p>
        ) : rows.length === 0 ? (
          <p className="py-12 text-center text-gray-400">{EMPTY_TEXT[filter]}</p>
        ) : (
          <div className="space-y-3">
            {rows.map((r) => (
              <div
                key={r.id}
                onClick={() => navigate(`/admin/applications/${r.id}`)}
                className="flex flex-wrap items-center gap-4 p-4 rounded-xl border border-gray-200 hover:border-brand-100 hover:bg-gray-50 cursor-pointer transition-all"
              >
                <div className="flex-1 min-w-[200px]">
                  <p className="font-medium text-gray-900">{r.applicant_name || "—"}</p>
                  <p className="text-xs text-gray-500 mt-0.5">
                    {r.service_name} · {r.applicant_email}
                  </p>
                  <p className="text-xs text-gray-400 mt-0.5">
                    {r.external_application_id && (
                      <span className="font-mono">{r.external_application_id} · </span>
                    )}
                    Submitted {formatDate(r.submitted_at)}
                  </p>
                </div>
                <RecommendationBadge value={r.ai_recommendation} />
                <StatusBadge status={r.application_status} />
                <ArrowRight size={16} className="text-gray-300" />
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
