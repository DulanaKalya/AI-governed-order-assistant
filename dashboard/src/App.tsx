import { Activity, Boxes, ClipboardCheck, LogOut, MessageSquare, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { NavLink, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { api, ApiError } from "./api";
import { userManager } from "./auth";
import { roleLabel } from "./format";
import { ApprovalsPage } from "./pages/Approvals";
import { ChatPage } from "./pages/Chat";
import { ModelsPage } from "./pages/Models";
import { OverviewPage } from "./pages/Overview";
import type { Session } from "./types";

type AuthState =
  | { state: "loading" }
  | { state: "signed-out"; notice?: string }
  | { state: "error"; message: string }
  | { state: "signed-in"; session: Session };

function Brand() {
  return (
    <div className="brand">
      <ShieldCheck aria-hidden size={28} strokeWidth={2.2} />
      <div>
        <span className="brand-name">ShopEase</span>
        <span className="brand-sub">AI governance</span>
      </div>
    </div>
  );
}

function SignIn({ notice }: { notice?: string }) {
  const [redirecting, setRedirecting] = useState(false);
  return (
    <main className="signin">
      <div className="signin-card card">
        <Brand />
        <h1>Sign in to the support assistant</h1>
        <p>
          You sign in on the ShopEase identity page. Your password goes to Keycloak only;
          this app receives a short-lived token and checks your role on the server.
        </p>
        {notice && <p className="inline-error" role="status">{notice}</p>}
        <button
          type="button"
          className="button-primary button-wide"
          disabled={redirecting}
          onClick={() => {
            setRedirecting(true);
            void userManager.signinRedirect();
          }}
        >
          Sign in with ShopEase ID
        </button>
        <p className="signin-hint">
          Demo accounts: alice (support representative) and bob (administrator).
        </p>
      </div>
    </main>
  );
}

// The authorization code is single-use: redeem it once even if React runs
// the effect twice (StrictMode in development).
let callbackOnce: Promise<unknown> | null = null;

function Callback({ onDone }: { onDone: () => void }) {
  const navigate = useNavigate();
  useEffect(() => {
    callbackOnce ??= userManager.signinRedirectCallback().catch(() => undefined);
    void callbackOnce.finally(() => {
        navigate("/", { replace: true });
        onDone();
      });
  }, [navigate, onDone]);
  return <p className="center-note">Finishing sign-in</p>;
}

const NAV = [
  { to: "/chat", label: "Chat", Icon: MessageSquare, admin: false },
  { to: "/overview", label: "Overview", Icon: Activity, admin: true },
  { to: "/models", label: "Models", Icon: Boxes, admin: true },
  { to: "/approvals", label: "Approvals", Icon: ClipboardCheck, admin: true },
];

function Shell({ session, onSessionEnded }: { session: Session; onSessionEnded: () => void }) {
  const isAdmin = session.role === "admin";
  return (
    <div className="shell">
      <aside className="sidebar">
        <Brand />
        <nav aria-label="Main" className="side-nav">
          <ul>
            {NAV.filter((item) => isAdmin || !item.admin).map(({ to, label, Icon }) => (
              <li key={to}>
                <NavLink to={to} className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                  <Icon aria-hidden size={17} strokeWidth={2.2} />
                  {label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <div className="account">
          <span className="account-avatar" aria-hidden>
            {session.username.charAt(0).toUpperCase()}
          </span>
          <span className="account-chip">
            <span className="account-name">{session.username}</span>
            <span className="account-role">{roleLabel(session.role)}</span>
          </span>
          <button type="button" className="signout" onClick={() => void userManager.signoutRedirect()}>
            <LogOut aria-hidden size={15} /> Sign out
          </button>
        </div>
      </aside>

      <main className="content">
        <Routes>
          <Route path="/chat" element={<ChatPage session={session} onSessionEnded={onSessionEnded} />} />
          {/* Hiding pages is convenience only: the agent enforces admin access. */}
          {isAdmin && (
            <>
              <Route path="/overview" element={<OverviewPage onSessionEnded={onSessionEnded} />} />
              <Route path="/models" element={<ModelsPage onSessionEnded={onSessionEnded} />} />
              <Route path="/approvals" element={<ApprovalsPage session={session} onSessionEnded={onSessionEnded} />} />
            </>
          )}
          <Route path="*" element={<Navigate to={isAdmin ? "/overview" : "/chat"} replace />} />
        </Routes>
      </main>
    </div>
  );
}

export function App() {
  const [auth, setAuth] = useState<AuthState>({ state: "loading" });
  const [isCallback, setIsCallback] = useState(window.location.pathname === "/callback");

  const loadSession = useCallback(async () => {
    const user = await userManager.getUser();
    if (!user || user.expired) return setAuth({ state: "signed-out" });
    try {
      // The role comes from the verified token on the server, not the browser.
      const session = await api<Session>("/agent/session");
      setAuth({ state: "signed-in", session });
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        await userManager.removeUser();
        return setAuth({ state: "signed-out", notice: "Your session has ended. Sign in again." });
      }
      if (error instanceof ApiError && error.status === 403) {
        await userManager.removeUser();
        return setAuth({ state: "signed-out", notice: "Your account has no ShopEase role." });
      }
      setAuth({ state: "error", message: error instanceof Error ? error.message : String(error) });
    }
  }, []);

  const onSessionEnded = useCallback(() => {
    void userManager.removeUser();
    setAuth({ state: "signed-out", notice: "Your session has ended. Sign in again." });
  }, []);

  const onCallbackDone = useCallback(() => setIsCallback(false), []);

  useEffect(() => {
    if (!isCallback) void loadSession();
  }, [isCallback, loadSession]);

  if (isCallback) return <Callback onDone={onCallbackDone} />;
  if (auth.state === "loading") return <p className="center-note">Loading</p>;
  if (auth.state === "signed-out") return <SignIn notice={auth.notice} />;
  if (auth.state === "error") {
    return (
      <main className="signin">
        <div className="signin-card card">
          <Brand />
          <h1>The assistant is unavailable</h1>
          <p className="inline-error" role="alert">{auth.message}</p>
          <button type="button" className="button-primary" onClick={() => void loadSession()}>
            Try again
          </button>
        </div>
      </main>
    );
  }
  return <Shell session={auth.session} onSessionEnded={onSessionEnded} />;
}
