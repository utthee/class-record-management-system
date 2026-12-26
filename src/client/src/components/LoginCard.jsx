import { useEffect } from "react";
import "../App.css";
import IITLogo from "../assets/IITLogo.png";
import BackgroundForLogin from "../assets/Background-Login.png";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function LoginCard() {
  const navigate = useNavigate();
  const { login } = useAuth();

  useEffect(() => {
    /* global google */
    const initializeGoogleSignIn = async () => {
      const res = await fetch("/api/auth/client_id");
      const { client_id } = await res.json();
      if (!client_id) {
        alert("Google sign-in is not set up. Add CLIENT_ID to the .env file.");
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
    script.onload = initializeGoogleSignIn;
    document.body.appendChild(script);
  }, []);

  // Handle Google login response
  const handleCredentialResponse = async (response) => {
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
        alert(data.error || "Login failed. Only MSU-IIT accounts are allowed.");
      }
    } catch (error) {
      console.error("❌ Error during login:", error);
      alert("An unexpected error occurred. Please try again.");
    }
  };

  return (
    <div className="login-page-body">
      <div className="login-container">
        <div className="login-card">
          <div className="login-left">
            <div className="app-name">
              MY.IIT CLASS RECORD SYSTEM
            </div>
            <div className="welcome-header">
              <div className="logo-placeholder">
                <img src={IITLogo} alt="IIT Logo" />
              </div>
              <div className="welcome-text">
                <h1 className="welcome-title">Welcome!</h1>
                <p className="welcome-subtitle">
                  Sign in using your MSU-IIT account
                </p>
              </div>
            </div>

            {/* 🔐 Google Sign-In Button renders here */}
            <div id="googleSignInDiv" className="mt-4"></div>
          </div>

          <div className="login-right">
            <div className="image-placeholder">
              <img src={BackgroundForLogin} alt="Background-for-login" />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
