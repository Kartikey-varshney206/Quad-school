export type RiskBand = "low" | "moderate" | "high" | "critical" | "unavailable";
export type AnalysisStatus = "completed" | "inconclusive" | "unavailable" | "failed";
export type SignalQuality = "sufficient" | "degraded" | "insufficient" | "unavailable";

export interface Finding {
  module_name: string;
  category: "synthetic_media" | "scam_intent" | "approach_vector";
  description: string;
  evidence: string[];
  model_output?: Record<string, unknown> | null;
  confidence: string;
  uncertainty: string;
  signal_quality: SignalQuality;
  recommended_action: string;
}

export interface ConversationExtraction {
  people_mentioned: string[];
  organizations_mentioned: string[];
  important_claims: string[];
  requests_and_instructions: string[];
}

export interface PressureFindingDetail {
  triggered_dimensions: string[];
  evidence_quotes: string[];
  severity_score: number;
  explanation: string;
}

export interface TrustManipulationDetail {
  impersonated_roles: string[];
  trust_tactics: string[];
  evidence_quotes: string[];
  identity_verification_note: string;
  severity_score: number;
  explanation: string;
}

export interface FinancialIntentDetail {
  detected_intents: string[];
  evidence_quotes: string[];
  severity_score: number;
  explanation: string;
}

export interface HookRiskSummary {
  hook_risk: number | null;
  approach_risk: number | null;
  overall_risk: number | null;
  scam_intent_risk: number | null;
  synthetic_media_risk: number | null;
  risk_band: RiskBand;
  band_disclaimer: string;
}

export interface HookTextAnalysisResponse {
  analysis_id?: string | null;
  status: AnalysisStatus;
  persisted: boolean;
  conversation: ConversationExtraction;
  pressure: PressureFindingDetail;
  trust_manipulation: TrustManipulationDetail;
  financial_intent: FinancialIntentDetail;
  risk_summary: HookRiskSummary;
  findings: Finding[];
  recommended_actions: string[];
  explanation: string;
  analysis_mode: string;
  created_at: string;
}

export interface HealthStatus {
  status: string;
  app_env: string;
  supabase_configured: boolean;
  nvidia_configured: boolean;
  nvidia_model: string | null;
  elevenlabs_configured: boolean;
  ocr_engine: string;
  model_device: string;
}

export interface AnalysisHistoryItem {
  id: string;
  cycle_type: "hook" | "approach";
  module_name: string;
  input_type: string;
  analysis_status: AnalysisStatus;
  risk_score: number | null;
  explanation: string;
  created_at: string;
}

export interface AudioQualityMetrics {
  duration_seconds: number;
  sample_rate_hz: number;
  rms_level: number;
  clipping_ratio: number;
  signal_quality: SignalQuality;
  quality_notes: string[];
}

export interface AASISTAssessment {
  status: AnalysisStatus;
  model_name: string;
  windows_evaluated: number;
  raw_spoof_logit: number | null;
  raw_bonafide_logit: number | null;
  uncalibrated_spoof_score: number | null;
  assessment: string;
  calibration_warning: string;
}

export interface TranscriptionResult {
  status: AnalysisStatus;
  provider: string;
  transcript: string | null;
  language: string | null;
  notes: string;
}

export interface HookAudioAnalysisResponse {
  analysis_id?: string | null;
  status: AnalysisStatus;
  persisted: boolean;
  audio_quality: AudioQualityMetrics;
  voice_deepfake: AASISTAssessment;
  transcription: TranscriptionResult;
  transcript_hook_analysis: HookTextAnalysisResponse | null;
  risk_summary: HookRiskSummary;
  findings: Finding[];
  recommended_actions: string[];
  explanation: string;
  created_at: string;
}

export interface VideoDeepfakeAssessment {
  status: AnalysisStatus;
  model_name: string;
  frames_evaluated: number;
  faces_detected_ratio: number;
  mean_fake_score: number | null;
  max_fake_score: number | null;
  assessment: string;
  uncertainty_note: string;
}

export interface RPPGMethodResult {
  method: string;
  estimated_bpm: number | null;
  spectral_snr_db: number | null;
  peak_power_ratio: number | null;
}

export interface BioShieldRPPGAssessment {
  status: AnalysisStatus;
  signal_quality: SignalQuality;
  fps: number;
  duration_seconds: number;
  tracked_frames: number;
  rois_extracted: string[];
  pos_result: RPPGMethodResult | null;
  chrom_result: RPPGMethodResult | null;
  roi_bpm_estimates: Record<string, number | null>;
  quality_reasons: string[];
  assessment: string;
  limitations_notice: string;
}

export interface HookVideoAnalysisResponse {
  analysis_id?: string | null;
  status: AnalysisStatus;
  persisted: boolean;
  video_deepfake: VideoDeepfakeAssessment;
  bioshield_rppg: BioShieldRPPGAssessment;
  risk_summary: HookRiskSummary;
  findings: Finding[];
  recommended_actions: string[];
  explanation: string;
  created_at: string;
}

export interface URLInspectionResult {
  url: string;
  domain: string;
  scheme: string;
  is_shortener: boolean;
  has_ip_host: boolean;
  suspicious_tld: boolean;
  reputation_status: string;
  reputation_hits: string[];
  risk_indicators: string[];
}

export interface OCRResult {
  status: AnalysisStatus;
  engine_used: string;
  extracted_text: string;
  notes: string;
}

export interface QRDecodeResult {
  decoded: boolean;
  payloads: string[];
  payload_type: string;
  upi_params: Record<string, string>;
  url_inspections: URLInspectionResult[];
  safety_notice: string;
}

export interface ApproachAnalysisResponse {
  analysis_id?: string | null;
  channel: string;
  status: AnalysisStatus;
  persisted: boolean;
  approach_risk: number | null;
  extracted_urls: URLInspectionResult[];
  ocr?: OCRResult | null;
  qr?: QRDecodeResult | null;
  impersonation_claims: string[];
  hook_analysis?: HookTextAnalysisResponse | null;
  risk_summary: HookRiskSummary;
  findings: Finding[];
  recommended_actions: string[];
  explanation: string;
  created_at: string;
}

export interface IncidentTimelineItem {
  analysis_id: string;
  cycle_type: string;
  module_name: string;
  input_type: string;
  analysis_status: string;
  risk_score: number | null;
  explanation: string;
  created_at: string;
}

export interface IncidentDetailResponse {
  id: string;
  title: string;
  status: string;
  hook_risk: number | null;
  approach_risk: number | null;
  overall_risk: number | null;
  risk_band: RiskBand;
  timeline: IncidentTimelineItem[];
  hook_findings: IncidentTimelineItem[];
  approach_findings: IncidentTimelineItem[];
  combined_explanation: string;
  recommended_actions: string[];
  created_at: string;
}

export interface GuardianAnalyzeResponse {
  guardian_name: string;
  action_executed: string;
  calm_summary: string;
  confirmed_indicators: string[];
  uncertain_indicators: string[];
  safe_next_steps: string[];
  guardrails_enforced: string[];
}

export interface TrustedContact {
  id: string;
  contact_name: string;
  verification_method: string;
  consent_status: string;
  created_at: string;
}

export interface GuardianSessionInfo {
  status: string;
  signed_url: string | null;
  agent_id?: string;
  widget_url?: string | null;
  share_url?: string | null;
  phone_calling_configured?: boolean;
  default_phone_masked?: string | null;
  reason?: string;
}

export interface OutboundCallResponse {
  success: boolean;
  status: string;
  message: string;
  to_number_masked?: string | null;
  conversation_id?: string | null;
  call_sid?: string | null;
  created_at: string;
}
