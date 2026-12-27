import { EllipsisVertical, UsersRound } from "lucide-react";
import { useEffect, useRef } from "react";
import { NavLink, Outlet, useLocation, useNavigate, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { NotFoundPage } from "../../app/ErrorPages";
import { useSession } from "../../app/sessionContext";
import { IconButton } from "../../components/ui/Button";
import Menu from "../../components/ui/Menu";
import { ErrorState, Skeleton } from "../../components/ui/States";
import Weave from "../../components/ui/Weave";
import { classApi, classUrl, readId, termLabel } from "../../lib/classes";
import { cn } from "../../lib/cn";
import { PLAIN_COVER } from "../../lib/covers";
import { useApi } from "../../lib/useApi";
import { useClassMenu } from "./useClassMenu";

const TABS = ["Overview", "Classwork", "People", "Attendance", "Grades", "Outcomes"];

export default function ClassLayout() {
  const id = readId(useParams().classId);
  const { data: details, error, isLoading, reload } = useApi(`class/${id}`, () => (id === null ? null : api.get(classApi({ id }))));
  const { classes } = useSession();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { itemsFor, dialog } = useClassMenu({ onDeleted: () => navigate("/dashboard", { replace: true }) });
  // Scores and attendance need the room, so the banner is smaller there
  const isSmall = /\/(grades|attendance)$/.test(pathname);
  const listed = classes.data?.find((item) => item.id === id);
  const classInfo = details ?? listed;

  useEffect(() => {
    if (details) document.title = `${details.course_name} | Class Record System`;
  }, [details]);

  // On phones not every tab fits, so the open one is moved into view
  const tabsRef = useRef(null);
  useEffect(() => {
    const tab = tabsRef.current?.querySelector("[aria-current=page]");
    if (tab) tabsRef.current.scrollLeft = tab.offsetLeft - (tabsRef.current.clientWidth - tab.offsetWidth) / 2;
  }, [pathname, isLoading]);

  if (id === null) return <NotFoundPage />;
  if (error) return <ErrorState as="h1" message={error.message} onRetry={reload} />;

  const cover = listed?.cover ?? PLAIN_COVER;
  return (
    <div style={{ "--cover": cover.base }}>
      <div className="p-3 sm:p-4">
        <header className={cn("relative flex flex-col justify-end overflow-hidden rounded-3xl bg-(--cover) text-white", !isSmall && "sm:min-h-56")}>
          {/* A strip along the top on phones, a wide panel on the right on larger screens */}
          <div className={cn("absolute inset-x-0 top-0 sm:inset-y-0 sm:left-auto sm:h-auto sm:w-72 lg:w-96", isSmall ? "h-3" : "h-14")}>
            <Weave cover={cover} />
          </div>
          {classInfo && <Menu
            trigger={<IconButton icon={EllipsisVertical} label="Class options" className={cn("absolute z-10 bg-sheet text-ink sm:top-4 sm:right-4", isSmall ? "top-5 right-3" : "top-1.5 right-1.5")} />}
            items={itemsFor(classInfo)}
          />}
          <div className={cn("relative px-5 pb-5 sm:max-w-[calc(100%-18rem)] sm:px-8 lg:max-w-[calc(100%-24rem)]", isSmall ? "pt-7 pr-16 sm:py-6" : "pt-20 sm:py-8")}>
            {isLoading ? (
              <div className="h-10 w-72 max-w-full animate-pulse rounded-xl bg-white/25" />
            ) : (
              <h1 className={cn("leading-tight font-bold tracking-tight text-balance", isSmall ? "text-2xl sm:text-3xl" : "text-3xl sm:text-4xl")}>{details.course_name}</h1>
            )}
            <p className={cn(isSmall ? "mt-1" : "mt-2 text-lg")}>{classInfo ? `${classInfo.course_code}, section ${classInfo.section_code}` : "\u00a0"}</p>
            <p className={cn("mt-1 flex-wrap items-center gap-x-5", isSmall ? "hidden sm:flex" : "flex")}>
              {classInfo && termLabel(classInfo)}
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
        <ul ref={tabsRef} className="relative flex overflow-x-auto [scrollbar-width:none]">
          {TABS.map((tab) => (
            <li key={tab} className="flex-auto sm:flex-none">
              <NavLink
                to={classUrl({ id }, tab.toLowerCase())}
                className={({ isActive }) =>
                  cn(
                    "relative flex h-14 items-center justify-center rounded-t-xl px-2.5 text-sm font-semibold hover:bg-ground focus-visible:-outline-offset-3 sm:px-4 sm:text-lg lg:px-6",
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

      {isLoading ? <div className="p-6 sm:p-10"><Skeleton className="h-80" /></div> : <Outlet context={{ classInfo, details, reloadDetails: reload }} />}
      {dialog}
    </div>
  );
}
