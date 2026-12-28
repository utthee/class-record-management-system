import { useEffect, useSyncExternalStore } from "react";
import { useBlocker } from "react-router-dom";
import Button from "../../components/ui/Button";
import Dialog from "../../components/ui/Dialog";
import UnsavedList from "./UnsavedList";

/** Warns before leaving while a score or an attendance mark is being typed, waiting, failed or invalid. */
export default function LeaveGuard({ book, nameOf, what = "scores" }) {
  const summary = useSyncExternalStore(book.subscribe, book.getSummary);
  const hasProblems = summary.failed > 0 || summary.invalid > 0;
  const isUnsafe = () => {
    const { saving, failed, invalid, typing } = book.getSummary();
    return saving + failed + invalid > 0 || typing;
  };

  const blocker = useBlocker(({ currentLocation, nextLocation }) => currentLocation.pathname !== nextLocation.pathname && isUnsafe());
  const isBlocked = blocker.state === "blocked";
  const isSafe = summary.saving === 0 && !hasProblems && !summary.typing;

  // If everything was just waiting to be saved, continue as soon as it is
  useEffect(() => {
    if (isBlocked && isSafe) blocker.proceed();
  }, [isBlocked, isSafe, blocker]);

  useEffect(() => {
    const warn = (e) => {
      const { saving, failed, invalid, typing } = book.getSummary();
      if (saving + failed + invalid > 0 || typing) e.preventDefault();
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [book]);

  return (
    <Dialog
      open={isBlocked && !isSafe}
      onClose={() => blocker.reset()}
      title={hasProblems ? "Leave without saving?" : `Saving your ${what}…`}
      description={hasProblems ? "What is not saved will be lost if you leave now." : "This page will close when they are saved."}
      footer={
        <>
          <Button onClick={() => blocker.proceed()}>Leave anyway</Button>
          <Button variant="primary" onClick={() => blocker.reset()}>Stay here</Button>
        </>
      }
    >
      <UnsavedList items={book.getUnsaved()} nameOf={nameOf} />
    </Dialog>
  );
}
