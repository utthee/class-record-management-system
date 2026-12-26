import { useState, useEffect } from "react";
import { Outlet, useLocation, useNavigate } from "react-router-dom";
import AppShell from "./components/layout/AppShell";
import ClassesProvider from "./context/ClassesProvider";
import { checkAuth } from "./utils/auth";
import "./App.css";
import 'react-datasheet-grid/dist/style.css'

function App() {
  const [authenticated, setAuthenticated] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  
  useEffect(() => {
    const verify = async () => {
      const data = await checkAuth();
      setAuthenticated(data.authenticated);

      if (!data.authenticated && location.pathname !== "/login") {
        navigate("/login", { replace: true });
      }

      if (data.authenticated && location.pathname === "/login") {
        navigate("/dashboard", { replace: true });
      }
    };
    verify();
  }, [location.pathname, navigate]);

  if (location.pathname === "/login") return <Outlet />;

  // Wait for the login check, so pages do not request data without a login
  if (!authenticated) return <p className="app-loading" role="status">Loading…</p>;

  return (
    <ClassesProvider>
      <AppShell>
        <Outlet />
      </AppShell>
    </ClassesProvider>
  );
}

export default App;
