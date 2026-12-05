import { Trash2 } from "lucide-react";
import { api } from "../lib/api";
import type { AnalysisHistoryItem, HealthStatus } from "../types/fraudshield";

export function SecurityHistoryPage({
  history,
  onRefresh,
}: {
  history: AnalysisHistoryItem[];
  onRefresh: () => void;
}) {
  async function handleDelete(id: string) {
    await api.deleteAnalysis(id);
    onRefresh();
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-white">Security History</h1>
        <button
          onClick={onRefresh}
          className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
        >
          Refresh
        </button>
      </div>

      {history.length === 0 ? (
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-8 text-center text-sm text-slate-400">
          No analysis history found yet.
        </div>
      ) : (
        <div className="space-y-3">
          {history.map((item) => (
            <div
              key={item.id}
              className="flex items-start justify-between gap-4 rounded-xl border border-slate-800 bg-[#0B1120] p-4"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold text-white">{item.module_name}</span>
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] uppercase text-slate-300">
                    {item.cycle_type}
                  </span>
                  {item.risk_score !== null && (
                    <span className="text-xs font-mono text-blue-300">{item.risk_score}/100</span>
                  )}
                </div>
                <p className="mt-1 text-xs text-slate-300">{item.explanation}</p>
                <p className="mt-1 text-[11px] text-slate-500">
                  {new Date(item.created_at).toLocaleString()}
                </p>
              </div>
              <button
                onClick={() => handleDelete(item.id)}
                title="Delete analysis"
                className="rounded-lg border border-slate-800 p-2 text-slate-400 hover:border-rose-500/40 hover:text-rose-300"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function EmergencyResponsePage() {
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-white">Emergency Response Checklist</h1>
      <div className="rounded-xl border border-rose-500/30 bg-[#0B1120] p-6 space-y-3 text-sm text-slate-300">
        <p className="font-semibold text-rose-300">If you shared an OTP, PIN, password, or sent money:</p>
        <ul className="list-disc pl-5 space-y-1.5">
          <li>Immediately call your bank using the official number on the back of your debit/credit card to freeze accounts.</li>
          <li>Disconnect or uninstall any remote-access tool (AnyDesk, TeamViewer, QuickSupport) immediately.</li>
          <li>Report cyber fraud promptly (in India, call <strong>1930</strong> or visit <strong>cybercrime.gov.in</strong>; elsewhere contact local law enforcement / national fraud hotline).</li>
          <li>Preserve screenshots, call logs, and UPI/transaction reference IDs in Incident Analysis.</li>
        </ul>
      </div>
    </div>
  );
}

export function SettingsPage({ health }: { health: HealthStatus | null }) {
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-white">Settings & Privacy</h1>
      <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-6 space-y-3 text-sm text-slate-300">
        <p>
          <strong>Media Retention Policy:</strong> Raw audio/video uploads are temporary by default and deleted after
          processing unless explicit retention consent is granted.
        </p>
        <p>
          <strong>Configured LLM Model:</strong>{" "}
          <span className="font-mono text-blue-300">{health?.nvidia_model || "Not configured"}</span>
        </p>
        <p>
          <strong>OCR Engine:</strong> <span className="font-mono text-blue-300">{health?.ocr_engine || "easyocr"}</span>
        </p>
      </div>
    </div>
  );
}
