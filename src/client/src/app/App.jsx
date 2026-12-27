import { useCallback, useEffect, useRef, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { ACCESS_CHANGED, api } from "../api/client";
import Logo from "../components/ui/Logo";
import { ErrorState } from "../components/ui/States";
import AppProviders from "./AppProviders";
import Shell from "./Shell";
import { SIGNING_OUT, userFrom } from "./user";
import WaitingPage from "./WaitingPage";

/**
 * Everything behind the login. Checks the account each time the page changes, and
 * when a request is refused because the account changed.
 */
export default function App() {
  const [session, setSession] = useState({ status: "checking" });
  const { pathname } = useLocation();
  const navigate = useNavigate();

  const isChecking = useRef(false);

  const check = useCallback(async () => {
    if (isChecking.current) return;
    isChecking.current = true;
    try {
      const user = userFrom((await api.get("/api/auth/verify")).user);
      // Keep the same object if nothing changed, so nothing reloads
      setSession((current) => (JSON.stringify(current.user) === JSON.stringify(user) ? current : { status: "in", user }));
    } catch (error) {
      if (error.status === 401) setSession({ status: "out" });
      else if (error.status === 403) setSession({ status: "out", notice: error.message });
      // A lost connection does not mean the teacher is signed out
      else setSession((current) => (current.status === "in" ? current : { status: "error", message: error.message }));
    } finally {
      isChecking.current = false;
    }
  }, []);

  useEffect(() => {
    check();
  }, [check, pathname]);

  useEffect(() => {
    window.addEventListener(ACCESS_CHANGED, check);
    return () => window.removeEventListener(ACCESS_CHANGED, check);
  }, [check]);

  const signOut = useCallback(async () => {
    if (!window.dispatchEvent(new Event(SIGNING_OUT, { cancelable: true }))) return;
    try {
      await api.post("/api/auth/signout");
    } catch (error) {
      // The session is still open on the server, so do not look signed out
      toast.error(`You are still signed in. ${error.message}`);
      return;
    }
    navigate("/login", { replace: true });
  }, [navigate]);

  if (session.status === "out") return <Navigate to="/login" replace state={{ notice: session.notice }} />;
  if (session.status === "error") return <main><ErrorState as="h1" message={session.message} onRetry={check} /></main>;
  if (session.status === "checking") {
    return (
      <div className="grid min-h-dvh place-items-center">
        <div role="status" className="animate-pulse"><Logo size={56} /><span className="sr-only">Loading</span></div>
      </div>
    );
  }
  if (session.user.status === "waiting") return <WaitingPage user={session.user} onCheck={check} onSignOut={signOut} />;
  return <AppProviders user={session.user} signOut={signOut}><Shell /></AppProviders>;
}
