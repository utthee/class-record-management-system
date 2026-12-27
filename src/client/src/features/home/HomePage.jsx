import { BookOpen, EllipsisVertical, LayoutGrid, List, Plus, Trash2, UsersRound } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useSession } from "../../app/sessionContext";
import { isAdmin } from "../../app/user";
import Button, { IconButton } from "../../components/ui/Button";
import Menu from "../../components/ui/Menu";
import Notice from "../../components/ui/Notice";
import Select from "../../components/ui/Select";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import SchoolLogo from "../../components/ui/SchoolLogo";
import Weave from "../../components/ui/Weave";
import { FULL_NAME, pageTitle } from "../../lib/app.js";
import { classUrl, groupClassesByTerm, termLabel } from "../../lib/classes";
import { cn } from "../../lib/cn";
import { SCALE_LABELS } from "../../lib/gradingScale";
import { AdminYearReminder } from "../admin/settings/SchoolYearNotice";
import SetupNotice from "../classes/SetupNotice";
import { useClassMenu } from "../classes/useClassMenu";

const students = (count) => `${count} ${count === 1 ? "student" : "students"}`;

const label = "rounded-full bg-warn-tint px-3 py-1 text-sm font-semibold whitespace-nowrap text-warn";

/** What needs attention, or is special, in a class. */
const Labels = ({ item }) => (
  <>
    {item.needs_setup && <span className={label}>Needs setup</span>}
    {item.high_score_count > 0 && <span className={label}>Check scores</span>}
    {item.has_custom_scale && <span className="rounded-full bg-maroon-tint px-3 py-1 text-sm font-semibold whitespace-nowrap text-maroon-deep">{SCALE_LABELS.custom}</span>}
  </>
);

function ClassMenu({ item, className, itemsFor }) {
  return (
    <Menu
      trigger={<IconButton icon={EllipsisVertical} label={`Options for ${item.course_name}`} className={className} />}
      items={itemsFor(item)}
    />
  );
}

function ClassCard({ item, itemsFor }) {
  return (
    <article className="group relative flex flex-col overflow-hidden rounded-3xl border border-line bg-sheet transition-colors focus-within:border-line-strong hover:border-line-strong">
      <div className="flex h-32 text-white" style={{ background: item.cover.base }}>
        <p className="min-w-0 flex-1 self-end px-5 pb-4 leading-tight">
          <span className="block truncate text-2xl font-bold tracking-tight">{item.course_code}</span>
          <span className="block truncate text-lg">Section {item.section_code}</span>
        </p>
        <div className="w-36 shrink-0"><Weave cover={item.cover} /></div>
      </div>
      <div className="flex flex-1 flex-col px-5 pt-4 pb-3">
        <h3 className="text-xl leading-snug font-bold">
          {/* The whole card opens the class */}
          <Link to={classUrl(item)} className="line-clamp-2 outline-none after:absolute after:inset-0 after:rounded-3xl focus-visible:after:outline-3 focus-visible:after:-outline-offset-3 focus-visible:after:outline-focus">
            {item.course_name}
          </Link>
        </h3>
        <div className="mt-auto flex items-center gap-2 pt-4 text-ink-soft">
          <UsersRound size={20} aria-hidden="true" />
          {students(item.student_count)}
          <Labels item={item} />
          <ClassMenu item={item} itemsFor={itemsFor} className="relative z-10 -mr-2 ml-auto text-ink" />
        </div>
      </div>
    </article>
  );
}

function ClassRow({ item, itemsFor }) {
  return (
    <article className="relative flex items-center gap-4 rounded-2xl py-2 pr-1 hover:bg-ground sm:pl-2">
      <span className="size-14 shrink-0 overflow-hidden rounded-2xl">
        <Weave cover={item.cover} scale={0.6} />
      </span>
      <div className="min-w-0 flex-1">
        <h3 className="truncate text-lg font-semibold">
          <Link to={classUrl(item)} className="outline-none after:absolute after:inset-0 after:rounded-2xl focus-visible:after:outline-3 focus-visible:after:outline-focus">
            {item.course_name}
          </Link>
        </h3>
        <p className="truncate text-ink-soft">{item.course_code}, section {item.section_code}</p>
      </div>
      <Labels item={item} />
      <span className="hidden text-ink-soft sm:block">{students(item.student_count)}</span>
      <ClassMenu item={item} itemsFor={itemsFor} className="relative z-10" />
    </article>
  );
}

const VIEWS = [
  { id: "cards", label: "Show as cards", icon: LayoutGrid },
  { id: "list", label: "Show as a list", icon: List },
];

export default function HomePage() {
  const { user, classes } = useSession();
  const navigate = useNavigate();
  const { itemsFor, dialog } = useClassMenu();
  const [chosen, setTerm] = useState("all");
  const [view, setView] = useState("cards");

  useEffect(() => {
    document.title = pageTitle("Home");
  }, []);

  const terms = groupClassesByTerm(classes.data ?? []);
  const term = terms.some(({ key }) => key === chosen) ? chosen : "all"; // the last class of a term may be gone
  const shown = terms.filter(({ key }) => term === "all" || key === term);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-8 lg:px-10 lg:py-10">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-5">
        <p className="flex w-full items-center gap-3 text-lg font-semibold">
          <SchoolLogo className="h-10" />
          {FULL_NAME}
        </p>
        <h1 className="mr-auto text-3xl font-bold tracking-tight sm:text-4xl">Your classes</h1>
        <Button variant="primary" icon={Plus} onClick={() => navigate("/classes/new")}>New class</Button>
      </div>

      {isAdmin(user) && <AdminYearReminder />}
      {classes.isLoading && (
        <div className="mt-10 grid gap-6 sm:grid-cols-2 xl:grid-cols-3"><Skeleton count={6} className="h-64" label="Loading classes" /></div>
      )}
      {classes.error && <ErrorState message={classes.error.message} onRetry={classes.reload} />}
      {classes.data?.length === 0 && (
        <EmptyState
          icon={BookOpen}
          title="Add your first class"
          text="Create a class to start recording scores for your students."
          action={<Button variant="primary" icon={Plus} onClick={() => navigate("/classes/new")}>New class</Button>}
        />
      )}

      {classes.data?.length > 0 && (
        <>
          {classes.data.some((item) => item.needs_setup || item.high_score_count > 0) && (
            <div className="mt-6 space-y-3">
              {classes.data.filter((item) => item.high_score_count > 0).map((item) => (
                <Notice
                  key={classUrl(item)}
                  title="Check scores."
                  action={
                    <Link to={classUrl(item)} aria-label={`Check scores of ${item.course_code} ${item.section_code}`} className="inline-flex min-h-11 items-center rounded-full border border-line-strong bg-sheet px-5 font-semibold text-ink hover:bg-hover">
                      Check scores
                    </Link>
                  }
                >
                  {item.course_code}, section {item.section_code} has {item.high_score_count} {item.high_score_count === 1 ? "score" : "scores"} above the highest score, so results may be wrong.
                </Notice>
              ))}
              {classes.data.filter((item) => item.needs_setup).map((item) => (
                <SetupNotice key={classUrl(item)} item={item} name={`${item.course_code}, section ${item.section_code}`} />
              ))}
            </div>
          )}
          <div className="mt-6 flex items-center gap-3">
            <div className="flex min-w-0 items-center gap-3">
              <label htmlFor="term" className="sr-only sm:not-sr-only">Term</label>
              <Select id="term" value={term} onChange={setTerm} options={[{ value: "all", label: "All terms" }, ...terms.map(({ key }) => key)]} />
            </div>
            <div role="group" aria-label="Layout" className="ml-auto flex rounded-full bg-ground p-1">
              {VIEWS.map(({ id, label, icon }) => (
                <IconButton
                  key={id}
                  icon={icon}
                  label={label}
                  aria-pressed={view === id}
                  onClick={() => setView(id)}
                  className={cn("h-10", view === id && "bg-sheet text-maroon shadow-sm hover:bg-sheet")}
                />
              ))}
            </div>
          </div>

          {shown.map(({ key, classes: items }) => (
            <section key={key} className="mt-10" aria-label={key}>
              <h2 className="mb-4 text-lg font-semibold text-ink-soft">{termLabel(items[0])}</h2>
              <div className={view === "cards" ? "grid gap-6 sm:grid-cols-2 xl:grid-cols-3" : "divide-y divide-line"}>
                {items.map((item) => {
                  const Item = view === "cards" ? ClassCard : ClassRow;
                  return <Item key={classUrl(item)} item={item} itemsFor={itemsFor} />;
                })}
              </div>
            </section>
          ))}
        </>
      )}
      {classes.data && (
        <Link to="/classes/deleted" className="mt-12 -ml-3 inline-flex min-h-11 items-center gap-2 rounded-xl px-3 font-semibold text-ink-soft hover:bg-hover hover:text-ink">
          <Trash2 size={20} aria-hidden="true" />
          Deleted classes
        </Link>
      )}
      {dialog}
    </div>
  );
}
