import { ArrowLeft } from "lucide-react";
import { Link } from "react-router-dom";

export default function BackLink({ to, children }) {
  return (
    <Link to={to} className="-ml-2 inline-flex min-h-11 items-center gap-2 rounded-xl px-2 font-semibold text-maroon hover:bg-hover">
      <ArrowLeft size={20} aria-hidden="true" />
      {children}
    </Link>
  );
}
