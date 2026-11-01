/**
 * Admin shell layout — sidebar with two sections:
 *   1. Application Queue  (review & approval)
 *   2. AI Agent           (run checks, triage)
 */

import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { LayoutList, LogOut, ShieldCheck, Sparkles } from "lucide-react";
import { useAuthStore } from "../../store/authStore";
import ErrorBoundary from "../ErrorBoundary";
import clsx from "clsx";

const NAV_SECTIONS = [
  {
    heading: "Application Queue",
    icon: <LayoutList size={16} />,
    items: [
      { to: "/admin", label: "All pending", end: true },
      { to: "/admin?status=approved", label: "Approved" },
      { to: "/admin?status=rejected", label: "Rejected" },
    ],
  },
  {
    heading: "AI Agent",
    icon: <Sparkles size={16} />,
    items: [
      { to: "/admin/agent", label: "Run triage", end: true },
    ],
  },
];

export default function AdminLayout() {
  const { logout, userName } = useAuthStore();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="flex h-screen bg-gray-50">
      {/* ── Sidebar ─────────────────────────────────────────── */}
      <aside className="w-60 bg-white border-r border-gray-100 flex flex-col flex-shrink-0">
        {/* Brand */}
        <div className="px-5 py-5 border-b border-gray-100 flex items-center gap-2">
          <span className="text-xl">🪔</span>
          <div>
            <p className="font-bold text-gray-900 text-sm leading-tight">FormSathi</p>
            <span className="inline-flex items-center gap-1 text-xs text-brand-600 font-medium">
              <ShieldCheck size={11} /> Admin
            </span>
          </div>
        </div>

        {/* Nav */}
        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
          {NAV_SECTIONS.map((section) => (
            <div key={section.heading}>
              <div className="flex items-center gap-1.5 px-2 mb-2">
                <span className="text-gray-400">{section.icon}</span>
                <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide">
                  {section.heading}
                </p>
              </div>
              <ul className="space-y-0.5">
                {section.items.map((item) => (
                  <li key={item.label}>
                    <NavLink
                      to={item.to}
                      end={item.end}
                      className={({ isActive }) =>
                        clsx(
                          "block px-3 py-2 rounded-lg text-sm font-medium transition-colors",
                          isActive
                            ? "bg-brand-50 text-brand-700"
                            : "text-gray-600 hover:bg-gray-50 hover:text-gray-900"
                        )
                      }
                    >
                      {item.label}
                    </NavLink>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>

        {/* User footer */}
        <div className="px-4 py-4 border-t border-gray-100">
          <div className="flex items-center gap-2 mb-3">
            <div className="w-7 h-7 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 text-xs font-bold flex-shrink-0">
              {userName?.charAt(0).toUpperCase()}
            </div>
            <span className="text-sm text-gray-700 truncate font-medium">{userName}</span>
          </div>
          <button
            onClick={handleLogout}
            className="flex items-center gap-2 text-sm text-gray-500 hover:text-gray-700"
          >
            <LogOut size={14} /> Sign out
          </button>
        </div>
      </aside>

      {/* ── Content ─────────────────────────────────────────── */}
      <main className="flex-1 overflow-auto">
        <ErrorBoundary>
          <Outlet />
        </ErrorBoundary>
      </main>
    </div>
  );
}
