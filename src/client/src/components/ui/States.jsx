import { CloudOff } from "lucide-react";
import { cn } from "../../lib/cn";
import Button from "./Button";

export function EmptyState({ icon: Icon, title, text, action, className, as: Heading = "h2" }) {
  return (
    <div className={cn("flex flex-col items-center px-6 py-16 text-center", className)}>
      <span className="grid size-16 place-items-center rounded-2xl bg-hover text-ink-soft">
        <Icon size={30} aria-hidden="true" />
      </span>
      <Heading className="mt-5 text-xl font-bold">{title}</Heading>
      <p className="mt-1 max-w-sm text-ink-soft">{text}</p>
      {action && <div className="mt-6">{action}</div>}
    </div>
  );
}

/** With as="h1" if it is all that a page shows. */
export function ErrorState({ message, onRetry, as }) {
  return (
    <div role="alert">
      <EmptyState
        as={as}
        icon={CloudOff}
        title="This page could not load"
        text={message}
        action={<Button variant="primary" onClick={onRetry}>Try again</Button>}
      />
    </div>
  );
}

/** Gray blocks in the shape of the content that is loading. */
export function Skeleton({ className, count = 1, label = "Loading" }) {
  return (
    <>
      <span role="status" className="sr-only">{label}</span>
      {Array.from({ length: count }, (_, index) => (
        <div key={index} aria-hidden="true" className={cn("animate-pulse rounded-2xl bg-hover", className)} />
      ))}
    </>
  );
}
