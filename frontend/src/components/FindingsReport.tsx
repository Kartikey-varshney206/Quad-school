import { AlertTriangle, CheckCircle2, Info, ShieldAlert } from "lucide-react";
import type { HookTextAnalysisResponse } from "../types/fraudshield";
import { RiskBadge } from "./RiskBadge";

export function FindingsReport({ report }: { report: HookTextAnalysisResponse }) {
  const { risk_summary, conversation, pressure, trust_manipulation, financial_intent, recommended_actions } =
    report;

  return (
    <div className="space-y-6">
      {/* Risk Summary Banner */}
      <div className="rounded-xl border border-indigo-500/30 bg-[#0B1120] p-5 shadow-lg shadow-indigo-950/20">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-indigo-400">
              HookGuard Risk Assessment ({report.analysis_mode})
            </p>
            <h3 className="mt-1 text-lg font-semibold text-white">Central Risk Engine Output</h3>
          </div>
          <RiskBadge band={risk_summary.risk_band} score={risk_summary.overall_risk} />
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <MetricBox label="Hook Risk (Primary)" value={risk_summary.hook_risk} accent="text-blue-400" />
          <MetricBox label="Approach Risk" value={risk_summary.approach_risk} accent="text-slate-300" />
          <MetricBox label="Scam Intent" value={risk_summary.scam_intent_risk} accent="text-purple-400" />
          <MetricBox label="Synthetic Media" value={risk_summary.synthetic_media_risk} accent="text-cyan-400" />
        </div>

        <p className="mt-4 text-sm text-slate-300">{report.explanation}</p>
        <p className="mt-2 flex items-start gap-2 text-xs text-slate-400">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-indigo-400" />
          <span>{risk_summary.band_disclaimer}</span>
        </p>
      </div>

      {/* Three HookGuard Sub-Engines */}
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-4">
          <div className="flex items-center justify-between">
            <h4 className="font-semibold text-blue-300">PressureGuard</h4>
            <span className="text-xs font-mono text-slate-300">{pressure.severity_score}/100</span>
          </div>
          <p className="mt-2 text-sm text-slate-300">{pressure.explanation}</p>
          {pressure.triggered_dimensions.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {pressure.triggered_dimensions.map((d) => (
                <span key={d} className="rounded bg-blue-500/15 px-2 py-0.5 text-xs text-blue-300">
                  {d.replace(/_/g, " ")}
                </span>
              ))}
            </div>
          )}
          <EvidenceList quotes={pressure.evidence_quotes} />
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-4">
          <div className="flex items-center justify-between">
            <h4 className="font-semibold text-purple-300">Trust Manipulation</h4>
            <span className="text-xs font-mono text-slate-300">{trust_manipulation.severity_score}/100</span>
          </div>
          <p className="mt-2 text-sm text-slate-300">{trust_manipulation.explanation}</p>
          {trust_manipulation.impersonated_roles.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {trust_manipulation.impersonated_roles.map((r) => (
                <span key={r} className="rounded bg-purple-500/15 px-2 py-0.5 text-xs text-purple-300">
                  {r.replace(/_/g, " ")}
                </span>
              ))}
            </div>
          )}
          <p className="mt-2 text-xs text-amber-300/90">{trust_manipulation.identity_verification_note}</p>
          <EvidenceList quotes={trust_manipulation.evidence_quotes} />
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-4">
          <div className="flex items-center justify-between">
            <h4 className="font-semibold text-rose-300">Financial Intent</h4>
            <span className="text-xs font-mono text-slate-300">{financial_intent.severity_score}/100</span>
          </div>
          <p className="mt-2 text-sm text-slate-300">{financial_intent.explanation}</p>
          {financial_intent.detected_intents.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {financial_intent.detected_intents.map((i) => (
                <span key={i} className="rounded bg-rose-500/15 px-2 py-0.5 text-xs text-rose-300">
                  {i.replace(/_/g, " ")}
                </span>
              ))}
            </div>
          )}
          <EvidenceList quotes={financial_intent.evidence_quotes} />
        </div>
      </div>

      {/* Conversation Intelligence + Recommended Actions */}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-4">
          <h4 className="font-semibold text-slate-200">Conversation Intelligence</h4>
          <div className="mt-3 space-y-2 text-xs text-slate-300">
            <p>
              <span className="text-slate-400">People mentioned:</span>{" "}
              {conversation.people_mentioned.length ? conversation.people_mentioned.join(", ") : "None detected"}
            </p>
            <p>
              <span className="text-slate-400">Organizations:</span>{" "}
              {conversation.organizations_mentioned.length
                ? conversation.organizations_mentioned.join(", ")
                : "None detected"}
            </p>
            {conversation.important_claims.length > 0 && (
              <div>
                <p className="text-slate-400">Key claims:</p>
                <ul className="mt-1 list-disc pl-4 space-y-1">
                  {conversation.important_claims.map((c, idx) => (
                    <li key={idx}>{c}</li>
                  ))}
                </ul>
              </div>
            )}
            {conversation.requests_and_instructions.length > 0 && (
              <div>
                <p className="text-slate-400">Requests / Instructions:</p>
                <ul className="mt-1 list-disc pl-4 space-y-1 text-amber-200">
                  {conversation.requests_and_instructions.map((r, idx) => (
                    <li key={idx}>{r}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-4">
          <h4 className="flex items-center gap-2 font-semibold text-emerald-300">
            <ShieldAlert className="h-4 w-4" /> Recommended Safe Next Steps
          </h4>
          <ul className="mt-3 space-y-2">
            {recommended_actions.map((action, idx) => (
              <li key={idx} className="flex items-start gap-2 text-sm text-slate-200">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                <span>{action}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

function MetricBox({ label, value, accent }: { label: string; value: number | null; accent: string }) {
  return (
    <div className="rounded-lg border border-slate-800 bg-[#060913] p-3">
      <div className="text-xs text-slate-400">{label}</div>
      <div className={`mt-1 text-xl font-bold ${accent}`}>
        {value !== null && value !== undefined ? `${value}/100` : "N/A"}
      </div>
    </div>
  );
}

function EvidenceList({ quotes }: { quotes: string[] }) {
  if (!quotes.length) return null;
  return (
    <div className="mt-3 border-t border-slate-800 pt-2">
      <div className="flex items-center gap-1 text-xs font-medium text-slate-400">
        <AlertTriangle className="h-3 w-3 text-amber-400" /> Triggering Evidence
      </div>
      <ul className="mt-1 space-y-1 text-xs italic text-slate-300">
        {quotes.slice(0, 4).map((q, idx) => (
          <li key={idx}>"{q}"</li>
        ))}
      </ul>
    </div>
  );
}
