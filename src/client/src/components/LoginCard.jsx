import { useEffect, useState } from "react";
import styles from "./LoginCard.module.css";
import IITLogo from "../assets/IITLogo.png";
import BackgroundForLogin from "../assets/Background-Login.png";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const CONNECTION_ERROR = {
  title: "Could not reach the server",
  text: "Check your connection, then refresh this page.",
};

export default function LoginCard() {
  const navigate = useNavigate();
  const { login } = useAuth();
  const [error, setError] = useState(null);
  const [isSigningIn, setIsSigningIn] = useState(false);

  useEffect(() => {
    /* global google */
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

      google.accounts.id.renderButton(
        document.getElementById("googleSignInDiv"),
        {
          theme: "outline",
          size: "large",
          text: "continue_with", // shows "Continue with Google"
          shape: "pill",
        }
      );
    };

    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.onload = () => initializeGoogleSignIn().catch(() => setError(CONNECTION_ERROR));
    script.onerror = () => setError({
      title: "Google sign-in could not load",
      text: "Check your internet connection, then refresh this page.",
    });
    document.body.appendChild(script);
  }, []);

  // Handle Google login response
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
      if (data.user) {
        login(data.user); // ← Store globally
      }

      if (res.ok) {
        localStorage.setItem("user", JSON.stringify(data.user)); // optional
        navigate("/dashboard");
      } else {
        setError(
          res.status === 403
            ? { title: data.error, text: "Try a different account, or ask the administrator to add your email." }
            : { title: "Sign-in failed", text: "Please try again. If it keeps happening, contact the administrator." }
        );
      }
    } catch (error) {
      console.error("❌ Error during login:", error);
      setError(CONNECTION_ERROR);
    } finally {
      setIsSigningIn(false);
    }
  };

  return (
    <main className={styles.page}>
      <div className={styles.card}>
        <div className={styles.content}>
          <img src={IITLogo} alt="MSU-IIT" className={styles.logo} />
          <div>
            <h1 className={styles.title}>Class Record System</h1>
            <p className={styles.subtitle}>Sign in with your approved MSU-IIT account.</p>
          </div>

          <div role="alert">
            {error && (
              <div className={styles.error}>
                <strong>{error.title}</strong>
                <p>{error.text}</p>
              </div>
            )}
          </div>

          {/* The Google Sign-In button renders here */}
          <div id="googleSignInDiv" className={styles.googleButton}></div>
          <p role="status" className={styles.status}>{isSigningIn ? "Signing in…" : ""}</p>
        </div>
        <img src={BackgroundForLogin} alt="" className={styles.photo} />
      </div>
    </main>
  );
}
