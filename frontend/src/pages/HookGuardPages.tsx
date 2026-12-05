import { useState, type FormEvent } from "react";
import { Activity, FileAudio, FileVideo, Loader2, Shield } from "lucide-react";
import { api } from "../lib/api";
import { FindingsReport } from "../components/FindingsReport";
import { RiskBadge } from "../components/RiskBadge";
import type { HookSubPage } from "../components/Sidebar";
import type {
  FinancialIntentDetail,
  HookAudioAnalysisResponse,
  HookTextAnalysisResponse,
  HookVideoAnalysisResponse,
  PressureFindingDetail,
} from "../types/fraudshield";

const SUB_TABS: { id: HookSubPage; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "pressure", label: "PressureGuard" },
  { id: "trust-financial", label: "Trust & Financial Intent" },
  { id: "voice", label: "Voice Deepfake" },
  { id: "video", label: "Video Deepfake" },
  { id: "bioshield", label: "BioShield (rPPG)" },
];

export function HookGuardPages({
  subPage,
  onSelectSubPage,
  onAnalysisComplete,
}: {
  subPage: HookSubPage;
  onSelectSubPage: (sub: HookSubPage) => void;
  onAnalysisComplete?: () => void;
}) {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-blue-400">
            Primary Detection System
          </span>
          <h1 className="text-2xl font-bold text-white">HookGuard</h1>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {SUB_TABS.map((t) => (
            <button
              key={t.id}
              onClick={() => onSelectSubPage(t.id)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                subPage === t.id
                  ? "bg-blue-600 text-white"
                  : "border border-slate-800 bg-[#0B1120] text-slate-400 hover:text-slate-200"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {subPage === "overview" && <HookOverviewPanel onAnalysisComplete={onAnalysisComplete} />}
      {subPage === "pressure" && <PressureGuardPanel />}
      {subPage === "trust-financial" && <FinancialIntentPanel />}
      {subPage === "voice" && <VoiceDeepfakePanel onAnalysisComplete={onAnalysisComplete} />}
      {(subPage === "video" || subPage === "bioshield") && (
        <VideoAndBioShieldPanel focusBioShield={subPage === "bioshield"} onAnalysisComplete={onAnalysisComplete} />
      )}
    </div>
  );
}

function HookOverviewPanel({ onAnalysisComplete }: { onAnalysisComplete?: () => void }) {
  const [text, setText] = useState("");
  const [claimedRole, setClaimedRole] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<HookTextAnalysisResponse | null>(null);

  async function handleAnalyze(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await api.analyzeHookText({
        text,
        relationship_claimed: claimedRole.trim() || undefined,
      });
      setResult(res);
      onAnalysisComplete?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Analysis failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <form onSubmit={handleAnalyze} className="rounded-xl border border-slate-800 bg-[#0B1120] p-5 space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-blue-300">
          <Shield className="h-4 w-4" /> Conversation & Social Engineering Analysis
        </div>
        <div>
          <label className="block text-xs text-slate-400">
            Paste suspicious conversation, call transcript, or message
          </label>
          <textarea
            required
            rows={5}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Example: Hi, this is Officer Verma from your bank fraud unit. Your account is compromised..."
            className="mt-1.5 w-full rounded-lg border border-slate-700 bg-[#060913] p-3 text-sm text-white focus:border-blue-500 focus:outline-none"
          />
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-xs text-slate-400">Claimed Relationship / Role (Optional)</label>
            <input
              type="text"
              value={claimedRole}
              onChange={(e) => setClaimedRole(e.target.value)}
              placeholder="e.g., Bank Fraud Officer, Son, Police"
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#060913] px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none"
            />
          </div>
          <div className="flex items-end">
            <button
              type="submit"
              disabled={loading || text.trim().length < 3}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-gradient-to-r from-blue-600 to-purple-600 px-5 py-2.5 text-sm font-semibold text-white hover:opacity-95 disabled:opacity-50"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              <span>{loading ? "Running HookGuard..." : "Analyze with HookGuard"}</span>
            </button>
          </div>
        </div>
        {error && <p className="rounded-lg bg-rose-500/15 p-3 text-xs text-rose-300">{error}</p>}
      </form>

      {result && <FindingsReport report={result} />}
    </div>
  );
}

function PressureGuardPanel() {
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [res, setRes] = useState<{ analysis_mode: string; result: PressureFindingDetail } | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      setRes(await api.analyzePressure({ text }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Pressure analysis failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-4">
      <form onSubmit={handleSubmit} className="rounded-xl border border-slate-800 bg-[#0B1120] p-5 space-y-4">
        <h2 className="text-base font-semibold text-blue-300">PressureGuard — Contextual Coercion & Urgency</h2>
        <textarea
          required
          rows={4}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Paste interaction text to inspect for urgency, intimidation, secrecy, or authority pressure..."
          className="w-full rounded-lg border border-slate-700 bg-[#060913] p-3 text-sm text-white focus:border-blue-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
        >
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          Run PressureGuard
        </button>
        {error && <p className="text-xs text-rose-300">{error}</p>}
      </form>
      {res && (
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5 space-y-3">
          <div className="flex justify-between text-sm">
            <span className="font-semibold text-white">Severity Score ({res.analysis_mode})</span>
            <span className="font-mono text-blue-300">{res.result.severity_score}/100</span>
          </div>
          <p className="text-sm text-slate-300">{res.result.explanation}</p>
          <div className="flex flex-wrap gap-1.5">
            {res.result.triggered_dimensions.map((d) => (
              <span key={d} className="rounded bg-blue-500/15 px-2 py-0.5 text-xs text-blue-300">
                {d.replace(/_/g, " ")}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function FinancialIntentPanel() {
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [res, setRes] = useState<{ analysis_mode: string; result: FinancialIntentDetail } | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      setRes(await api.analyzeFinancialIntent({ text }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Financial intent analysis failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-4">
      <form onSubmit={handleSubmit} className="rounded-xl border border-slate-800 bg-[#0B1120] p-5 space-y-4">
        <h2 className="text-base font-semibold text-rose-300">Financial Intent & Credential Harvesting Check</h2>
        <textarea
          required
          rows={4}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Paste message requesting money transfer, UPI, OTP, PIN, CVV, password, or AnyDesk/TeamViewer..."
          className="w-full rounded-lg border border-slate-700 bg-[#060913] p-3 text-sm text-white focus:border-blue-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg bg-purple-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
        >
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          Analyze Financial Intent
        </button>
        {error && <p className="text-xs text-rose-300">{error}</p>}
      </form>
      {res && (
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5 space-y-3">
          <div className="flex justify-between text-sm">
            <span className="font-semibold text-white">Severity Score ({res.analysis_mode})</span>
            <span className="font-mono text-rose-300">{res.result.severity_score}/100</span>
          </div>
          <p className="text-sm text-slate-300">{res.result.explanation}</p>
          <div className="flex flex-wrap gap-1.5">
            {res.result.detected_intents.map((i) => (
              <span key={i} className="rounded bg-rose-500/15 px-2 py-0.5 text-xs text-rose-300">
                {i.replace(/_/g, " ")}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function VoiceDeepfakePanel({ onAnalysisComplete }: { onAnalysisComplete?: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [claimedRole, setClaimedRole] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [res, setRes] = useState<HookAudioAnalysisResponse | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!file) return;
    setLoading(true);
    setError(null);
    try {
      const data = await api.analyzeHookAudio(file, claimedRole);
      setRes(data);
      onAnalysisComplete?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Audio analysis failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <form onSubmit={handleSubmit} className="rounded-xl border border-slate-800 bg-[#0B1120] p-5 space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-cyan-300">
          <FileAudio className="h-4 w-4" /> Voice Deepfake Detection (AASIST + STT + HookGuard)
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-xs text-slate-400">Upload Audio (.wav, .mp3, .ogg, .opus, .m4a)</label>
            <input
              type="file"
              accept=".wav,.mp3,.ogg,.opus,.m4a,.flac,.webm,.aac"
              required
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="mt-1.5 block w-full text-xs text-slate-300 file:mr-3 file:rounded-lg file:border-0 file:bg-blue-600/20 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-blue-300"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400">Claimed Caller Identity (Optional)</label>
            <input
              type="text"
              value={claimedRole}
              onChange={(e) => setClaimedRole(e.target.value)}
              placeholder="e.g., Cousin, Bank Support"
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-[#060913] px-3 py-2 text-sm text-white"
            />
          </div>
        </div>
        <button
          type="submit"
          disabled={loading || !file}
          className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-blue-600 to-purple-600 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-50"
        >
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          <span>{loading ? "Running AASIST & Transcription..." : "Analyze Voice Recording"}</span>
        </button>
        {error && <p className="rounded-lg bg-rose-500/15 p-3 text-xs text-rose-300">{error}</p>}
      </form>

      {res && (
        <div className="space-y-5">
          <div className="rounded-xl border border-cyan-500/30 bg-[#0B1120] p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-semibold text-white">AASIST Anti-Spoofing Output ({res.voice_deepfake.status})</h3>
              <RiskBadge band={res.risk_summary.risk_band} score={res.risk_summary.overall_risk} />
            </div>
            <p className="text-sm text-slate-300">{res.voice_deepfake.assessment}</p>
            <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
              <div className="rounded bg-[#060913] p-2.5">
                <div className="text-slate-400">Uncalibrated Spoof</div>
                <div className="mt-1 font-mono text-cyan-300">
                  {res.voice_deepfake.uncalibrated_spoof_score !== null
                    ? res.voice_deepfake.uncalibrated_spoof_score.toFixed(4)
                    : "N/A"}
                </div>
              </div>
              <div className="rounded bg-[#060913] p-2.5">
                <div className="text-slate-400">Duration</div>
                <div className="mt-1 font-mono text-white">{res.audio_quality.duration_seconds}s</div>
              </div>
              <div className="rounded bg-[#060913] p-2.5">
                <div className="text-slate-400">Signal Quality</div>
                <div className="mt-1 font-mono text-white">{res.audio_quality.signal_quality}</div>
              </div>
              <div className="rounded bg-[#060913] p-2.5">
                <div className="text-slate-400">STT Status</div>
                <div className="mt-1 font-mono text-white">{res.transcription.status}</div>
              </div>
            </div>
            <p className="text-xs text-amber-300/90">{res.voice_deepfake.calibration_warning}</p>
            {res.transcription.transcript ? (
              <div className="rounded-lg border border-slate-800 bg-[#060913] p-3 text-xs text-slate-200">
                <span className="font-semibold text-slate-400">Transcript: </span>
                {res.transcription.transcript}
              </div>
            ) : (
              <p className="text-xs text-slate-400">{res.transcription.notes}</p>
            )}
          </div>

          {res.transcript_hook_analysis && <FindingsReport report={res.transcript_hook_analysis} />}
        </div>
      )}
    </div>
  );
}

function VideoAndBioShieldPanel({
  focusBioShield,
  onAnalysisComplete,
}: {
  focusBioShield: boolean;
  onAnalysisComplete?: () => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [res, setRes] = useState<HookVideoAnalysisResponse | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!file) return;
    setLoading(true);
    setError(null);
    try {
      const data = await api.analyzeHookVideo(file);
      setRes(data);
      onAnalysisComplete?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Video analysis failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <form onSubmit={handleSubmit} className="rounded-xl border border-slate-800 bg-[#0B1120] p-5 space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-purple-300">
          {focusBioShield ? <Activity className="h-4 w-4" /> : <FileVideo className="h-4 w-4" />}
          <span>
            {focusBioShield
              ? "BioShield rPPG (POS & CHROM Pulse Quality Assessment)"
              : "Video Deepfake Detection & BioShield rPPG"}
          </span>
        </div>
        <div>
          <label className="block text-xs text-slate-400">Upload Video (.mp4, .mov, .webm, .avi, .mkv)</label>
          <input
            type="file"
            accept=".mp4,.mov,.webm,.avi,.mkv"
            required
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="mt-1.5 block w-full text-xs text-slate-300 file:mr-3 file:rounded-lg file:border-0 file:bg-purple-600/20 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-purple-300"
          />
        </div>
        <button
          type="submit"
          disabled={loading || !file}
          className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-blue-600 to-purple-600 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-50"
        >
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          <span>{loading ? "Extracting Landmarks, Classifier & rPPG..." : "Analyze Video & BioShield"}</span>
        </button>
        {error && <p className="rounded-lg bg-rose-500/15 p-3 text-xs text-rose-300">{error}</p>}
      </form>

      {res && (
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold text-blue-300">Video Deepfake Classifier ({res.video_deepfake.status})</h3>
              <RiskBadge band={res.risk_summary.risk_band} score={res.risk_summary.synthetic_media_risk} />
            </div>
            <p className="text-sm text-slate-300">{res.video_deepfake.assessment}</p>
            <div className="grid grid-cols-3 gap-2 text-xs">
              <div className="rounded bg-[#060913] p-2.5">
                <div className="text-slate-400">Frames</div>
                <div className="mt-1 font-mono text-white">{res.video_deepfake.frames_evaluated}</div>
              </div>
              <div className="rounded bg-[#060913] p-2.5">
                <div className="text-slate-400">Mean Fake</div>
                <div className="mt-1 font-mono text-purple-300">
                  {res.video_deepfake.mean_fake_score !== null
                    ? res.video_deepfake.mean_fake_score.toFixed(3)
                    : "N/A"}
                </div>
              </div>
              <div className="rounded bg-[#060913] p-2.5">
                <div className="text-slate-400">Face Ratio</div>
                <div className="mt-1 font-mono text-white">
                  {(res.video_deepfake.faces_detected_ratio * 100).toFixed(0)}%
                </div>
              </div>
            </div>
            <p className="text-xs text-slate-400">{res.video_deepfake.uncertainty_note}</p>
          </div>

          <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold text-emerald-300">BioShield rPPG ({res.bioshield_rppg.status})</h3>
              <span className="rounded bg-slate-800 px-2 py-0.5 text-xs font-mono text-slate-200">
                Quality: {res.bioshield_rppg.signal_quality}
              </span>
            </div>
            <p className="text-sm text-slate-300">{res.bioshield_rppg.assessment}</p>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="rounded bg-[#060913] p-2.5">
                <div className="text-slate-400">POS Estimate</div>
                <div className="mt-1 font-mono text-white">
                  {res.bioshield_rppg.pos_result?.estimated_bpm
                    ? `${res.bioshield_rppg.pos_result.estimated_bpm} BPM (${res.bioshield_rppg.pos_result.spectral_snr_db} dB)`
                    : "Inconclusive"}
                </div>
              </div>
              <div className="rounded bg-[#060913] p-2.5">
                <div className="text-slate-400">CHROM Estimate</div>
                <div className="mt-1 font-mono text-white">
                  {res.bioshield_rppg.chrom_result?.estimated_bpm
                    ? `${res.bioshield_rppg.chrom_result.estimated_bpm} BPM (${res.bioshield_rppg.chrom_result.spectral_snr_db} dB)`
                    : "Inconclusive"}
                </div>
              </div>
            </div>
            <p className="text-xs text-amber-300/90">{res.bioshield_rppg.limitations_notice}</p>
          </div>
        </div>
      )}
    </div>
  );
}
