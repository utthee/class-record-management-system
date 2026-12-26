import { useCallback, useEffect, useRef, useState } from "react";
import { useBlocker } from "react-router-dom";
import Button from "../components/ui/Button";
import Dialog from "../components/ui/Dialog";
import { useSession } from "./sessionContext";
import { SIGNING_OUT } from "./user";

/**
 * Warns before leaving a page with unsaved changes: links, the back button, signing out,
 * and closing or refreshing the tab. Returns the warning, and `allow` to call after saving.
 */
export function useLeaveGuard(isDirty) {
  const { signOut } = useSession();
  const [isSigningOut, setIsSigningOut] = useState(false);
  const isAllowed = useRef(false);
  const isUnsafe = useRef(isDirty);

  useEffect(() => {
    isUnsafe.current = isDirty;
  }, [isDirty]);

  const allow = useCallback(() => {
    isAllowed.current = true;
  }, []);
  const mustWarn = useCallback(() => isUnsafe.current && !isAllowed.current, []);
  const blocker = useBlocker(({ currentLocation, nextLocation }) => currentLocation.pathname !== nextLocation.pathname && mustWarn());

  useEffect(() => {
    const onClose = (e) => mustWarn() && e.preventDefault();
    const onSignOut = (e) => {
      if (!mustWarn()) return;
      e.preventDefault();
      setIsSigningOut(true);
    };
    window.addEventListener("beforeunload", onClose);
    window.addEventListener(SIGNING_OUT, onSignOut);
    return () => {
      window.removeEventListener("beforeunload", onClose);
      window.removeEventListener(SIGNING_OUT, onSignOut);
    };
  }, [mustWarn]);

  const stay = () => {
    setIsSigningOut(false);
    if (blocker.state === "blocked") blocker.reset();
  };
  const leave = async () => {
    if (blocker.state === "blocked") return blocker.proceed();
    setIsSigningOut(false);
    allow();
    await signOut();
    isAllowed.current = false; // still here if signing out failed
  };

  const dialog = (
    <Dialog
      open={blocker.state === "blocked" || isSigningOut}
      onClose={stay}
      title="Leave without saving?"
      description="What you typed on this page will be lost."
      footer={
        <>
          <Button onClick={leave}>Leave page</Button>
          <Button variant="primary" onClick={stay}>Stay here</Button>
        </>
      }
    />
  );
  return { dialog, allow };
}
