import { useEffect, useRef } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { NotFoundPage } from "../../app/ErrorPages";
import { useSession } from "../../app/sessionContext";
import { isAdmin } from "../../app/user";
import TabPage from "../../components/ui/TabPage";
import { cn } from "../../lib/cn";

const TABS = [
  { to: "/admin/teachers", label: "Teachers" },
  { to: "/admin/students", label: "Students" },
  { to: "/admin/courses", label: "Courses" },
  { to: "/admin/programs", label: "Programs" },
  { to: "/admin/settings", label: "Settings" },
  { to: "/admin/log", label: "Change log" },
];

/** Flask checks the role of every request. This only keeps the pages out of the way. */
export default function AdminLayout() {
  const { user } = useSession();
  const canSee = isAdmin(user);
  const { pathname } = useLocation();
  const tabs = useRef(null);

  useEffect(() => {
    if (canSee) document.title = "Admin | Class Record System";
  }, [canSee]);

  // On a phone, the tabs are wider than the screen
  useEffect(() => {
    tabs.current?.querySelector("[aria-current=page]")?.scrollIntoView({ block: "nearest", inline: "center" });
  }, [pathname]);

  if (!canSee) return <NotFoundPage />;
  return (
    <div style={{ "--cover": "var(--color-maroon)" }}>
      <h1 className="px-5 pt-8 pb-3 text-3xl font-bold tracking-tight sm:px-10 lg:px-12 sm:pt-10 sm:text-4xl">Admin</h1>
      <nav ref={tabs} aria-label="Admin pages" className="sticky top-16 z-20 overflow-x-auto border-b border-line bg-sheet px-1 sm:px-5 lg:top-0 lg:px-7">
        <ul className="flex">
          {TABS.map(({ to, label }) => (
            <li key={to} className="flex-1 sm:flex-none">
              <NavLink
                to={to}
                className={({ isActive }) =>
                  cn(
                    "relative flex h-14 items-center justify-center rounded-t-xl px-3 text-center text-sm leading-tight font-semibold whitespace-nowrap hover:bg-ground focus-visible:-outline-offset-3 sm:px-5 sm:text-lg",
                    isActive ? "text-maroon after:absolute after:inset-x-1 after:bottom-0 after:h-1 after:rounded-t-full after:bg-maroon sm:after:inset-x-5" : "text-ink-soft",
                  )
                }
              >
                {label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      {/* Students has a top row with buttons, which stays at the edges */}
      <TabPage isWide={pathname === "/admin/students"}><Outlet /></TabPage>
    </div>
  );
}
