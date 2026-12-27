import { CalendarCheck, CalendarPlus, Settings2, UsersRound } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import Button from "../../components/ui/Button";
import ConfirmDialog from "../../components/ui/ConfirmDialog";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import { percent } from "../../lib/assessments";
import { classApi, classUrl } from "../../lib/classes";
import { cn } from "../../lib/cn";
import { count } from "../../lib/count";
import { sortStudents } from "../../lib/students";
import { useApi } from "../../lib/useApi";
import { useClass } from "../classes/useClass";
import LeaveGuard from "../grades/LeaveGuard";
import { sessionName } from "./attendance";
import { AttendanceBook } from "./attendanceBook";
import AttendanceResults from "./AttendanceResults";
import SessionDialog from "./SessionDialog";
import TakeAttendance from "./TakeAttendance";

const VIEWS = [{ id: "take", label: "Take attendance" }, { id: "results", label: "Results" }];

function Attendance({ classInfo, data, reload }) {
  const { sessions, students, settings, category } = data;
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const [dialog, setDialog] = useState(null); // "add", "edit" or "delete"
  const book = useMemo(() => new AttendanceBook({
    students,
    nameOfSession: (id) => sessionName(sessions.find((session) => session.id === id)),
    save: async (id, marks) => (await api.put(classApi(classInfo, `attendance/sessions/${id}/marks`), { marks })).students,
  }), [classInfo, sessions, students]);

  const view = params.get("view") === "results" ? "results" : "take";
  const session = sessions.find(({ id }) => String(id) === params.get("day")) ?? sessions.at(-1);
  const open = (next) => setParams(next, { replace: true });
  const openDay = (id) => open({ day: String(id) });

  /** The page loads again after a class day changed, so every mark has to be saved first. */
  const whenSaved = (name) => async () => {
    if (await book.settle()) setDialog(name);
    else toast.error("Some marks are not saved yet. Press Retry first.");
  };
  const marked = session ? students.filter(({ enrollment_id }) => book.getMark(session.id, enrollment_id).status).length : 0;
  const nameOf = (id) => {
    const { first_name, last_name } = students.find(({ enrollment_id }) => enrollment_id === id);
    return `${first_name} ${last_name}`;
  };
  const finish = async (message, id) => {
    toast.success(message);
    await reload();
    setDialog(null);
    open(id ? { day: String(id) } : {});
  };

  return (
    <div className={cn("mx-auto px-5 py-6 sm:px-10 sm:py-8", view === "take" && "max-w-5xl")}>
      <div className="flex flex-wrap items-center gap-3">
        <div role="group" aria-label="View" className="flex rounded-full bg-ground p-1 max-sm:w-full">
          {VIEWS.map(({ id, label }) => (
            <button
              key={id}
              type="button"
              aria-pressed={view === id}
              onClick={() => open(id === "results" ? { view: "results" } : {})}
              className={cn("min-h-10 flex-auto rounded-full px-4 font-semibold whitespace-nowrap sm:px-5", view === id ? "bg-sheet text-(--cover) shadow-sm" : "text-ink-soft hover:text-ink")}
            >
              {label}
            </button>
          ))}
        </div>
        <div className="flex flex-wrap gap-3 max-sm:w-full sm:ml-auto">
          <Button icon={Settings2} onClick={() => navigate(classUrl(classInfo, "attendance/settings"))} className="max-sm:flex-1 max-sm:px-3">Settings</Button>
          <Button variant={sessions.length === 0 ? "secondary" : "primary"} icon={CalendarPlus} onClick={whenSaved("add")} className="max-sm:flex-1 max-sm:px-3">Add class day</Button>
        </div>
      </div>
      <p className="mt-3 text-ink-soft">
        {category ? `Attendance is ${percent(category.weight)} of the grade.` : "Attendance does not count in the grade."}{" "}
        {settings.absence_limit !== null && `The absence limit is ${settings.absence_limit}.`}
      </p>

      <div className="mt-5">
        {sessions.length === 0 ? (
          <EmptyState
            icon={CalendarCheck}
            title="No class days yet"
            text="Add a class day, then mark who was there."
            action={<Button variant="primary" icon={CalendarPlus} onClick={() => setDialog("add")}>Add class day</Button>}
          />
        ) : view === "take" ? (
          <TakeAttendance book={book} sessions={sessions} session={session} students={students} limit={settings.absence_limit} onSession={openDay} onEdit={whenSaved("edit")} onDelete={whenSaved("delete")} />
        ) : (
          <AttendanceResults book={book} sessions={sessions} students={students} settings={settings} onSession={openDay} />
        )}
      </div>

      {dialog === "add" && (
        <SessionDialog
          send={async (body) => finish("Class day added", (await api.post(classApi(classInfo, "attendance/sessions"), body)).id)}
          onClose={() => setDialog(null)}
        />
      )}
      {dialog === "edit" && (
        <SessionDialog
          session={session}
          markCount={marked}
          send={async (body) => {
            await api.put(classApi(classInfo, `attendance/sessions/${session.id}`), body);
            await finish("Class day saved", session.id);
          }}
          onClose={() => setDialog(null)}
        />
      )}
      {dialog === "delete" && (
        <ConfirmDialog
          title={`Delete ${sessionName(session)}?`}
          description={`${marked === 0 ? "Nobody is marked on this day." : `The attendance of ${count(marked, "student")} on this day will be deleted too.`} This can't be undone.${category && marked > 0 ? " Grades can change, because attendance counts in this class." : ""}`}
          confirmLabel="Delete class day"
          workingLabel="Deleting…"
          onConfirm={async () => {
            await api.delete(classApi(classInfo, `attendance/sessions/${session.id}`));
            await finish("Class day deleted");
          }}
          onClose={() => setDialog(null)}
        />
      )}
      <LeaveGuard book={book} nameOf={nameOf} what="attendance" />
    </div>
  );
}

export default function AttendanceTab() {
  const { classInfo } = useClass();
  const { data, error, isLoading, reload } = useApi(classUrl(classInfo, "attendance"), async () => {
    const found = await api.get(classApi(classInfo, "attendance"));
    return { ...found, students: sortStudents(found.students) };
  });

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="mx-auto max-w-5xl space-y-4 p-6 sm:p-10"><Skeleton className="h-11 max-w-md" label="Loading attendance" /><Skeleton count={6} className="h-16" /></div>;
  if (data.students.length === 0) {
    return (
      <EmptyState
        icon={UsersRound}
        title="Add students first"
        text="Then you can add class days and mark who was there."
        action={<Link to={classUrl(classInfo, "people")} className="inline-flex min-h-11 items-center rounded-full bg-maroon px-5 font-semibold text-white hover:bg-maroon-deep">Go to People</Link>}
      />
    );
  }
  return <Attendance classInfo={classInfo} data={data} reload={reload} />;
}
