import { BookOpen, Copy, EllipsisVertical, LayoutGrid, List, Pencil, Plus, UsersRound } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useSession } from "../../app/sessionContext";
import Button, { IconButton } from "../../components/ui/Button";
import Menu from "../../components/ui/Menu";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import Weave from "../../components/ui/Weave";
import { classUrl, groupClassesByTerm, termLabel } from "../../lib/classes";
import { cn } from "../../lib/cn";
import DuplicateDialog from "../classroom/DuplicateDialog";
import SetupNotice from "../classroom/SetupNotice";

const students = (count) => `${count} ${count === 1 ? "student" : "students"}`;

const NeedsSetup = () => <span className="rounded-full bg-warn-tint px-3 py-1 text-sm font-semibold whitespace-nowrap text-warn">Needs setup</span>;

function ClassMenu({ item, className, onEdit, onDuplicate }) {
  return (
    <Menu
      trigger={<IconButton icon={EllipsisVertical} label={`Options for ${item.subject_name}`} className={className} />}
      items={[
        { label: "Edit class", icon: Pencil, onSelect: onEdit },
        { label: "Duplicate class", icon: Copy, onSelect: onDuplicate },
      ]}
    />
  );
}

function ClassCard({ item, ...actions }) {
  return (
    <article className="group relative flex flex-col overflow-hidden rounded-3xl border border-line bg-sheet transition-colors focus-within:border-line-strong hover:border-line-strong">
      <div className="flex h-32 text-white" style={{ background: item.cover.base }}>
        <p className="min-w-0 flex-1 self-end px-5 pb-4 leading-tight">
          <span className="block truncate text-2xl font-bold tracking-tight">{item.subject_code}</span>
          <span className="block truncate text-lg">Section {item.section_code}</span>
        </p>
        <div className="w-36 shrink-0"><Weave cover={item.cover} /></div>
      </div>
      <div className="flex flex-1 flex-col px-5 pt-4 pb-3">
        <h3 className="text-xl leading-snug font-bold">
          {/* The whole card opens the class */}
          <Link to={classUrl(item)} className="line-clamp-2 outline-none after:absolute after:inset-0 after:rounded-3xl focus-visible:after:outline-3 focus-visible:after:-outline-offset-3 focus-visible:after:outline-maroon">
            {item.subject_name}
          </Link>
        </h3>
        <div className="mt-auto flex items-center gap-2 pt-4 text-ink-soft">
          <UsersRound size={20} aria-hidden="true" />
          {students(item.student_count)}
          {item.needs_setup && <NeedsSetup />}
          <ClassMenu item={item} {...actions} className="relative z-10 -mr-2 ml-auto text-ink" />
        </div>
      </div>
    </article>
  );
}

function ClassRow({ item, ...actions }) {
  return (
    <article className="relative flex items-center gap-4 rounded-2xl py-2 pr-1 hover:bg-ground sm:pl-2">
      <span className="size-14 shrink-0 overflow-hidden rounded-2xl">
        <Weave cover={item.cover} scale={0.6} />
      </span>
      <div className="min-w-0 flex-1">
        <h3 className="truncate text-lg font-semibold">
          <Link to={classUrl(item)} className="outline-none after:absolute after:inset-0 after:rounded-2xl focus-visible:after:outline-3 focus-visible:after:outline-maroon">
            {item.subject_name}
          </Link>
        </h3>
        <p className="truncate text-ink-soft">{item.subject_code}, section {item.section_code}</p>
      </div>
      {item.needs_setup && <NeedsSetup />}
      <span className="hidden text-ink-soft sm:block">{students(item.student_count)}</span>
      <ClassMenu item={item} {...actions} className="relative z-10" />
    </article>
  );
}

const VIEWS = [
  { id: "cards", label: "Show as cards", icon: LayoutGrid },
  { id: "list", label: "Show as a list", icon: List },
];

export default function HomePage() {
  const { classes } = useSession();
  const navigate = useNavigate();
  const [duplicating, setDuplicating] = useState(null);
  const [term, setTerm] = useState("all");
  const [view, setView] = useState("cards");

  useEffect(() => {
    document.title = "Home | Class Record System";
  }, []);

  const terms = groupClassesByTerm(classes.data ?? []);
  const shown = terms.filter(({ key }) => term === "all" || key === term);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-8 lg:px-10 lg:py-10">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-5">
        <h1 className="mr-auto text-3xl font-bold tracking-tight sm:text-4xl">Your classes</h1>
        <Button variant="primary" icon={Plus} onClick={() => navigate("/classes/new")}>New class</Button>
      </div>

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
          {classes.data.some((item) => item.needs_setup) && (
            <div className="mt-6 space-y-3">
              {classes.data.filter((item) => item.needs_setup).map((item) => (
                <SetupNotice key={classUrl(item)} item={item} name={`${item.subject_code}, section ${item.section_code}`} />
              ))}
            </div>
          )}
          <div className="mt-6 flex items-center gap-3">
            <label className="flex min-w-0 items-center gap-3">
              <span className="sr-only sm:not-sr-only">Term</span>
              <select value={term} onChange={(e) => setTerm(e.target.value)} className="h-11 min-w-0 rounded-full border border-line-strong bg-sheet px-4 font-medium">
                <option value="all">All terms</option>
                {terms.map(({ key }) => <option key={key}>{key}</option>)}
              </select>
            </label>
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
                  return <Item key={classUrl(item)} item={item} onEdit={() => navigate(classUrl(item, "edit"))} onDuplicate={() => setDuplicating(item)} />;
                })}
              </div>
            </section>
          ))}
        </>
      )}
      {duplicating && <DuplicateDialog item={duplicating} onClose={() => setDuplicating(null)} />}
    </div>
  );
}
