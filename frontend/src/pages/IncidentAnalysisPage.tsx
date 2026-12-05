import { useEffect, useState, type FormEvent } from "react";
import { FolderPlus, Trash2 } from "lucide-react";
import { RiskBadge } from "../components/RiskBadge";
import { api } from "../lib/api";
import type { AnalysisHistoryItem, IncidentDetailResponse } from "../types/fraudshield";

export function IncidentAnalysisPage({ history }: { history: AnalysisHistoryItem[] }) {
  const [incidents, setIncidents] = useState<IncidentDetailResponse[]>([]);
  const [selected, setSelected] = useState<IncidentDetailResponse | null>(null);
  const [title, setTitle] = useState("");
  const [attachId, setAttachId] = useState("");
  const [reportText, setReportText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    try {
      const res = await api.listIncidents();
      setIncidents(res.incidents);
    } catch {
      setIncidents([]);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const res = await api.createIncident(title);
      setTitle("");
      setSelected(res.incident);
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create incident");
    }
  }

  async function openIncident(id: string) {
    setReportText(null);
    setSelected(await api.getIncident(id));
  }

  async function handleAttach() {
    if (!selected || !attachId) return;
    const updated = await api.attachAnalysisToIncident(selected.id, attachId);
    setSelected(updated);
    setAttachId("");
    refresh();
  }

  async function handleReport() {
    if (!selected) return;
    const rep = await api.getIncidentReport(selected.id);
    setReportText(`${rep.report_summary}\n\n${rep.disclaimer}`);
  }

  async function handleDelete(id: string) {
    await api.deleteIncident(id);
    if (selected?.id === id) setSelected(null);
    refresh();
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-white">Incident Analysis</h1>

      <form onSubmit={handleCreate} className="flex flex-wrap gap-3 rounded-xl border border-slate-800 bg-[#0B1120] p-4">
        <input
          type="text"
          required
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="New Incident Title (e.g., Fake Bank Call + Phishing SMS)"
          className="flex-1 rounded-lg border border-slate-700 bg-[#060913] px-3 py-2 text-sm text-white"
        />
        <button
          type="submit"
          className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white"
        >
          <FolderPlus className="h-4 w-4" /> Create Incident
        </button>
      </form>
      {error && <p className="text-xs text-rose-300">{error}</p>}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-2 rounded-xl border border-slate-800 bg-[#0B1120] p-4">
          <h2 className="text-sm font-semibold text-slate-300">Your Incidents ({incidents.length})</h2>
          {incidents.length === 0 ? (
            <p className="py-6 text-center text-xs text-slate-500">No incidents grouped yet.</p>
          ) : (
            incidents.map((inc) => (
              <div
                key={inc.id}
                className={`flex items-center justify-between rounded-lg border p-3 text-xs cursor-pointer ${
                  selected?.id === inc.id ? "border-blue-500 bg-blue-600/10" : "border-slate-800 bg-[#060913]"
                }`}
                onClick={() => openIncident(inc.id)}
              >
                <div>
                  <div className="font-semibold text-white">{inc.title}</div>
                  <div className="text-slate-400">Overall: {inc.overall_risk ?? "N/A"}/100</div>
                </div>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    handleDelete(inc.id);
                  }}
                  className="text-slate-500 hover:text-rose-400"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))
          )}
        </div>

        <div className="lg:col-span-2 space-y-4">
          {!selected ? (
            <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-8 text-center text-sm text-slate-400">
              Select or create an incident to view its timeline, Hook vs. Approach findings, and combined report.
            </div>
          ) : (
            <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-bold text-white">{selected.title}</h2>
                <RiskBadge band={selected.risk_band} score={selected.overall_risk} />
              </div>

              <div className="grid grid-cols-3 gap-3 text-xs">
                <div className="rounded bg-[#060913] p-3">
                  <div className="text-slate-400">Hook Risk</div>
                  <div className="mt-1 text-base font-bold text-blue-400">{selected.hook_risk ?? "N/A"}/100</div>
                </div>
                <div className="rounded bg-[#060913] p-3">
                  <div className="text-slate-400">Approach Risk</div>
                  <div className="mt-1 text-base font-bold text-purple-300">{selected.approach_risk ?? "N/A"}/100</div>
                </div>
                <div className="rounded bg-[#060913] p-3">
                  <div className="text-slate-400">Overall Risk</div>
                  <div className="mt-1 text-base font-bold text-white">{selected.overall_risk ?? "N/A"}/100</div>
                </div>
              </div>

              <p className="text-sm text-slate-300">{selected.combined_explanation}</p>

              {/* Attach Existing Evidence */}
              <div className="flex flex-wrap gap-2">
                <select
                  value={attachId}
                  onChange={(e) => setAttachId(e.target.value)}
                  className="flex-1 rounded-lg border border-slate-700 bg-[#060913] px-3 py-2 text-xs text-white"
                >
                  <option value="">Attach an analysis from Security History...</option>
                  {history.map((h) => (
                    <option key={h.id} value={h.id}>
                      {h.module_name} ({h.cycle_type}) — {h.risk_score ?? "N/A"}/100
                    </option>
                  ))}
                </select>
                <button
                  onClick={handleAttach}
                  disabled={!attachId}
                  className="rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white disabled:opacity-50"
                >
                  Attach Evidence
                </button>
                <button
                  onClick={handleReport}
                  className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-200 hover:bg-slate-800"
                >
                  Generate Report
                </button>
              </div>

              {reportText && (
                <pre className="whitespace-pre-wrap rounded-lg border border-indigo-500/30 bg-[#060913] p-3 text-xs text-slate-200">
                  {reportText}
                </pre>
              )}

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Chronological Timeline ({selected.timeline.length})
                </h3>
                <div className="mt-2 space-y-2">
                  {selected.timeline.map((item) => (
                    <div key={item.analysis_id} className="rounded border border-slate-800 bg-[#060913] p-3 text-xs">
                      <div className="flex justify-between font-semibold">
                        <span className="text-blue-300">
                          [{item.cycle_type.toUpperCase()}] {item.module_name}
                        </span>
                        <span className="text-slate-300">{item.risk_score ?? "N/A"}/100</span>
                      </div>
                      <p className="mt-1 text-slate-300">{item.explanation}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
