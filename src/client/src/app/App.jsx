import { useCallback, useEffect, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../api/client";
import Logo from "../components/ui/Logo";
import { ErrorState } from "../components/ui/States";
import AppProviders from "./AppProviders";
import Shell from "./Shell";
import { forgetUser, userFrom } from "./user";

/** Everything behind the login. Checks the session each time the page changes. */
export default function App() {
  const [session, setSession] = useState({ status: "checking" });
  const { pathname } = useLocation();
  const navigate = useNavigate();

  const check = useCallback(async () => {
    try {
      const { user } = await api.get("/api/auth/verify");
      // Keep the same object for the same teacher, so nothing reloads
      setSession((current) => (current.user?.email === user.email ? current : { status: "in", user: userFrom(user) }));
    } catch (error) {
      if (error.status === 401 || error.status === 403) setSession({ status: "out" });
      // A lost connection does not mean the teacher is signed out
      else setSession((current) => (current.status === "in" ? current : { status: "error", message: error.message }));
    }
  }, []);

  useEffect(() => {
    check();
  }, [check, pathname]);

  const signOut = useCallback(async () => {
    try {
      await api.post("/api/auth/signout");
    } catch (error) {
      // The session is still open on the server, so do not look signed out
      toast.error(`You are still signed in. ${error.message}`);
      return;
    }
    forgetUser();
    navigate("/login", { replace: true });
  }, [navigate]);

  if (session.status === "out") return <Navigate to="/login" replace />;
  if (session.status === "error") return <main><ErrorState message={session.message} onRetry={check} /></main>;
  if (session.status === "checking") {
    return (
      <div className="grid min-h-dvh place-items-center">
        <div role="status" className="animate-pulse"><Logo size={56} /><span className="sr-only">Loading</span></div>
      </div>
    );
  }
  return <AppProviders user={session.user} signOut={signOut}><Shell /></AppProviders>;
}
