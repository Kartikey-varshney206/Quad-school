import { supabase } from "./supabase";
import type {
  AnalysisHistoryItem,
  HealthStatus,
  HookAudioAnalysisResponse,
  HookTextAnalysisResponse,
  HookVideoAnalysisResponse,
  PressureFindingDetail,
  FinancialIntentDetail,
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

  getHistory: () =>
    requestJson<{ analyses: AnalysisHistoryItem[]; incidents: unknown[] }>("/api/user/history"),

  deleteAnalysis: (id: string) =>
    requestJson<{ deleted: boolean }>(`/api/user/analyses/${id}`, { method: "DELETE" }),
};
