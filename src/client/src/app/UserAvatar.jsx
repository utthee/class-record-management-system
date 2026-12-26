import { useState } from "react";
import Avatar from "../components/ui/Avatar";
import { cn } from "../lib/cn";
import { useSession } from "./sessionContext";

/** The teacher's Google photo, or initials if there is none. */
export function UserAvatar({ className = "size-10 text-sm" }) {
  const { user } = useSession();
  const [hasFailed, setHasFailed] = useState(false);
  if (user.picture && !hasFailed) {
    return (
      <img
        src={user.picture}
        alt=""
        referrerPolicy="no-referrer"
        onError={() => setHasFailed(true)}
        className={cn("shrink-0 rounded-full object-cover", className)}
      />
    );
  }
  const names = user.name.split(" ");
  return <Avatar firstName={names[0]} lastName={names.length > 1 ? names.at(-1) : ""} className={className} />;
}
