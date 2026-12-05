import { useCallback, useEffect, useState } from "react";
import type { Session } from "@supabase/supabase-js";
import { Sidebar, type HookSubPage, type NavSection } from "./components/Sidebar";
import { AuthGate } from "./pages/AuthGate";
import { DashboardPage } from "./pages/DashboardPage";
import { HookGuardPages } from "./pages/HookGuardPages";
import {
  EmergencyResponsePage,
  SecurityHistoryPage,
  SettingsPage,
} from "./pages/HistoryAndSettingsPages";
import { api } from "./lib/api";
import { isSupabaseConfigured, supabase } from "./lib/supabase";
import type { AnalysisHistoryItem, HealthStatus } from "./types/fraudshield";

export function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [section, setSection] = useState<NavSection>("dashboard");
  const [hookSubPage, setHookSubPage] = useState<HookSubPage>("overview");
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [history, setHistory] = useState<AnalysisHistoryItem[]>([]);

  useEffect(() => {
    api.getHealth().then(setHealth).catch(() => setHealth(null));

    if (!isSupabaseConfigured || !supabase) {
      setAuthLoading(false);
      return;
    }

    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session);
      setAuthLoading(false);
    });

    const { data: listener } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      setSession(nextSession);
    });

    return () => {
      listener.subscription.unsubscribe();
    };
  }, []);

  const refreshHistory = useCallback(() => {
    if (!session) return;
    api
      .getHistory()
      .then((res) => setHistory(res.analyses))
      .catch(() => setHistory([]));
  }, [session]);

  useEffect(() => {
    if (session) {
      refreshHistory();
    }
  }, [session, refreshHistory]);

  if (authLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#060913] text-sm text-slate-400">
        Loading FraudShield AI...
      </div>
    );
  }

  if (!session) {
    return <AuthGate />;
  }

  return (
    <div className="flex min-h-screen bg-[#060913] text-slate-100">
      <Sidebar
        active={section}
        onSelect={setSection}
        userEmail={session.user.email}
        onSignOut={() => supabase?.auth.signOut()}
      />
      <main className="flex-1 overflow-y-auto p-6 lg:p-8">
        <div className="mx-auto max-w-6xl">
          {section === "dashboard" && (
            <DashboardPage
              health={health}
              history={history}
              onNavigate={setSection}
              onOpenHookSub={setHookSubPage}
            />
          )}
          {section === "hookguard" && (
            <HookGuardPages
              subPage={hookSubPage}
              onSelectSubPage={setHookSubPage}
              onAnalysisComplete={refreshHistory}
            />
          )}
          {section === "approachguard" && (
            <PhasePlaceholder
              title="ApproachGuard (Supporting Detection System)"
              description="Calls, SMS, WhatsApp, SSRF-safe Websites, Advertisements (EasyOCR), and local QR scanning are scheduled in Broad Phase 3."
            />
          )}
          {section === "incidents" && (
            <PhasePlaceholder
              title="Incident Analysis"
              description="Chronological incident timelines, grouped Hook + Approach findings, and combined reports are scheduled in Broad Phase 3."
            />
          )}
          {section === "guardian" && (
            <PhasePlaceholder
              title="FraudShield Guardian (ElevenLabs)"
              description="Voice & conversational interface explaining verified backend findings is scheduled in Broad Phase 4."
            />
          )}
          {section === "history" && <SecurityHistoryPage history={history} onRefresh={refreshHistory} />}
          {section === "trusted" && (
            <PhasePlaceholder
              title="Trusted Circle"
              description="Trusted contact verification methods and consent tracking are scheduled in Broad Phase 3."
            />
          )}
          {section === "emergency" && <EmergencyResponsePage />}
          {section === "settings" && <SettingsPage health={health} />}
        </div>
      </main>
    </div>
  );
}

function PhasePlaceholder({ title, description }: { title: string; description: string }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-6">
      <h1 className="text-xl font-bold text-white">{title}</h1>
      <p className="mt-2 text-sm text-slate-400">{description}</p>
    </div>
  );
}

export default App;
