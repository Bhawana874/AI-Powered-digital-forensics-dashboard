import React, { useState } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { CommandCenterLayout } from './layouts/CommandCenterLayout';
import { LoginPage } from './pages/LoginPage';
import { DashboardPage } from './pages/DashboardPage';
import { CasesPage, EvidenceVaultPage } from './pages/CasesAndVaultPages';
import { AudioLabPage } from './pages/AudioLabPage';
import { AccentClassificationPage, AudioDeepfakePage } from './pages/AudioDeepfakeAndAccentPages';
import { ApkAnalyzerPage } from './pages/ApkAnalyzerPage';
import { ImageLabPage } from './pages/ImageLabPage';
import {
  AuditLogsPage,
  CorrelationPage,
  ExplainabilityPage,
  ReportsPage,
  SettingsPage,
  ThreatIntelPage,
  TimelinePage,
} from './pages/InvestigationsPages';
import { TOKEN_KEY, USER_KEY } from './services/api';

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

export function App() {
  const [user, setUser] = useState<any>(() => {
    const token = localStorage.getItem(TOKEN_KEY);
    const saved = localStorage.getItem(USER_KEY);
    if (token && saved) {
      try {
        return JSON.parse(saved);
      } catch {
        return null;
      }
    }
    return null;
  });

  function handleLogout() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    setUser(null);
  }

  if (!user) {
    return <LoginPage onAuthenticated={setUser} />;
  }

  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route element={<CommandCenterLayout user={user} onLogout={handleLogout} />}>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/cases" element={<CasesPage />} />
            <Route path="/evidence" element={<EvidenceVaultPage />} />
            <Route path="/audio-lab" element={<AudioLabPage />} />
            <Route path="/audio-deepfake" element={<AudioDeepfakePage />} />
            <Route path="/accent" element={<AccentClassificationPage />} />
            <Route path="/apk-analyzer" element={<ApkAnalyzerPage />} />
            <Route path="/image-lab" element={<ImageLabPage />} />
            <Route path="/correlation" element={<CorrelationPage />} />
            <Route path="/timeline" element={<TimelinePage />} />
            <Route path="/threat-intel" element={<ThreatIntelPage />} />
            <Route path="/explainability" element={<ExplainabilityPage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/audit" element={<AuditLogsPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
