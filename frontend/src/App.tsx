import { useEffect, useState } from "react";
import { AUTH_EXPIRED, clearAuth, loadAuth, saveAuth } from "./auth";
import type { AuthUser } from "./types";
import Chat from "./components/Chat";
import Dashboard from "./components/Dashboard";
import Login from "./components/Login";

export default function App() {
  const [auth, setAuth] = useState<AuthUser | null>(loadAuth);
  const [view, setView] = useState<"chat" | "dashboard">("chat");

  // api.ts fires this event when the server rejects our token (expired or revoked)
  useEffect(() => {
    const onExpired = () => setAuth(null);
    window.addEventListener(AUTH_EXPIRED, onExpired);
    return () => window.removeEventListener(AUTH_EXPIRED, onExpired);
  }, []);

  function logout() {
    clearAuth();
    setAuth(null);
    setView("chat");
  }

  if (!auth) {
    return (
      <Login
        onLogin={(user) => {
          saveAuth(user);
          setAuth(user);
        }}
      />
    );
  }
  if (view === "dashboard" && auth.role === "admin") {
    return <Dashboard onBack={() => setView("chat")} />;
  }
  return <Chat user={auth} onLogout={logout} onOpenDashboard={() => setView("dashboard")} />;
}
