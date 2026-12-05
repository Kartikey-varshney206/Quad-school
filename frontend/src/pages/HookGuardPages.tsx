import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Activity, Camera, CameraOff, FileAudio, FileVideo, Loader2, Mic, Square, Shield } from "lucide-react";
import { api } from "../lib/api";
import { FindingsReport } from "../components/FindingsReport";
import { RiskBadge } from "../components/RiskBadge";
import type { HookSubPage } from "../components/Sidebar";
import type {
  BioShieldRPPGAssessment,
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
      {subPage === "video" && <VideoDeepfakePanel onAnalysisComplete={onAnalysisComplete} />}
      {subPage === "bioshield" && <LiveBioShieldPanel />}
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
  const [recording, setRecording] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(6);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const timerRef = useRef<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [res, setRes] = useState<HookAudioAnalysisResponse | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current);
      micStreamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  async function runAudioFileAnalysis(audioFile: File) {
    setLoading(true);
    setError(null);
    try {
      const data = await api.analyzeHookAudio(audioFile, claimedRole);
      setRes(data);
      onAnalysisComplete?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Audio analysis failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!file) return;
    await runAudioFileAnalysis(file);
  }

  function stopMicCaptureEarly() {
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
  }

  async function startLiveMicCallCheck() {
    setError(null);
    setRes(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      micStreamRef.current = stream;
      const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
        ? "audio/webm;codecs=opus"
        : "audio/webm";
      const recorder = new MediaRecorder(stream, { mimeType });
      recorderRef.current = recorder;
      const chunks: BlobPart[] = [];

      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunks.push(ev.data);
      };
      recorder.onstop = async () => {
        setRecording(false);
        stream.getTracks().forEach((t) => t.stop());
        micStreamRef.current = null;
        if (timerRef.current) {
          window.clearInterval(timerRef.current);
          timerRef.current = null;
        }
        const blob = new Blob(chunks, { type: mimeType });
        const micFile = new File([blob], "live_call_mic.webm", { type: mimeType });
        await runAudioFileAnalysis(micFile);
      };

      setRecording(true);
      setSecondsLeft(6);
      recorder.start();

      let remaining = 6;
      timerRef.current = window.setInterval(() => {
        remaining -= 1;
        setSecondsLeft(Math.max(0, remaining));
        if (remaining <= 0) {
          stopMicCaptureEarly();
        }
      }, 1000);
    } catch (err) {
      setRecording(false);
      setError(err instanceof Error ? err.message : "Microphone access was denied.");
    }
  }

  return (
    <div className="space-y-6">
      {/* Live Post-Call / Speakerphone Mic Check */}
      <div className="rounded-xl border border-blue-500/30 bg-gradient-to-br from-[#0B1326] to-[#11172E] p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold text-blue-300">
              <Mic className="h-4 w-4" /> Quick Call Voice Check (6-Second Laptop Mic Analysis)
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              Just finished or put a suspicious call on speaker? Click below to record 5–7 seconds from your microphone,
              run AASIST voice deepfake detection + speech transcription + threat/scam intent, and get an instant Scam
              Risk Indicator %.
            </p>
          </div>
          {!recording ? (
            <button
              type="button"
              disabled={loading}
              onClick={startLiveMicCallCheck}
              className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-blue-600 to-purple-600 px-5 py-2.5 text-sm font-semibold text-white hover:opacity-95 disabled:opacity-50"
            >
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Mic className="h-4 w-4" />}
              <span>{loading ? "Analyzing Call Audio..." : "Analyze Call via Mic (6s)"}</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={stopMicCaptureEarly}
              className="inline-flex items-center gap-2 rounded-lg bg-rose-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-rose-500"
            >
              <Square className="h-4 w-4" />
              <span>Listening ({secondsLeft}s) — Stop & Analyze</span>
            </button>
          )}
        </div>
      </div>

      {/* Upload Existing Call / Audio File */}
      <form onSubmit={handleSubmit} className="rounded-xl border border-slate-800 bg-[#0B1120] p-5 space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-cyan-300">
          <FileAudio className="h-4 w-4" /> Or Upload Call Recording (.wav, .mp3, .ogg, .opus, .m4a)
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-xs text-slate-400">Choose Audio File</label>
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
          disabled={loading || recording || !file}
          className="inline-flex items-center gap-2 rounded-lg border border-cyan-500/40 bg-cyan-600/20 px-5 py-2.5 text-sm font-semibold text-cyan-200 hover:bg-cyan-600/30 disabled:opacity-50"
        >
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          <span>{loading ? "Running AASIST & Transcription..." : "Analyze Uploaded Audio"}</span>
        </button>
        {error && <p className="rounded-lg bg-rose-500/15 p-3 text-xs text-rose-300">{error}</p>}
      </form>

      {res && (
        <div className="space-y-5">
          {/* Clear Scam Percentage + Synthetic Voice Summary */}
          <div className="rounded-xl border border-cyan-500/30 bg-[#0B1120] p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="text-xs uppercase tracking-wider text-cyan-400">Voice &amp; Conversation Assessment</p>
                <h3 className="text-lg font-bold text-white">
                  Scam Risk Indicator:{" "}
                  {res.risk_summary.overall_risk !== null ? `${res.risk_summary.overall_risk}%` : "N/A"} (
                  {res.risk_summary.risk_band.toUpperCase()})
                </h3>
              </div>
              <RiskBadge band={res.risk_summary.risk_band} score={res.risk_summary.overall_risk} />
            </div>
            <p className="text-sm text-slate-300">{res.voice_deepfake.assessment}</p>
            <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
              <div className="rounded bg-[#060913] p-2.5">
                <div className="text-slate-400">Scam Intent Risk</div>
                <div className="mt-1 font-mono text-rose-300">
                  {res.risk_summary.scam_intent_risk !== null ? `${res.risk_summary.scam_intent_risk}%` : "N/A"}
                </div>
              </div>
              <div className="rounded bg-[#060913] p-2.5">
                <div className="text-slate-400">AASIST Synthetic Score</div>
                <div className="mt-1 font-mono text-cyan-300">
                  {res.voice_deepfake.uncalibrated_spoof_score !== null
                    ? `${(res.voice_deepfake.uncalibrated_spoof_score * 100).toFixed(1)}% (uncalibrated)`
                    : "N/A"}
                </div>
              </div>
              <div className="rounded bg-[#060913] p-2.5">
                <div className="text-slate-400">Duration</div>
                <div className="mt-1 font-mono text-white">{res.audio_quality.duration_seconds}s</div>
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

function VideoDeepfakePanel({
  onAnalysisComplete,
}: {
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
          <FileVideo className="h-4 w-4" />
          <span>Video Deepfake Detection (Choose File)</span>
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
          <span>{loading ? "Extracting Landmarks & Classifying Video..." : "Analyze Uploaded Video"}</span>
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
              <h3 className="font-semibold text-emerald-300">Supporting rPPG ({res.bioshield_rppg.status})</h3>
              <span className="rounded bg-slate-800 px-2 py-0.5 text-xs font-mono text-slate-200">
                Quality: {res.bioshield_rppg.signal_quality}
              </span>
            </div>
            <p className="text-sm text-slate-300">{res.bioshield_rppg.assessment}</p>
            <p className="text-xs text-amber-300/90">{res.bioshield_rppg.limitations_notice}</p>
          </div>
        </div>
      )}
    </div>
  );
}

function LiveBioShieldPanel() {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const activeRef = useRef(false);

  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState("");
  const [running, setRunning] = useState(false);
  const [phaseLabel, setPhaseLabel] = useState("Camera inactive");
  const [error, setError] = useState<string | null>(null);
  const [liveResult, setLiveResult] = useState<BioShieldRPPGAssessment | null>(null);

  const stopCamera = useCallback(() => {
    activeRef.current = false;
    setRunning(false);
    setPhaseLabel("Camera stopped");
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
  }, []);

  useEffect(() => {
    navigator.mediaDevices
      ?.enumerateDevices()
      .then((list) => setDevices(list.filter((d) => d.kind === "videoinput")))
      .catch(() => {});
    return () => {
      stopCamera();
    };
  }, [stopCamera]);

  async function recordSingleWindow(stream: MediaStream, durationMs = 5500): Promise<Blob> {
    return new Promise((resolve, reject) => {
      const mimeType = MediaRecorder.isTypeSupported("video/webm;codecs=vp8")
        ? "video/webm;codecs=vp8"
        : "video/webm";
      const recorder = new MediaRecorder(stream, { mimeType });
      const chunks: BlobPart[] = [];
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunks.push(ev.data);
      };
      recorder.onerror = () => reject(new Error("Camera recording error."));
      recorder.onstop = () => resolve(new Blob(chunks, { type: mimeType }));
      recorder.start();
      setTimeout(() => {
        if (recorder.state !== "inactive") recorder.stop();
      }, durationMs);
    });
  }

  async function startLiveBioShield() {
    setError(null);
    try {
      const constraints: MediaStreamConstraints = {
        video: selectedDeviceId
          ? {
              deviceId: { exact: selectedDeviceId },
              width: { ideal: 480 },
              height: { ideal: 360 },
              frameRate: { ideal: 25 },
            }
          : {
              facingMode: "user",
              width: { ideal: 480 },
              height: { ideal: 360 },
              frameRate: { ideal: 25 },
            },
        audio: false,
      };
      const stream = await navigator.mediaDevices.getUserMedia(constraints);
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      // Refresh device labels after permission grant so phone camera names show clearly
      const updated = await navigator.mediaDevices.enumerateDevices();
      setDevices(updated.filter((d) => d.kind === "videoinput"));

      activeRef.current = true;
      setRunning(true);

      while (activeRef.current && streamRef.current) {
        setPhaseLabel("Capturing 4.5s live facial pulse window...");
        const chunk = await recordSingleWindow(stream, 4500);
        if (!activeRef.current) break;
        setPhaseLabel("Analyzing forehead & cheek rPPG on FastAPI...");
        const res = await api.analyzeBioShieldLive(chunk, "live_camera.webm");
        if (!activeRef.current) break;
        setLiveResult(res);
        setPhaseLabel("Live monitoring active (updating every ~4.5s)");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not access camera or analyze live stream.");
      stopCamera();
    }
  }

  function getLivenessSummary(res: BioShieldRPPGAssessment) {
    if (res.signal_quality === "sufficient" && res.pos_result?.estimated_bpm) {
      return {
        tone: "border-emerald-500/40 bg-emerald-500/10 text-emerald-200",
        headline: `Real-Person Pulse Signal Detected (~${res.pos_result.estimated_bpm} BPM)`,
        detail:
          "Coherent physiological skin-perfusion pulse observed across facial ROIs. Supporting live human indicator only—not proof of identity.",
      };
    }
    if (res.signal_quality === "degraded") {
      return {
        tone: "border-amber-500/40 bg-amber-500/10 text-amber-200",
        headline: "Weak / Degraded Pulse Signal — Improve Lighting & Hold Steady",
        detail:
          "Cannot confirm clearly yet; face movement, uneven light, or low frame rate is degrading the pulse signal.",
      };
    }
    return {
      tone: "border-slate-700 bg-slate-900/70 text-slate-200",
      headline: "Inconclusive Signal — Hold Face Steady in Clear Light",
      detail:
        "Insufficient rPPG signal quality to assess live pulse. Note: inconclusive rPPG does NOT prove synthetic or fake video.",
    };
  }

  const verdict = liveResult ? getLivenessSummary(liveResult) : null;

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-emerald-500/30 bg-[#0B1120] p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold text-emerald-300">
              <Activity className="h-4 w-4" /> Real-Time BioShield rPPG (Live Camera / Phone Camera)
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              Connect your phone camera (or webcam), grant explicit camera permission, and hold steady in good light.
              Every ~5.5 seconds, FastAPI extracts forehead &amp; cheek RGB series using MediaPipe + POS/CHROM.
            </p>
          </div>
          <span className="rounded-full border border-slate-700 bg-[#060913] px-3 py-1 text-xs text-slate-300">
            {phaseLabel}
          </span>
        </div>

        <div className="grid gap-3 sm:grid-cols-3">
          <div className="sm:col-span-2">
            <label className="block text-xs text-slate-400">Select Camera Device (Phone Camera / Webcam)</label>
            <select
              disabled={running}
              value={selectedDeviceId}
              onChange={(e) => setSelectedDeviceId(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#060913] px-3 py-2 text-xs text-white"
            >
              <option value="">Default Front / Connected Camera</option>
              {devices.map((d, idx) => (
                <option key={d.deviceId || idx} value={d.deviceId}>
                  {d.label || `Camera ${idx + 1}`}
                </option>
              ))}
            </select>
          </div>
          <div className="flex items-end gap-2">
            {!running ? (
              <button
                type="button"
                onClick={startLiveBioShield}
                className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-500"
              >
                <Camera className="h-4 w-4" /> Start Live rPPG
              </button>
            ) : (
              <button
                type="button"
                onClick={stopCamera}
                className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-500"
              >
                <CameraOff className="h-4 w-4" /> Stop Camera
              </button>
            )}
          </div>
        </div>

        {error && <p className="rounded-lg bg-rose-500/15 p-3 text-xs text-rose-300">{error}</p>}

        <div className="grid gap-4 lg:grid-cols-2">
          <div className="overflow-hidden rounded-xl border border-slate-800 bg-[#060913]">
            <video ref={videoRef} autoPlay playsInline muted className="aspect-video w-full object-cover" />
          </div>

          <div className="space-y-3">
            {verdict ? (
              <div className={`rounded-xl border p-4 space-y-2 ${verdict.tone}`}>
                <div className="text-sm font-bold">{verdict.headline}</div>
                <p className="text-xs opacity-90">{verdict.detail}</p>
              </div>
            ) : (
              <div className="rounded-xl border border-slate-800 bg-[#060913] p-4 text-xs text-slate-400">
                Start the live camera to begin real-time pulse-signal monitoring.
              </div>
            )}

            {liveResult && (
              <div className="rounded-xl border border-slate-800 bg-[#060913] p-4 space-y-2 text-xs">
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <span className="text-slate-400">POS Pulse: </span>
                    <span className="font-mono text-white">
                      {liveResult.pos_result?.estimated_bpm ? `${liveResult.pos_result.estimated_bpm} BPM` : "N/A"}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-400">CHROM Pulse: </span>
                    <span className="font-mono text-white">
                      {liveResult.chrom_result?.estimated_bpm ? `${liveResult.chrom_result.estimated_bpm} BPM` : "N/A"}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-400">Signal Quality: </span>
                    <span className="font-mono text-emerald-300">{liveResult.signal_quality}</span>
                  </div>
                  <div>
                    <span className="text-slate-400">Tracked Frames: </span>
                    <span className="font-mono text-white">
                      {liveResult.tracked_frames} @ {liveResult.fps} FPS
                    </span>
                  </div>
                </div>
                <p className="text-amber-300/90 pt-1">{liveResult.limitations_notice}</p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
