import { createElement, useEffect, useState, type FormEvent } from "react";
import { Bot, CheckCircle2, ExternalLink, Loader2, PhoneCall, Radio, ShieldCheck } from "lucide-react";
import { api } from "../lib/api";
import type {
  GuardianAnalyzeResponse,
  GuardianSessionInfo,
  OutboundCallResponse,
} from "../types/fraudshield";

export function GuardianPage() {
  const [sessionInfo, setSessionInfo] = useState<GuardianSessionInfo | null>(null);
  const [phoneInput, setPhoneInput] = useState("");
  const [briefingNote, setBriefingNote] = useState("");
  const [calling, setCalling] = useState(false);
  const [callResult, setCallResult] = useState<OutboundCallResponse | null>(null);
  const [callError, setCallError] = useState<string | null>(null);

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

  useEffect(() => {
    if (!sessionInfo?.agent_id) return;
    const scriptId = "elevenlabs-convai-widget-script";
    if (!document.getElementById(scriptId)) {
      const s = document.createElement("script");
      s.id = scriptId;
      s.src = "https://unpkg.com/@elevenlabs/convai-widget-embed";
      s.async = true;
      s.type = "text/javascript";
      document.body.appendChild(s);
    }
  }, [sessionInfo?.agent_id]);

  async function handleCallMyPhone(e: FormEvent) {
    e.preventDefault();
    setCalling(true);
    setCallError(null);
    setCallResult(null);
    try {
      const res = await api.callRegisteredPhone({
        to_number: phoneInput.trim() || undefined,
        briefing_note: briefingNote.trim() || undefined,
      });
      setCallResult(res);
    } catch (err) {
      setCallError(err instanceof Error ? err.message : "Could not place outbound call.");
    } finally {
      setCalling(false);
    }
  }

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
            ElevenLabs + Twilio Conversational Voice Interface
          </span>
          <h1 className="text-2xl font-bold text-white">FraudShield Guardian</h1>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="rounded-lg border border-slate-800 bg-[#0B1120] px-3 py-2 text-xs">
            <span className="inline-flex items-center gap-1.5 text-slate-300">
              <Radio
                className={`h-3.5 w-3.5 ${
                  sessionInfo?.status === "ready" ? "text-emerald-400" : "text-amber-400"
                }`}
              />
              {sessionInfo?.status === "ready"
                ? "ElevenLabs Agent Ready"
                : "Agent Setup Needed (ELEVENLABS_AGENT_ID)"}
            </span>
          </div>
          {sessionInfo?.share_url && (
            <a
              href={sessionInfo.share_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-500/40 bg-indigo-600/20 px-3 py-2 text-xs font-medium text-indigo-200 hover:bg-indigo-600/30"
            >
              <span>Open Workspace / Talk Link</span>
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
        </div>
      </div>

      {/* Outbound Twilio Phone Call Card */}
      <form
        onSubmit={handleCallMyPhone}
        className="rounded-xl border border-emerald-500/30 bg-gradient-to-br from-[#0B1424] to-[#0E1729] p-5 space-y-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold text-emerald-300">
              <PhoneCall className="h-4 w-4" /> Call My Registered Phone (Twilio + Guardian)
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              Click to have FraudShield Guardian place an outbound call from your Twilio number to your registered
              phone, briefed with your latest scan findings.
            </p>
          </div>
          {sessionInfo?.default_phone_masked && (
            <span className="rounded bg-slate-800 px-2.5 py-1 text-xs font-mono text-slate-300">
              Default: {sessionInfo.default_phone_masked}
            </span>
          )}
        </div>

        <div className="grid gap-3 sm:grid-cols-3">
          <div>
            <label className="block text-xs text-slate-400">
              Registered Phone (E.164, optional if set in .env)
            </label>
            <input
              type="tel"
              value={phoneInput}
              onChange={(e) => setPhoneInput(e.target.value)}
              placeholder={sessionInfo?.default_phone_masked || "+919876543210"}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#060913] px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400">Briefing Context (Optional)</label>
            <input
              type="text"
              value={briefingNote}
              onChange={(e) => setBriefingNote(e.target.value)}
              placeholder="e.g., Just got an urgent bank OTP call"
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#060913] px-3 py-2 text-sm text-white"
            />
          </div>
          <div className="flex items-end">
            <button
              type="submit"
              disabled={calling}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              {calling ? <Loader2 className="h-4 w-4 animate-spin" /> : <PhoneCall className="h-4 w-4" />}
              <span>{calling ? "Dialing Phone..." : "Call My Phone Now"}</span>
            </button>
          </div>
        </div>

        {callError && <p className="rounded-lg bg-rose-500/15 p-3 text-xs text-rose-300">{callError}</p>}
        {callResult && (
          <div
            className={`rounded-lg border p-3 text-xs ${
              callResult.success
                ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-200"
                : "border-amber-500/40 bg-amber-500/10 text-amber-200"
            }`}
          >
            <p className="font-semibold">
              Status: {callResult.status.toUpperCase()} — {callResult.message}
            </p>
            {callResult.call_sid && (
              <p className="mt-1 font-mono text-[11px]">
                Call SID: {callResult.call_sid} | Conversation: {callResult.conversation_id}
              </p>
            )}
          </div>
        )}
      </form>

      {sessionInfo?.reason && sessionInfo.status !== "ready" && (
        <p className="rounded-lg border border-amber-500/20 bg-amber-500/10 p-3 text-xs text-amber-200">
          {sessionInfo.reason}
        </p>
      )}

      {sessionInfo?.agent_id && (
        <div className="rounded-xl border border-indigo-500/30 bg-[#0B1120] p-4">
          <p className="mb-2 text-xs font-semibold text-indigo-300">
            Live Browser Voice Widget (Agent: {sessionInfo.agent_id})
          </p>
          {createElement("elevenlabs-convai", { "agent-id": sessionInfo.agent_id })}
        </div>
      )}

      {/* Text / Tool Mode Guardian */}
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
