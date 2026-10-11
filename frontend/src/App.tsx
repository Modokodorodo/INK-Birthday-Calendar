import { useCallback, useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { FeedbackProvider } from "./components/feedback";
import Layout from "./components/Layout";
import { Loading } from "./components/ui";
import { api, onUnauthorized } from "./lib/api";
import { SettingsProvider } from "./lib/settings";
import CalendarPage from "./pages/CalendarPage";
import DisplayPage from "./pages/DisplayPage";
import LoginPage from "./pages/LoginPage";
import OverviewPage from "./pages/OverviewPage";
import PersonsPage from "./pages/PersonsPage";
import SettingsPage from "./pages/SettingsPage";

interface Me {
  authenticated: boolean;
  username: string | null;
  auth_enabled: boolean;
}

export default function App() {
  const [me, setMe] = useState<Me | null>(null);

  const check = useCallback(async () => {
    try {
      setMe(await api.get<Me>("/api/auth/me"));
    } catch {
      setMe({ authenticated: false, username: null, auth_enabled: true });
    }
  }, []);

  useEffect(() => {
    void check();
    return onUnauthorized(() => setMe((m) => (m ? { ...m, authenticated: false } : m)));
  }, [check]);

  if (me === null) {
    return (
      <div className="mx-auto max-w-md px-6">
        <Loading />
      </div>
    );
  }

  return (
    <FeedbackProvider>
      {!me.authenticated ? (
        <LoginPage onLogin={check} />
      ) : (
        <SettingsProvider>
          <Layout authEnabled={me.auth_enabled} onLogout={check}>
            <Routes>
              <Route path="/" element={<OverviewPage />} />
              <Route path="/personen" element={<PersonsPage />} />
              <Route path="/kalender" element={<CalendarPage />} />
              <Route path="/display" element={<DisplayPage />} />
              <Route path="/instellingen" element={<SettingsPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Layout>
        </SettingsProvider>
      )}
    </FeedbackProvider>
  );
}
