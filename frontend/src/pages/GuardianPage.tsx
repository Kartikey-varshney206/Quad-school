import { useEffect, useState, type FormEvent } from "react";
import { Bot, CheckCircle2, Loader2, Radio, ShieldCheck } from "lucide-react";
import { api } from "../lib/api";
import type { GuardianAnalyzeResponse } from "../types/fraudshield";

export function GuardianPage() {
  const [sessionInfo, setSessionInfo] = useState<{ status: string; signed_url: string | null; reason?: string } | null>(
    null
  );
  const [action, setAction] = useState<
    "analyze_text" | "analyze_sms" | "analyze_website" | "get_latest_analysis"
  >("analyze_text");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reply, setReply] = useState<GuardianAnalyzeResponse | null>(null);

  useEffect(() => {
    api.getGuardianSession().then(setSessionInfo).catch(() => setSessionInfo(null));
  }, []);

  async function handleAsk(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await api.guardianAnalyze({
        action,
        query: action === "get_latest_analysis" ? "Summarize my latest check" : query,
        url: action === "analyze_website" ? query : undefined,
      });
      setReply(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Guardian request failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-purple-400">
            ElevenLabs Conversational Interface
          </span>
          <h1 className="text-2xl font-bold text-white">FraudShield Guardian</h1>
        </div>
        <div className="rounded-lg border border-slate-800 bg-[#0B1120] px-3 py-2 text-xs">
          <span className="inline-flex items-center gap-1.5 text-slate-300">
            <Radio className={`h-3.5 w-3.5 ${sessionInfo?.status === "ready" ? "text-emerald-400" : "text-amber-400"}`} />
            Voice Agent: {sessionInfo?.status === "ready" ? "ElevenLabs Signed Session Ready" : "Text Tool Mode (Agent ID not set)"}
          </span>
        </div>
      </div>

      {sessionInfo?.reason && sessionInfo.status !== "ready" && (
        <p className="rounded-lg border border-amber-500/20 bg-amber-500/10 p-3 text-xs text-amber-200">
          {sessionInfo.reason}
        </p>
      )}

      <form onSubmit={handleAsk} className="rounded-xl border border-slate-800 bg-[#0B1120] p-5 space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-purple-300">
          <Bot className="h-4 w-4" /> Ask FraudShield Guardian (Grounded in Real Backend Tools)
        </div>
        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label className="block text-xs text-slate-400">Backend Tool Action</label>
            <select
              value={action}
              onChange={(e) => setAction(e.target.value as typeof action)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#060913] px-3 py-2 text-xs text-white"
            >
              <option value="analyze_text">Analyze Conversation / Transcript</option>
              <option value="analyze_sms">Analyze SMS Message</option>
              <option value="analyze_website">Inspect Website URL Safely</option>
              <option value="get_latest_analysis">Explain My Latest Analysis</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs text-slate-400">
              {action === "analyze_website" ? "URL to Inspect" : "Message / Transcript / Question"}
            </label>
            <input
              type="text"
              required={action !== "get_latest_analysis"}
              disabled={action === "get_latest_analysis"}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={
                action === "analyze_website"
                  ? "https://example.com"
                  : "Paste suspicious text for Guardian to analyze and explain calmly..."
              }
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#060913] px-3 py-2 text-sm text-white"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-blue-600 to-purple-600 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-50"
        >
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          <span>{loading ? "Consulting Backend..." : "Ask FraudShield Guardian"}</span>
        </button>
        {error && <p className="text-xs text-rose-300">{error}</p>}
      </form>

      {reply && (
        <div className="rounded-xl border border-purple-500/30 bg-[#0B1120] p-5 space-y-4">
          <div className="flex items-center gap-2 text-base font-semibold text-white">
            <ShieldCheck className="h-5 w-5 text-emerald-400" /> {reply.guardian_name}
          </div>
          <p className="text-sm leading-relaxed text-slate-200">{reply.calm_summary}</p>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <h4 className="text-xs font-semibold uppercase text-blue-300">Confirmed Backend Indicators</h4>
              <ul className="mt-2 list-disc pl-4 space-y-1 text-xs text-slate-300">
                {reply.confirmed_indicators.map((c, idx) => (
                  <li key={idx}>{c}</li>
                ))}
              </ul>
            </div>
            <div>
              <h4 className="text-xs font-semibold uppercase text-amber-300">Uncertainties & Limitations</h4>
              <ul className="mt-2 list-disc pl-4 space-y-1 text-xs text-slate-300">
                {reply.uncertain_indicators.map((u, idx) => (
                  <li key={idx}>{u}</li>
                ))}
              </ul>
            </div>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase text-emerald-300">Safe Next Steps</h4>
            <ul className="mt-2 space-y-1.5">
              {reply.safe_next_steps.map((s, idx) => (
                <li key={idx} className="flex items-start gap-2 text-xs text-slate-200">
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                  <span>{s}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
