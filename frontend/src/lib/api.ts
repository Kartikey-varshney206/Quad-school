import { supabase } from "./supabase";
import type {
  AnalysisHistoryItem,
  ApproachAnalysisResponse,
  BioShieldRPPGAssessment,
  FinancialIntentDetail,
  GuardianAnalyzeResponse,
  GuardianSessionInfo,
  HealthStatus,
  HookAudioAnalysisResponse,
  HookTextAnalysisResponse,
  HookVideoAnalysisResponse,
  IncidentDetailResponse,
  OutboundCallResponse,
  PressureFindingDetail,
  TrustedContact,
} from "../types/fraudshield";

const API_BASE = ((import.meta.env.VITE_API_BASE_URL as string | undefined) || "http://localhost:8000").replace(/\/$/, "");

async function getBearerToken(): Promise<string | null> {
  if (!supabase) return null;
  const { data } = await supabase.auth.getSession();
  return data.session?.access_token ?? null;
}

async function getAuthHeaders(): Promise<Record<string, string>> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  const token = await getBearerToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  return headers;
}

async function requestMultipart<T>(path: string, formData: FormData): Promise<T> {
  const token = await getBearerToken();
  const headers: Record<string, string> = {};
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const resp = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers,
    body: formData,
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({}));
    throw new Error(body.detail || `Upload failed (${resp.status})`);
  }
  return resp.json() as Promise<T>;
}

async function requestJson<T>(path: string, options: RequestInit = {}): Promise<T> {
  const authHeaders = await getAuthHeaders();
  const resp = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...authHeaders,
      ...(options.headers || {}),
    },
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${resp.status})`);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  getHealth: () => fetch(`${API_BASE}/api/health`).then((r) => r.json() as Promise<HealthStatus>),

  analyzeHookText: (payload: {
    text: string;
    relationship_claimed?: string;
  }) =>
    requestJson<HookTextAnalysisResponse>("/api/hook/analyze/text", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  analyzePressure: (payload: { text: string; context_notes?: string }) =>
    requestJson<{ module_name: string; analysis_mode: string; result: PressureFindingDetail }>(
      "/api/hook/analyze/pressure",
      { method: "POST", body: JSON.stringify(payload) }
    ),

  analyzeFinancialIntent: (payload: { text: string; context_notes?: string }) =>
    requestJson<{ module_name: string; analysis_mode: string; result: FinancialIntentDetail }>(
      "/api/hook/analyze/financial-intent",
      { method: "POST", body: JSON.stringify(payload) }
    ),

  analyzeHookAudio: (file: File, relationshipClaimed?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (relationshipClaimed?.trim()) {
      fd.append("relationship_claimed", relationshipClaimed.trim());
    }
    return requestMultipart<HookAudioAnalysisResponse>("/api/hook/analyze/audio", fd);
  },

  analyzeHookVideo: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return requestMultipart<HookVideoAnalysisResponse>("/api/hook/analyze/video", fd);
  },

  analyzeBioShieldLive: (blob: Blob, filename = "live_chunk.webm") => {
    const fd = new FormData();
    fd.append("file", blob, filename);
    return requestMultipart<BioShieldRPPGAssessment>("/api/hook/analyze/bioshield-live", fd);
  },

  getHistory: () =>
    requestJson<{ analyses: AnalysisHistoryItem[]; incidents: IncidentDetailResponse[] }>("/api/user/history"),

  deleteAnalysis: (id: string) =>
    requestJson<{ deleted: boolean }>(`/api/user/analyses/${id}`, { method: "DELETE" }),

  // ApproachGuard
  analyzeCall: (file: File, claimedCaller?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (claimedCaller?.trim()) fd.append("claimed_caller", claimedCaller.trim());
    return requestMultipart<ApproachAnalysisResponse>("/api/approach/analyze/call", fd);
  },

  analyzeSms: (payload: { text: string; sender_id?: string }) =>
    requestJson<ApproachAnalysisResponse>("/api/approach/analyze/sms", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  analyzeWhatsapp: (opts: { text?: string; senderLabel?: string; screenshot?: File; voiceNote?: File }) => {
    const fd = new FormData();
    if (opts.text?.trim()) fd.append("text", opts.text.trim());
    if (opts.senderLabel?.trim()) fd.append("sender_label", opts.senderLabel.trim());
    if (opts.screenshot) fd.append("screenshot", opts.screenshot);
    if (opts.voiceNote) fd.append("voice_note", opts.voiceNote);
    return requestMultipart<ApproachAnalysisResponse>("/api/approach/analyze/whatsapp", fd);
  },

  analyzeWebsite: (payload: { url: string; claimed_brand?: string }) =>
    requestJson<ApproachAnalysisResponse>("/api/approach/analyze/website", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  analyzeAdvertisement: (screenshot: File, captionText?: string) => {
    const fd = new FormData();
    fd.append("screenshot", screenshot);
    if (captionText?.trim()) fd.append("caption_text", captionText.trim());
    return requestMultipart<ApproachAnalysisResponse>("/api/approach/analyze/advertisement", fd);
  },

  analyzeQr: (image: File) => {
    const fd = new FormData();
    fd.append("image", image);
    return requestMultipart<ApproachAnalysisResponse>("/api/approach/analyze/qr", fd);
  },

  // Incidents
  listIncidents: () => requestJson<{ incidents: IncidentDetailResponse[] }>("/api/incidents"),

  createIncident: (title: string, analysisIds: string[] = []) =>
    requestJson<{ incident: IncidentDetailResponse }>("/api/incidents", {
      method: "POST",
      body: JSON.stringify({ title, analysis_ids: analysisIds }),
    }),

  getIncident: (id: string) => requestJson<IncidentDetailResponse>(`/api/incidents/${id}`),

  attachAnalysisToIncident: (incidentId: string, analysisId: string) =>
    requestJson<IncidentDetailResponse>(`/api/incidents/${incidentId}/analyses`, {
      method: "POST",
      body: JSON.stringify({ analysis_id: analysisId }),
    }),

  getIncidentReport: (id: string) =>
    requestJson<{ incident: IncidentDetailResponse; report_summary: string; disclaimer: string }>(
      `/api/incidents/${id}/report`
    ),

  deleteIncident: (id: string) =>
    requestJson<{ deleted: boolean }>(`/api/incidents/${id}`, { method: "DELETE" }),

  // Trusted Circle
  listTrustedContacts: () => requestJson<{ contacts: TrustedContact[] }>("/api/user/trusted-contacts"),

  addTrustedContact: (payload: { contact_name: string; verification_method: string; consent_status?: string }) =>
    requestJson<{ contact: TrustedContact }>("/api/user/trusted-contacts", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deleteTrustedContact: (id: string) =>
    requestJson<{ deleted: boolean }>(`/api/user/trusted-contacts/${id}`, { method: "DELETE" }),

  // FraudShield Guardian
  getGuardianSession: () => requestJson<GuardianSessionInfo>("/api/assistant/session"),

  callRegisteredPhone: (payload: { to_number?: string; briefing_note?: string }) =>
    requestJson<OutboundCallResponse>("/api/assistant/call", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  guardianAnalyze: (payload: {
    action: "analyze_text" | "analyze_sms" | "analyze_website" | "get_incident_report" | "get_latest_analysis";
    query: string;
    url?: string;
    incident_id?: string;
  }) =>
    requestJson<GuardianAnalyzeResponse>("/api/assistant/analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
