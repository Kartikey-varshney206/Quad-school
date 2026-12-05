import type { RiskBand } from "../types/fraudshield";

const BAND_STYLES: Record<RiskBand, string> = {
  low: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  moderate: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  high: "bg-orange-500/15 text-orange-300 border-orange-500/30",
  critical: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  unavailable: "bg-slate-700/40 text-slate-300 border-slate-600/40",
};

export function RiskBadge({ band, score }: { band: RiskBand; score?: number | null }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold uppercase tracking-wide ${BAND_STYLES[band]}`}
    >
      <span>{band}</span>
      {score !== null && score !== undefined && <span>• {score}/100</span>}
    </span>
  );
}
