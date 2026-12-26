import { useState } from "react";
import { network } from "./mockApi";

export default function PreviewBar() {
  const [isOffline, setIsOffline] = useState(false);
  return (
    <div className="fixed right-3 bottom-3 z-40 flex items-center gap-x-4 rounded-full bg-ink px-4 py-1 text-sm text-white shadow-xl">
      <span>Sample data</span>
      <label className="flex min-h-8 cursor-pointer items-center gap-2 font-semibold">
        <input
          type="checkbox"
          checked={isOffline}
          onChange={(e) => {
            network.isOffline = e.target.checked;
            setIsOffline(e.target.checked);
          }}
          className="size-4 accent-white"
        />
        Make saving fail
      </label>
    </div>
  );
}
