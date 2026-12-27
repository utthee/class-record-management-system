import { EllipsisVertical, UsersRound } from "lucide-react";
import { useEffect, useRef } from "react";
import { NavLink, Outlet, useLocation, useNavigate, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { NotFoundPage } from "../../app/ErrorPages";
import { useSession } from "../../app/sessionContext";
import { IconButton } from "../../components/ui/Button";
import Menu from "../../components/ui/Menu";
import { ErrorState, Skeleton } from "../../components/ui/States";
import TabPage from "../../components/ui/TabPage";
import Weave from "../../components/ui/Weave";
import { pageTitle } from "../../lib/app.js";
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
  const listed = classes.data?.find((item) => item.id === id);
  const classInfo = details ?? listed;

  useEffect(() => {
    if (details) document.title = pageTitle(details.course_name);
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
        <header className="relative flex flex-col justify-end overflow-hidden rounded-3xl bg-(--cover) text-white">
          {/* A strip along the top on phones, a wide panel on the right on larger screens */}
          <div className="absolute inset-x-0 top-0 h-3 sm:inset-y-0 sm:left-auto sm:h-auto sm:w-72 lg:w-96">
            <Weave cover={cover} />
          </div>
          {classInfo && <Menu
            trigger={<IconButton icon={EllipsisVertical} label="Class options" className="absolute top-5 right-3 z-10 bg-sheet text-ink sm:top-4 sm:right-4" />}
            items={itemsFor(classInfo)}
          />}
          <div className="relative px-5 pt-7 pr-16 pb-5 sm:max-w-[calc(100%-18rem)] sm:px-8 sm:py-6 lg:max-w-[calc(100%-24rem)]">
            {isLoading ? (
              <div className="h-[1.25em] w-72 max-w-full animate-pulse rounded-xl bg-white/25 text-2xl sm:text-3xl" />
            ) : (
              <h1 className="text-2xl leading-tight font-bold tracking-tight text-balance sm:text-3xl">{details.course_name}</h1>
            )}
            <p className="mt-1">{classInfo ? `${classInfo.course_code}, section ${classInfo.section_code}` : "\u00a0"}</p>
            <p className="mt-1 hidden min-h-6 flex-wrap items-center gap-x-5 sm:flex">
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

      {isLoading ? <TabPage><Skeleton className="h-80" /></TabPage> : <Outlet context={{ classInfo, details, reloadDetails: reload }} />}
      {dialog}
    </div>
  );
}
