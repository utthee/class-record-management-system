import { Hourglass } from "lucide-react";
import { useEffect, useState } from "react";
import { Toaster } from "sonner";
import Button from "../components/ui/Button";
import Logo from "../components/ui/Logo";
import { APP_NAME, pageTitle } from "../lib/app.js";

/** All that someone sees until an admin approves the account. */
export default function WaitingPage({ user, onCheck, onSignOut }) {
  const [isChecking, setIsChecking] = useState(false);
  const [hasChecked, setHasChecked] = useState(false);

  useEffect(() => {
    document.title = pageTitle("Waiting for approval");
  }, []);

  const checkAgain = async () => {
    setIsChecking(true);
    await onCheck();
    setIsChecking(false);
    setHasChecked(true);
  };

  return (
    <main data-whole-page="" className="grid min-h-dvh place-items-center bg-sheet px-6 py-12">
      <div className="w-full max-w-md">
        <Logo size={56} />
        <h1 className="mt-8 flex items-center gap-3 text-3xl font-bold tracking-tight">
          <Hourglass size={30} aria-hidden="true" className="shrink-0 text-warn" />
          Waiting for approval
        </h1>
        <p className="mt-3 text-lg text-ink-soft">
          An administrator needs to approve <span className="font-semibold break-all text-ink">{user.email}</span> before you
          can use {APP_NAME}.
        </p>
        <div className="mt-8 flex flex-wrap gap-3">
          <Button variant="primary" onClick={checkAgain} disabled={isChecking}>{isChecking ? "Checking…" : "Check again"}</Button>
          <Button onClick={onSignOut}>Sign out</Button>
        </div>
        <p role="status" className="mt-4 min-h-6 text-ink-soft">{hasChecked && !isChecking ? "Not approved yet." : ""}</p>
      </div>
      <Toaster position="bottom-center" toastOptions={{ className: "font-sans! text-base! rounded-2xl!" }} />
    </main>
  );
}
