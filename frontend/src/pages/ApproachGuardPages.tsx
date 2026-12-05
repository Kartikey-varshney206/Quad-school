import { useState, type FormEvent } from "react";
import { Globe, Loader2, Megaphone, MessageSquare, PhoneCall, QrCode, Smartphone } from "lucide-react";
import { FindingsReport } from "../components/FindingsReport";
import { RiskBadge } from "../components/RiskBadge";
import type { ApproachSubPage } from "../components/Sidebar";
import { api } from "../lib/api";
import type { ApproachAnalysisResponse } from "../types/fraudshield";

const TABS: { id: ApproachSubPage; label: string; icon: typeof PhoneCall }[] = [
  { id: "calls", label: "Calls", icon: PhoneCall },
  { id: "sms", label: "SMS", icon: Smartphone },
  { id: "whatsapp", label: "WhatsApp", icon: MessageSquare },
  { id: "websites", label: "Websites", icon: Globe },
  { id: "ads", label: "Advertisements", icon: Megaphone },
  { id: "qr", label: "QR Codes", icon: QrCode },
];

export function ApproachGuardPages({
  subPage,
  onSelectSubPage,
  onAnalysisComplete,
}: {
  subPage: ApproachSubPage;
  onSelectSubPage: (s: ApproachSubPage) => void;
  onAnalysisComplete?: () => void;
}) {
  const [text, setText] = useState("");
  const [secondaryInput, setSecondaryInput] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ApproachAnalysisResponse | null>(null);

  function switchTab(next: ApproachSubPage) {
    onSelectSubPage(next);
    setResult(null);
    setError(null);
    setFile(null);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      let res: ApproachAnalysisResponse;
      if (subPage === "calls") {
        if (!file) throw new Error("Select a call recording file.");
        res = await api.analyzeCall(file, secondaryInput);
      } else if (subPage === "sms") {
        res = await api.analyzeSms({ text, sender_id: secondaryInput || undefined });
      } else if (subPage === "whatsapp") {
        res = await api.analyzeWhatsapp({
          text: text || undefined,
          senderLabel: secondaryInput || undefined,
          screenshot: file && !file.type.startsWith("audio/") ? file : undefined,
          voiceNote: file && file.type.startsWith("audio/") ? file : undefined,
        });
      } else if (subPage === "websites") {
        res = await api.analyzeWebsite({ url: text, claimed_brand: secondaryInput || undefined });
      } else if (subPage === "ads") {
        if (!file) throw new Error("Upload an advertisement screenshot.");
        res = await api.analyzeAdvertisement(file, text || undefined);
      } else {
        if (!file) throw new Error("Upload a QR code image.");
        res = await api.analyzeQr(file);
      }
      setResult(res);
      onAnalysisComplete?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "ApproachGuard analysis failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Supporting Entry-Point Detection
          </span>
          <h1 className="text-2xl font-bold text-white">ApproachGuard</h1>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {TABS.map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                onClick={() => switchTab(t.id)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                  subPage === t.id
                    ? "bg-slate-700 text-white border border-slate-500"
                    : "border border-slate-800 bg-[#0B1120] text-slate-400 hover:text-slate-200"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>
      </div>

      <form onSubmit={handleSubmit} className="rounded-xl border border-slate-800 bg-[#0B1120] p-5 space-y-4">
        {(subPage === "sms" || subPage === "whatsapp" || subPage === "websites" || subPage === "ads") && (
          <div>
            <label className="block text-xs text-slate-400">
              {subPage === "websites"
                ? "Suspicious Website URL (https://...)"
                : subPage === "ads"
                ? "Ad Caption / Extra Notes (Optional)"
                : "Pasted Message Text"}
            </label>
            {subPage === "websites" ? (
              <input
                type="url"
                required
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="https://example-bank-verify.xyz/login"
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#060913] px-3 py-2 text-sm text-white"
              />
            ) : (
              <textarea
                rows={4}
                required={subPage === "sms"}
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="Paste SMS, WhatsApp text, or ad caption..."
                className="mt-1 w-full rounded-lg border border-slate-700 bg-[#060913] p-3 text-sm text-white"
              />
            )}
          </div>
        )}

        {(subPage === "calls" || subPage === "whatsapp" || subPage === "ads" || subPage === "qr") && (
          <div>
            <label className="block text-xs text-slate-400">
              {subPage === "calls"
                ? "Upload Call Recording (.wav, .mp3, .ogg, .m4a)"
                : subPage === "whatsapp"
                ? "Optional Screenshot or Voice Note"
                : subPage === "ads"
                ? "Upload Advertisement Screenshot (.png, .jpg, .webp)"
                : "Upload QR Code Image (.png, .jpg, .webp)"}
            </label>
            <input
              type="file"
              required={subPage !== "whatsapp"}
              accept={subPage === "calls" ? "audio/*" : subPage === "whatsapp" ? "image/*,audio/*" : "image/*"}
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="mt-1.5 block w-full text-xs text-slate-300 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-800 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-slate-200"
            />
          </div>
        )}

        {(subPage === "calls" || subPage === "sms" || subPage === "whatsapp" || subPage === "websites") && (
          <div>
            <label className="block text-xs text-slate-400">
              {subPage === "websites" ? "Claimed Brand / Organization (Optional)" : "Claimed Sender / Caller (Optional)"}
            </label>
            <input
              type="text"
              value={secondaryInput}
              onChange={(e) => setSecondaryInput(e.target.value)}
              placeholder="e.g., SBI, Amazon, Tax Dept"
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#060913] px-3 py-2 text-sm text-white"
            />
          </div>
        )}

        <button
          type="submit"
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
        >
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          <span>{loading ? "Inspecting & Forwarding to HookGuard..." : "Analyze Entry Vector"}</span>
        </button>
        {error && <p className="rounded-lg bg-rose-500/15 p-3 text-xs text-rose-300">{error}</p>}
      </form>

      {result && (
        <div className="space-y-5">
          <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="text-xs uppercase text-slate-400">ApproachGuard • {result.channel}</p>
                <h3 className="text-base font-semibold text-white">Entry-Point Assessment</h3>
              </div>
              <RiskBadge band={result.risk_summary.risk_band} score={result.risk_summary.overall_risk} />
            </div>
            <p className="text-sm text-slate-300">{result.explanation}</p>

            {result.qr && (
              <div className="rounded-lg border border-amber-500/30 bg-[#060913] p-3 text-xs space-y-1">
                <p className="font-semibold text-amber-300">{result.qr.safety_notice}</p>
                <p className="text-slate-300">
                  Type: <span className="font-mono">{result.qr.payload_type}</span> | Payload:{" "}
                  <span className="font-mono break-all">{result.qr.payloads[0] || "None decoded"}</span>
                </p>
              </div>
            )}

            {result.ocr && result.ocr.extracted_text && (
              <div className="rounded-lg border border-slate-800 bg-[#060913] p-3 text-xs">
                <p className="font-semibold text-slate-400">OCR Text ({result.ocr.engine_used}):</p>
                <p className="mt-1 whitespace-pre-wrap text-slate-300">{result.ocr.extracted_text}</p>
              </div>
            )}

            {result.extracted_urls.length > 0 && (
              <div className="space-y-1.5 text-xs">
                <p className="font-semibold text-slate-400">Inspected URLs:</p>
                {result.extracted_urls.map((u, idx) => (
                  <div key={idx} className="rounded border border-slate-800 bg-[#060913] p-2.5">
                    <div className="font-mono text-blue-300 break-all">{u.url}</div>
                    <div className="mt-1 text-slate-400">
                      Reputation: {u.reputation_status} | Signals:{" "}
                      {u.risk_indicators.length ? u.risk_indicators.join("; ") : "None flagged"}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {result.hook_analysis && <FindingsReport report={result.hook_analysis} />}
        </div>
      )}
    </div>
  );
}
