import { CalendarCheck, CalendarPlus, Printer, Settings2, UsersRound } from "lucide-react";
import { useCallback, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import Button from "../../components/ui/Button";
import ConfirmDialog from "../../components/ui/ConfirmDialog";
import LeaveGuard from "../../components/ui/LeaveGuard";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import TabPage, { ViewSwitch } from "../../components/ui/TabPage";
import { percent } from "../../lib/assessments";
import { classApi, classUrl } from "../../lib/classes";
import { count } from "../../lib/count";
import { sortStudents } from "../../lib/students";
import { useApi } from "../../lib/useApi";
import { useClass } from "../classes/useClass";
import { sessionName } from "./attendance";
import { AttendanceBook } from "./attendanceBook";
import AttendanceResults from "./AttendanceResults";
import PrintAttendance from "./PrintAttendance";
import SessionDialog from "./SessionDialog";
import TakeAttendance from "./TakeAttendance";

const VIEWS = [{ id: "take", label: "Take attendance" }, { id: "results", label: "Results" }];

function Attendance({ classInfo, details, data, reload }) {
  const { user } = useSession();
  const { sessions, students, settings, category } = data;
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const [dialog, setDialog] = useState(null); // "add", "edit" or "delete"
  const [printed, setPrinted] = useState(null); // what is on the paper while it prints
  const finishPrint = useCallback(() => setPrinted(null), []);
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
  /** Reads everything again, so the paper has what is saved, also from another window. */
  const print = async () => {
    if (!(await book.settle())) return void toast.error("Some marks are not saved yet. Press Retry first.");
    try {
      setPrinted(await loadAttendance(classInfo));
    } catch (error) {
      toast.error(error.message);
    }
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
    <TabPage isWide>
      <div className="flex flex-wrap items-center gap-3">
        <ViewSwitch views={VIEWS} value={view} onChange={(id) => open(id === "results" ? { view: "results" } : {})} />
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
          <>
            <Button icon={Printer} onClick={print} className="mb-5">Print</Button>
            <AttendanceResults book={book} sessions={sessions} students={students} settings={settings} peopleUrl={classUrl(classInfo, "people")} onSession={openDay} />
          </>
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
      {printed && <PrintAttendance {...printed} classInfo={classInfo} courseName={details.course_name} teacher={user.name} onDone={finishPrint} />}
      <LeaveGuard book={book} nameOf={nameOf} what="attendance" />
    </TabPage>
  );
}

async function loadAttendance(classInfo) {
  const found = await api.get(classApi(classInfo, "attendance"));
  return { ...found, students: sortStudents(found.students) };
}

export default function AttendanceTab() {
  const { classInfo, details } = useClass();
  const { data, error, isLoading, reload } = useApi(classUrl(classInfo, "attendance"), () => loadAttendance(classInfo));

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <TabPage isWide><div className="space-y-4"><Skeleton className="h-11 max-w-md" label="Loading attendance" /><Skeleton count={6} className="h-16" /></div></TabPage>;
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
  return <Attendance classInfo={classInfo} details={details} data={data} reload={reload} />;
}
