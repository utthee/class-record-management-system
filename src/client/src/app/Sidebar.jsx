import { ChevronRight, ChevronsUpDown, House, LogOut, ShieldCheck, UserRound } from "lucide-react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import Logo from "../components/ui/Logo";
import Menu from "../components/ui/Menu";
import SchoolLogo from "../components/ui/SchoolLogo";
import { Skeleton } from "../components/ui/States";
import { APP_NAME } from "../lib/app.js";
import { classUrl, groupClassesByTerm } from "../lib/classes";
import { cn } from "../lib/cn";
import { useSession } from "./sessionContext";
import { isAdmin } from "./user";
import { UserAvatar } from "./UserAvatar";

const linkStyle = (isActive) =>
  cn(
    "flex min-h-11 items-center gap-3 rounded-xl px-3 font-medium focus-visible:-outline-offset-2",
    isActive ? "bg-maroon-tint font-semibold text-maroon-deep" : "hover:bg-hover",
  );

function ClassLink({ item, onNavigate }) {
  const { pathname } = useLocation();
  const to = classUrl(item);
  const isActive = pathname.startsWith(to.slice(0, -"grades".length));
  const { base, thread } = item.cover;
  return (
    <Link
      to={to}
      onClick={onNavigate}
      aria-current={isActive ? "page" : undefined}
      title={`${item.course_name} (${item.course_code} ${item.section_code})`}
      className={cn(linkStyle(isActive), "py-1.5")}
    >
      <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true" className="shrink-0">
        <rect width="24" height="24" rx="7" fill={base} />
        <path d="M12 6L18 12L12 18L6 12Z" fill={thread} />
      </svg>
      <span className="min-w-0">
        <span className="block truncate leading-tight">{item.course_name}</span>
        <span className="block truncate text-sm font-normal text-ink-soft">{item.course_code} {item.section_code}</span>
      </span>
    </Link>
  );
}

function Classes({ onNavigate }) {
  const { classes } = useSession();
  const { pathname } = useLocation();

  if (classes.isLoading) return <div className="space-y-2 px-3"><Skeleton count={4} className="h-10" label="Loading classes" /></div>;
  if (classes.error) {
    return (
      <div role="alert" className="px-3 text-ink-soft">
        <p>Your classes could not load.</p>
        <button type="button" onClick={classes.reload} className="min-h-11 font-semibold text-maroon underline">Try again</button>
      </div>
    );
  }
  if (classes.data.length === 0) return <p className="px-3 text-ink-soft">No classes yet.</p>;

  const [latest, ...older] = groupClassesByTerm(classes.data);
  return (
    <>
      <h2 className="px-3 pb-1 text-sm font-semibold text-ink-soft">{latest.key}</h2>
      <ul className="space-y-0.5">
        {latest.classes.map((item) => <li key={classUrl(item)}><ClassLink item={item} onNavigate={onNavigate} /></li>)}
      </ul>
      {older.map((term) => (
        <details key={term.key} className="group mt-1" open={term.classes.some((item) => pathname.startsWith(classUrl(item, "")))}>
          <summary className="flex min-h-11 list-none items-center gap-2 rounded-xl px-3 text-sm font-semibold text-ink-soft hover:bg-hover focus-visible:-outline-offset-2 [&::-webkit-details-marker]:hidden">
            <ChevronRight size={16} aria-hidden="true" className="transition-transform group-open:rotate-90" />
            {term.key}
          </summary>
          <ul className="space-y-0.5">
            {term.classes.map((item) => <li key={classUrl(item)}><ClassLink item={item} onNavigate={onNavigate} /></li>)}
          </ul>
        </details>
      ))}
    </>
  );
}

export function AccountMenu({ children, side }) {
  const { user, signOut } = useSession();
  const navigate = useNavigate();
  return (
    <Menu
      side={side}
      trigger={children}
      header={
        <div className="mb-1 border-b border-line px-3 pt-1 pb-3">
          <p className="font-semibold">{user.name}</p>
          <p className="text-sm break-all text-ink-soft">{user.email}</p>
        </div>
      }
      items={[
        { label: "Profile", icon: UserRound, onSelect: () => navigate("/profile") },
        { label: "Sign out", icon: LogOut, onSelect: signOut },
      ]}
    />
  );
}

export default function Sidebar({ onNavigate }) {
  const { user } = useSession();
  return (
    <div className="flex h-full flex-col">
      <Link to="/dashboard" onClick={onNavigate} className="mx-3 mt-4 mb-3 flex min-h-11 items-center gap-3 rounded-xl px-2 text-lg font-bold tracking-tight">
        <span className="flex items-center gap-2.5">
          <Logo />
          <SchoolLogo className="h-9" />
        </span>
        {APP_NAME}
      </Link>
      <nav aria-label="Main" className="flex min-h-0 flex-1 flex-col px-3">
        <NavLink to="/dashboard" onClick={onNavigate} className={({ isActive }) => linkStyle(isActive)}>
          <House size={22} aria-hidden="true" className="mx-px" />
          Home
        </NavLink>
        {isAdmin(user) && (
          <NavLink to="/admin" onClick={onNavigate} className={({ isActive }) => cn(linkStyle(isActive), "mt-1")}>
            <ShieldCheck size={22} aria-hidden="true" className="mx-px" />
            Admin
          </NavLink>
        )}
        <div className="mt-4 min-h-0 flex-1 overflow-y-auto pb-4">
          <Classes onNavigate={onNavigate} />
        </div>
      </nav>
      <div className="border-t border-line p-3">
        <AccountMenu side="top">
          <button type="button" className="flex min-h-14 w-full items-center gap-3 rounded-xl px-2 text-left hover:bg-hover">
            <UserAvatar />
            <span className="min-w-0 flex-1">
              <span className="block truncate font-semibold">{user.name}</span>
              <span className="block truncate text-sm text-ink-soft">{isAdmin(user) ? "Admin" : "Teacher"}</span>
            </span>
            <ChevronsUpDown size={18} aria-hidden="true" className="text-ink-soft" />
          </button>
        </AccountMenu>
      </div>
    </div>
  );
}
