import { useCallback, useEffect, useState } from "react";
import type { Session } from "@supabase/supabase-js";
import { Sidebar, type ApproachSubPage, type HookSubPage, type NavSection } from "./components/Sidebar";
import { ApproachGuardPages } from "./pages/ApproachGuardPages";
import { AuthGate } from "./pages/AuthGate";
import { DashboardPage } from "./pages/DashboardPage";
import { GuardianPage } from "./pages/GuardianPage";
import { HookGuardPages } from "./pages/HookGuardPages";
import {
  EmergencyResponsePage,
  SecurityHistoryPage,
  SettingsPage,
} from "./pages/HistoryAndSettingsPages";
import { IncidentAnalysisPage } from "./pages/IncidentAnalysisPage";
import { TrustedCirclePage } from "./pages/TrustedCirclePage";
import { api } from "./lib/api";
import { isSupabaseConfigured, supabase } from "./lib/supabase";
import type { AnalysisHistoryItem, HealthStatus } from "./types/fraudshield";

export function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [section, setSection] = useState<NavSection>("dashboard");
  const [hookSubPage, setHookSubPage] = useState<HookSubPage>("overview");
  const [approachSubPage, setApproachSubPage] = useState<ApproachSubPage>("sms");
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
    return (
      <AuthGate
        onAuthenticated={(nextSession) => {
          setSection("dashboard");
          setSession(nextSession);
        }}
      />
    );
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
            <ApproachGuardPages
              subPage={approachSubPage}
              onSelectSubPage={setApproachSubPage}
              onAnalysisComplete={refreshHistory}
            />
          )}
          {section === "incidents" && <IncidentAnalysisPage history={history} />}
          {section === "guardian" && <GuardianPage />}
          {section === "history" && <SecurityHistoryPage history={history} onRefresh={refreshHistory} />}
          {section === "trusted" && <TrustedCirclePage />}
          {section === "emergency" && <EmergencyResponsePage />}
          {section === "settings" && <SettingsPage health={health} />}
        </div>
      </main>
    </div>
  );
}

export default App;
