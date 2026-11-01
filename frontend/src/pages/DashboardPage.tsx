import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Plus, ArrowRight, Clock, CheckCircle, AlertCircle } from "lucide-react";
import { useAuthStore } from "../store/authStore";
import { useApplicationStore } from "../store/applicationStore";
import api from "../services/api";
import type { GovernmentService } from "../types";
import clsx from "clsx";

const STATUS_CONFIG: Record<string, { label: string; color: string; icon: React.ReactNode }> = {
  INITIATED: { label: "Started", color: "bg-gray-100 text-gray-600", icon: <Clock size={12} /> },
  DRAFT_READY: { label: "Draft Ready", color: "bg-blue-100 text-blue-700", icon: <CheckCircle size={12} /> },
  AWAITING_USER_APPROVAL: { label: "Needs Approval", color: "bg-yellow-100 text-yellow-700", icon: <AlertCircle size={12} /> },
  SUBMISSION_SIMULATED: { label: "Submitted (Demo)", color: "bg-green-100 text-green-700", icon: <CheckCircle size={12} /> },
  SUBMITTED_CONFIRMED: { label: "Submitted", color: "bg-green-100 text-green-700", icon: <CheckCircle size={12} /> },
};

// Each card opens the assistant with that certificate already chosen.
const START_MESSAGE: Record<string, string> = {
  INCOME_CERT: "I need an Income Certificate",
  CASTE_CERT: "I need a Caste Certificate",
  NCL_CERT: "I need a Non-Creamy Layer certificate",
};

export default function DashboardPage() {
  const { userName } = useAuthStore();
  const { applications, fetchApplications } = useApplicationStore();
  const [services, setServices] = useState<GovernmentService[]>([]);
  const navigate = useNavigate();

  useEffect(() => {
    fetchApplications();
    api
      .get<GovernmentService[]>("/services")
      .then((r) => setServices(r.data))
      .catch(() => setServices([]));
  }, [fetchApplications]);

  return (
    <div className="p-8 max-w-5xl mx-auto">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">
          Welcome back, {userName?.split(" ")[0]} 👋
        </h1>
        <p className="text-gray-500 mt-1">
          Manage your government certificate applications
        </p>
      </div>

      {/* Quick actions */}
      <div className="card mb-8">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Start New Application</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {services.map((svc) => (
            <button
              key={svc.service_code}
              onClick={() =>
                navigate("/app/chat", { state: { start: START_MESSAGE[svc.service_code] ?? svc.service_name } })
              }
              className="flex items-start gap-3 p-4 rounded-xl border border-gray-200 hover:border-brand-300 hover:bg-brand-50 transition-all text-left group"
            >
              <div className="mt-0.5">
                <Plus size={20} className="text-brand-600" />
              </div>
              <div className="flex-1">
                <p className="font-medium text-gray-900 text-sm">{svc.service_name}</p>
                <p className="text-xs text-gray-500 mt-0.5">
                  {svc.time_limit_days} days · {svc.designated_officer}
                </p>
              </div>
              <ArrowRight
                size={16}
                className="text-gray-300 group-hover:text-brand-500 mt-0.5 transition-colors"
              />
            </button>
          ))}
        </div>
      </div>

      {/* Applications list */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Your Applications</h2>
        {applications.length === 0 ? (
          <div className="text-center py-12 text-gray-400">
            <p className="text-lg mb-2">No applications yet</p>
            <p className="text-sm">Pick a certificate above to begin your first application</p>
          </div>
        ) : (
          <div className="space-y-3">
            {applications.map((app) => {
              const status = STATUS_CONFIG[app.application_status] || {
                label: app.application_status,
                color: "bg-gray-100 text-gray-600",
                icon: null,
              };
              return (
                <div
                  key={app.id}
                  onClick={() => navigate(`/app/applications/${app.id}`)}
                  className="flex items-center gap-4 p-4 rounded-xl border border-gray-200 hover:border-brand-200 hover:bg-gray-50 cursor-pointer transition-all"
                >
                  <div className="flex-1">
                    <p className="font-medium text-gray-900">{app.service_name}</p>
                    <p className="text-xs text-gray-500 mt-0.5">
                      Created {new Date(app.created_at).toLocaleDateString()}
                    </p>
                  </div>
                  <span
                    className={clsx(
                      "badge flex items-center gap-1",
                      status.color
                    )}
                  >
                    {status.icon}
                    {status.label}
                  </span>
                  <ArrowRight size={16} className="text-gray-300" />
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
