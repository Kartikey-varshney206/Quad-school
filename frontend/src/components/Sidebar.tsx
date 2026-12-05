import {
  Activity,
  Bot,
  FolderKanban,
  History,
  LayoutDashboard,
  PhoneIncoming,
  Settings,
  Shield,
  ShieldAlert,
  Users,
} from "lucide-react";

export type NavSection =
  | "dashboard"
  | "hookguard"
  | "approachguard"
  | "incidents"
  | "guardian"
  | "history"
  | "trusted"
  | "emergency"
  | "settings";

export type HookSubPage =
  | "overview"
  | "voice"
  | "video"
  | "bioshield"
  | "pressure"
  | "trust-financial";

export type ApproachSubPage = "calls" | "sms" | "whatsapp" | "websites" | "ads" | "qr";

const NAV_ITEMS: { id: NavSection; label: string; icon: typeof Shield; badge?: string }[] = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "hookguard", label: "HookGuard", icon: Shield, badge: "PRIMARY" },
  { id: "approachguard", label: "ApproachGuard", icon: PhoneIncoming, badge: "SUPPORTING" },
  { id: "incidents", label: "Incident Analysis", icon: FolderKanban },
  { id: "guardian", label: "FraudShield Guardian", icon: Bot },
  { id: "history", label: "Security History", icon: History },
  { id: "trusted", label: "Trusted Circle", icon: Users },
  { id: "emergency", label: "Emergency Response", icon: ShieldAlert },
  { id: "settings", label: "Settings", icon: Settings },
];

export function Sidebar({
  active,
  onSelect,
  userEmail,
  onSignOut,
}: {
  active: NavSection;
  onSelect: (s: NavSection) => void;
  userEmail?: string;
  onSignOut?: () => void;
}) {
  return (
    <aside className="flex w-64 shrink-0 flex-col border-r border-slate-800/80 bg-[#070B16] p-4">
      <div className="flex items-center gap-2.5 px-2 pb-5 border-b border-slate-800/80">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-gradient-to-br from-blue-600 to-purple-600 shadow-lg shadow-blue-950/40">
          <Activity className="h-5 w-5 text-white" />
        </div>
        <div>
          <div className="text-sm font-bold tracking-wide text-white">FraudShield AI</div>
          <div className="text-[11px] text-indigo-300">Hook-First Protection</div>
        </div>
      </div>

      <nav className="mt-4 flex-1 space-y-1">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = active === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onSelect(item.id)}
              className={`flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-left text-sm font-medium transition ${
                isActive
                  ? "bg-gradient-to-r from-blue-600/25 to-purple-600/20 text-white border border-blue-500/40"
                  : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"
              }`}
            >
              <span className="flex items-center gap-2.5">
                <Icon className={`h-4 w-4 ${isActive ? "text-blue-400" : ""}`} />
                <span>{item.label}</span>
              </span>
              {item.badge && (
                <span
                  className={`rounded px-1.5 py-0.5 text-[9px] font-bold tracking-wider ${
                    item.badge === "PRIMARY"
                      ? "bg-blue-500/20 text-blue-300 border border-blue-500/30"
                      : "bg-slate-800 text-slate-400"
                  }`}
                >
                  {item.badge}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {userEmail && (
        <div className="mt-4 border-t border-slate-800/80 pt-3">
          <p className="truncate text-xs text-slate-400">{userEmail}</p>
          {onSignOut && (
            <button
              onClick={onSignOut}
              className="mt-2 w-full rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
            >
              Sign Out
            </button>
          )}
        </div>
      )}
    </aside>
  );
}
