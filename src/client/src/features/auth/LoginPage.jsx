import { useEffect, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { api } from "../../api/client";
import Logo from "../../components/ui/Logo";
import SchoolLogo from "../../components/ui/SchoolLogo";
import Weave from "../../components/ui/Weave";
import { FULL_NAME, pageTitle, STUDENT_NOTE, TAGLINE } from "../../lib/app.js";
import { APP_COVER } from "../../lib/covers";

const CONNECTION_ERROR = {
  title: "Could not reach the server",
  text: "Check your connection, then refresh this page.",
};

export default function LoginPage() {
  const navigate = useNavigate();
  const { state } = useLocation();
  // Why someone was signed out, for example because the account was deactivated
  const [error, setError] = useState(state?.notice ? { title: "You can't use this account", text: state.notice } : null);
  const [isSigningIn, setIsSigningIn] = useState(false);
  const [isSignedIn, setIsSignedIn] = useState(false);

  useEffect(() => {
    document.title = pageTitle("Sign in");
    // Already signed in: skip this page
    api.get("/api/auth/verify").then(() => setIsSignedIn(true), () => {});
  }, []);

  useEffect(() => {
    /* global google */
    const handleCredentialResponse = async (response) => {
      setError(null);
      setIsSigningIn(true);
      try {
        const res = await fetch("/api/auth/google", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ token: response.credential }),
        });
        const data = await res.json();
        if (res.ok) {
          navigate("/dashboard");
        } else {
          setError(
            res.status === 403
              ? { title: "You can't use this account", text: data.error }
              : { title: "Sign-in failed", text: "Please try again. If it keeps happening, contact the administrator." },
          );
        }
      } catch (e) {
        console.error("Error during login:", e);
        setError(CONNECTION_ERROR);
      } finally {
        setIsSigningIn(false);
      }
    };

    const initializeGoogleSignIn = async () => {
      const res = await fetch("/api/auth/client_id");
      const { client_id } = await res.json();
      if (!client_id) {
        setError({
          title: "Google sign-in is not set up",
          text: "Add CLIENT_ID to the .env file, then restart the server.",
        });
        return;
      }

      google.accounts.id.initialize({
        client_id,
        callback: handleCredentialResponse,
      });

      google.accounts.id.renderButton(document.getElementById("googleSignInDiv"), {
        theme: "outline",
        size: "large",
        text: "continue_with", // shows "Continue with Google"
        shape: "pill",
      });
    };

    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.onload = () => initializeGoogleSignIn().catch(() => setError(CONNECTION_ERROR));
    script.onerror = () =>
      setError({
        title: "Google sign-in could not load",
        text: "Check your internet connection, then refresh this page.",
      });
    document.body.appendChild(script);
    return () => script.remove();
  }, [navigate]);

  if (isSignedIn) return <Navigate to="/dashboard" replace />;

  return (
    <div data-whole-page="" className="grid min-h-dvh grid-rows-[11rem_1fr] bg-sheet lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] lg:grid-rows-1">
      <div className="bg-maroon lg:order-1">
        <Weave cover={APP_COVER} scale={1.5} />
      </div>
      <main className="flex flex-col px-6 pt-10 pb-12 sm:items-center lg:justify-center lg:p-16">
        <div className="w-full max-w-md">
          <div className="flex items-center gap-5">
            <Logo size={64} />
            <SchoolLogo className="h-16" />
          </div>
          <h1 className="mt-6 text-4xl leading-tight font-bold tracking-tight text-balance sm:text-5xl">{FULL_NAME}</h1>
          <p className="mt-3 text-lg text-ink-soft">{TAGLINE}</p>

          <div role="alert" className="mt-8 empty:hidden">
            {error && (
              <div className="rounded-2xl bg-bad-tint px-5 py-4">
                <p className="font-bold text-bad">{error.title}</p>
                <p className="mt-1">{error.text}</p>
              </div>
            )}
          </div>

          <div className="mt-8">
            {/* The Google Sign-In button renders here */}
            <div id="googleSignInDiv" className="min-h-11" />
            <p className="mt-4 text-ink-soft">Use your MSU-IIT account. New teachers need approval.</p>
            <p role="status" className="mt-2 min-h-6 font-semibold">{isSigningIn ? "Signing in…" : ""}</p>
            <p className="mt-8 text-sm text-ink-soft">{STUDENT_NOTE}</p>
          </div>
        </div>
      </main>
    </div>
  );
}
