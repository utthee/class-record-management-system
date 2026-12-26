import { Copy, EllipsisVertical, Pencil, UsersRound } from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import { IconButton } from "../../components/ui/Button";
import Menu from "../../components/ui/Menu";
import { ErrorState, Skeleton } from "../../components/ui/States";
import Weave from "../../components/ui/Weave";
import { classFromParams, classUrl, termLabel } from "../../lib/classes";
import { cn } from "../../lib/cn";
import { PLAIN_COVER } from "../../lib/covers";
import { useApi } from "../../lib/useApi";
import DuplicateDialog from "./DuplicateDialog";

const TABS = ["Overview", "Classwork", "People", "Grades", "Outcomes"];

export default function ClassLayout() {
  const section = classFromParams(useParams());
  const key = classUrl(section, "");
  const { data: details, error, isLoading, reload } = useApi(key, () => api.get("/api/section/details", section));
  const { classes } = useSession();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const [isDuplicating, setIsDuplicating] = useState(false);
  // Scores need the room, so the banner is smaller there
  const isGrades = pathname.endsWith("/grades");
  const listed = classes.data?.find((item) => classUrl(item, "") === key);

  useEffect(() => {
    if (details) document.title = `${details.subject_name} | Class Record System`;
  }, [details]);

  if (error) return <ErrorState message={error.message} onRetry={reload} />;

  const cover = listed?.cover ?? PLAIN_COVER;
  return (
    <div style={{ "--cover": cover.base }}>
      <div className="p-3 sm:p-4">
        <header className={cn("relative flex flex-col justify-end overflow-hidden rounded-3xl bg-(--cover) text-white", !isGrades && "sm:min-h-56")}>
          {/* A strip along the top on phones, a wide panel on the right on larger screens */}
          <div className={cn("absolute inset-x-0 top-0 sm:inset-y-0 sm:left-auto sm:h-auto sm:w-72 lg:w-96", isGrades ? "h-3" : "h-14")}>
            <Weave cover={cover} />
          </div>
          <Menu
            trigger={<IconButton icon={EllipsisVertical} label="Class options" className={cn("absolute z-10 bg-sheet text-ink sm:top-4 sm:right-4", isGrades ? "top-5 right-3" : "top-1.5 right-1.5")} />}
            items={[
              { label: "Edit class", icon: Pencil, onSelect: () => navigate(classUrl(section, "edit")) },
              { label: "Duplicate class", icon: Copy, onSelect: () => setIsDuplicating(true) },
            ]}
          />
          <div className={cn("relative px-5 pb-5 sm:max-w-[calc(100%-18rem)] sm:px-8 lg:max-w-[calc(100%-24rem)]", isGrades ? "pt-7 pr-16 sm:py-6" : "pt-20 sm:py-8")}>
            {isLoading ? (
              <div className="h-10 w-72 max-w-full animate-pulse rounded-xl bg-white/25" />
            ) : (
              <h1 className={cn("leading-tight font-bold tracking-tight text-balance", isGrades ? "text-2xl sm:text-3xl" : "text-3xl sm:text-4xl")}>{details.subject_name}</h1>
            )}
            <p className={cn(isGrades ? "mt-1" : "mt-2 text-lg")}>{section.subject_code}, section {section.section_code}</p>
            <p className={cn("mt-1 flex-wrap items-center gap-x-5", isGrades ? "hidden sm:flex" : "flex")}>
              {termLabel(section)}
              {listed && (
                <span className="flex items-center gap-2">
                  <UsersRound size={18} aria-hidden="true" />
                  {listed.student_count} {listed.student_count === 1 ? "student" : "students"}
                </span>
              )}
            </p>
          </div>
        </header>
      </div>

      <nav aria-label="Class pages" className="sticky top-16 z-20 border-b border-line bg-sheet px-1 sm:px-6 lg:top-0">
        <ul className="flex">
          {TABS.map((tab) => (
            <li key={tab} className="flex-auto sm:flex-none">
              <NavLink
                to={classUrl(section, tab.toLowerCase())}
                className={({ isActive }) =>
                  cn(
                    "relative flex h-14 items-center justify-center rounded-t-xl px-1 text-sm font-semibold hover:bg-ground focus-visible:-outline-offset-3 sm:px-6 sm:text-lg",
                    isActive ? "text-(--cover) after:absolute after:inset-x-1 after:bottom-0 after:h-1 after:rounded-t-full after:bg-(--cover) sm:after:inset-x-5" : "text-ink-soft",
                  )
                }
              >
                {tab}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      {isLoading ? <div className="p-6 sm:p-10"><Skeleton className="h-80" /></div> : <Outlet context={{ section, details }} />}
      {isDuplicating && <DuplicateDialog item={section} onClose={() => setIsDuplicating(false)} />}
    </div>
  );
}
