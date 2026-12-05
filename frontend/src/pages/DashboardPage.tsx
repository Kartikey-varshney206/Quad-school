import { ArrowRight, RefreshCw, Shield, ShieldCheck, Sparkles } from "lucide-react";
import { API_BASE } from "../lib/api";
import type { AnalysisHistoryItem, HealthStatus } from "../types/fraudshield";
import type { HookSubPage, NavSection } from "../components/Sidebar";

export function DashboardPage({
  health,
  healthError,
  onRetryHealth,
  history,
  onNavigate,
  onOpenHookSub,
}: {
  health: HealthStatus | null;
  healthError?: string | null;
  onRetryHealth?: () => void;
  history: AnalysisHistoryItem[];
  onNavigate: (section: NavSection) => void;
  onOpenHookSub: (sub: HookSubPage) => void;
}) {
  return (
    <div className="space-y-6">
      {/* HookGuard Primary Hero */}
      <div className="rounded-2xl border border-blue-500/30 bg-gradient-to-br from-[#0E172E] via-[#0B1120] to-[#171230] p-6 shadow-xl">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-2xl">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-blue-500/30 bg-blue-500/10 px-3 py-1 text-xs font-semibold text-blue-300">
              <Shield className="h-3.5 w-3.5" /> PRIMARY DETECTION SYSTEM
            </span>
            <h1 className="mt-3 text-2xl font-bold text-white">HookGuard Intelligence</h1>
            <p className="mt-2 text-sm text-slate-300">
              Analyze how scammers build trust, manufacture urgency or fear, impersonate trusted authorities or family,
              and push victims toward harmful financial actions—independently of how the contact started.
            </p>
            <div className="mt-5 flex flex-wrap gap-3">
              <button
                onClick={() => {
                  onOpenHookSub("overview");
                  onNavigate("hookguard");
                }}
                className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-blue-600 to-purple-600 px-4 py-2.5 text-sm font-semibold text-white hover:opacity-95"
              >
                <span>Analyze Interaction with HookGuard</span>
                <ArrowRight className="h-4 w-4" />
              </button>
              <button
                onClick={() => {
                  onOpenHookSub("voice");
                  onNavigate("hookguard");
                }}
                className="rounded-lg border border-cyan-500/40 bg-cyan-600/15 px-4 py-2.5 text-sm font-medium text-cyan-200 hover:bg-cyan-600/25"
              >
                Check Recent Call (6s Mic)
              </button>
              <button
                onClick={() => {
                  onOpenHookSub("pressure");
                  onNavigate("hookguard");
                }}
                className="rounded-lg border border-slate-700 bg-slate-900/70 px-4 py-2.5 text-sm font-medium text-slate-200 hover:bg-slate-800"
              >
                Run PressureGuard
              </button>
            </div>
          </div>

          {/* Honest Live Backend Status */}
          <div className="w-full rounded-xl border border-slate-800 bg-[#060913]/80 p-4 sm:w-72">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
              <Sparkles className="h-3.5 w-3.5 text-purple-400" /> Backend Status
            </div>
            {health ? (
              <dl className="mt-3 space-y-1.5 text-xs">
                <StatusRow label="API Server" ok={health.status === "ok"} text={health.status} />
                <StatusRow label="NVIDIA NIM" ok={health.nvidia_configured} text={health.nvidia_configured ? "Configured" : "Not configured"} />
                <StatusRow label="Storage" ok text={health.storage_backend || "sqlite"} />
                <StatusRow label="OCR Engine" ok text={health.ocr_engine} />
              </dl>
            ) : healthError ? (
              <div className="mt-3 space-y-2 text-xs">
                <p className="text-rose-300">Backend unreachable at:</p>
                <p className="break-all font-mono text-[11px] text-slate-300">{API_BASE}</p>
                {onRetryHealth && (
                  <button
                    onClick={onRetryHealth}
                    className="inline-flex items-center gap-1.5 rounded border border-slate-700 px-2.5 py-1 text-[11px] text-slate-200 hover:bg-slate-800"
                  >
                    <RefreshCw className="h-3 w-3" /> Retry
                  </button>
                )}
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-400">Checking backend health...</p>
            )}
          </div>
        </div>
      </div>

      {/* Real Data Only: Empty State vs Actual Analyses */}
      <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-white">Recent Verified Analyses</h2>
          <span className="text-xs text-slate-400">{history.length} recorded</span>
        </div>

        {history.length === 0 ? (
          <div className="mt-4 flex flex-col items-center justify-center rounded-lg border border-dashed border-slate-800 py-10 text-center">
            <ShieldCheck className="h-8 w-8 text-slate-600" />
            <p className="mt-2 text-sm font-medium text-slate-300">No analyses recorded yet</p>
            <p className="mt-1 max-w-md text-xs text-slate-500">
              Run your first HookGuard text, pressure, or financial-intent analysis to populate real backend findings.
            </p>
          </div>
        ) : (
          <div className="mt-4 space-y-2">
            {history.slice(0, 5).map((item) => (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-[#060913] px-4 py-3 text-sm"
              >
                <div>
                  <span className="font-medium text-white">{item.module_name}</span>
                  <span className="ml-2 text-xs text-slate-400">({item.cycle_type})</span>
                  <p className="mt-0.5 line-clamp-1 text-xs text-slate-400">{item.explanation}</p>
                </div>
                <div className="text-right text-xs">
                  <span className="font-mono font-semibold text-blue-300">
                    {item.risk_score !== null ? `${item.risk_score}/100` : item.analysis_status}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function StatusRow({ label, ok, text }: { label: string; ok: boolean; text: string }) {
  return (
    <div className="flex items-center justify-between">
      <dt className="text-slate-400">{label}</dt>
      <dd className={ok ? "font-medium text-emerald-400" : "font-medium text-amber-400"}>{text}</dd>
    </div>
  );
}
