import { useCallback, useEffect, useState } from "react";
import { Sidebar, type ApproachSubPage, type HookSubPage, type NavSection } from "./components/Sidebar";
import { ApproachGuardPages } from "./pages/ApproachGuardPages";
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
import type { AnalysisHistoryItem, HealthStatus } from "./types/fraudshield";

export function App() {
  const [section, setSection] = useState<NavSection>("dashboard");
  const [hookSubPage, setHookSubPage] = useState<HookSubPage>("overview");
  const [approachSubPage, setApproachSubPage] = useState<ApproachSubPage>("sms");
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [history, setHistory] = useState<AnalysisHistoryItem[]>([]);

  const refreshHealth = useCallback(() => {
    setHealthError(null);
    api
      .getHealth()
      .then((h) => {
        setHealth(h);
        setHealthError(null);
      })
      .catch((err) => {
        setHealth(null);
        setHealthError(err instanceof Error ? err.message : "Backend unreachable");
      });
  }, []);

  const refreshHistory = useCallback(() => {
    api
      .getHistory()
      .then((res) => setHistory(res.analyses))
      .catch(() => setHistory([]));
  }, []);

  useEffect(() => {
    refreshHealth();
    refreshHistory();
  }, [refreshHealth, refreshHistory]);

  return (
    <div className="flex min-h-screen bg-[#060913] text-slate-100">
      <Sidebar active={section} onSelect={setSection} />
      <main className="flex-1 overflow-y-auto p-6 lg:p-8">
        <div className="mx-auto max-w-6xl">
          {section === "dashboard" && (
            <DashboardPage
              health={health}
              healthError={healthError}
              onRetryHealth={refreshHealth}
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
