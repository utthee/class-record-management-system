import { CircleAlert, MapPinOff } from "lucide-react";
import { useEffect } from "react";
import { Link, useRouteError } from "react-router-dom";
import Button from "../components/ui/Button";
import { EmptyState } from "../components/ui/States";
import { pageTitle } from "../lib/app.js";

export function NotFoundPage() {
  useEffect(() => {
    document.title = pageTitle("Page not found");
  }, []);
  return (
    <EmptyState
      as="h1"
      icon={MapPinOff}
      title="Page not found"
      text="The address may be mistyped, or the class may have been renamed."
      action={<Link to="/dashboard" className="inline-flex min-h-11 items-center rounded-full bg-maroon px-5 font-semibold text-white hover:bg-maroon-deep">Go to Home</Link>}
    />
  );
}

/** Shown instead of a blank screen if the interface itself fails. */
export function CrashPage() {
  const error = useRouteError();
  useEffect(() => {
    console.error(error);
  }, [error]);
  return (
    <main className="grid min-h-dvh place-items-center">
      <EmptyState
        as="h1"
        icon={CircleAlert}
        title="Something went wrong"
        text="Reload the page to continue. Scores that showed a check mark are already saved."
        action={<Button variant="primary" onClick={() => window.location.reload()}>Reload</Button>}
      />
    </main>
  );
}
