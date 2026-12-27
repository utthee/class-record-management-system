import { CalendarClock, EllipsisVertical, FileUp, Lock, Pencil, SearchX, UserMinus, UserPlus, UsersRound } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import { UserAvatar } from "../../app/UserAvatar";
import Avatar from "../../components/ui/Avatar";
import Button, { IconButton } from "../../components/ui/Button";
import ConfirmDialog from "../../components/ui/ConfirmDialog";
import Menu from "../../components/ui/Menu";
import SearchField from "../../components/ui/SearchField";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import TabPage from "../../components/ui/TabPage";
import { classApi, classUrl } from "../../lib/classes";
import { shortDate } from "../../lib/dates";
import { matchesStudent, sortStudents } from "../../lib/students";
import { useApi } from "../../lib/useApi";
import { useClass } from "../classes/useClass";
import AddStudentDialog from "./AddStudentDialog";
import EmailNotice from "./EmailNotice";
import JoinedOnDialog from "./JoinedOnDialog";
import { EditStudentDialog, LockedStudentDialog } from "./StudentDialogs";

const heading = "border-b-2 border-(--cover) pb-2 text-2xl font-bold text-(--cover)";

export default function PeopleTab() {
  const { classInfo } = useClass();
  const { user, classes } = useSession();
  const navigate = useNavigate();
  const [dialog, setDialog] = useState(null); // { name, student }
  const [search, setSearch] = useState("");
  const { data, error, isLoading, reload } = useApi(classUrl(classInfo, "people"), async () => {
    const { students } = await api.get(classApi(classInfo, "students"));
    return sortStudents(students);
  });

  if (error) return <ErrorState message={error.message} onRetry={reload} />;

  const close = () => setDialog(null);
  const finish = () => {
    close();
    reload();
    classes.reload(); // the student count changed
  };
  const shown = data?.filter((student) => matchesStudent(student, search)) ?? [];
  return (
    <TabPage>
      <section>
        <h2 className={heading}>Teacher</h2>
        <div className="flex items-center gap-4 py-4">
          <UserAvatar className="size-12 text-base" />
          <span className="text-lg font-semibold">{user.name}</span>
        </div>
      </section>

      <section className="mt-6">
        <h2 className={heading}>
          Students {data && <span className="text-lg font-semibold text-ink-soft">{data.length}</span>}
        </h2>
        {isLoading && <div className="mt-4 space-y-3"><Skeleton count={6} className="h-14" label="Loading students" /></div>}
        {data && (
          <div className="mt-5 flex flex-col gap-3 md:flex-row">
            {data.length > 0 && <SearchField label="Search students" value={search} onChange={setSearch} className="md:w-80" />}
            <div className="flex gap-3 md:ml-auto">
              <Button icon={FileUp} onClick={() => navigate(classUrl(classInfo, "import"))} className="flex-1">Import CSV</Button>
              <Button variant="primary" icon={UserPlus} onClick={() => setDialog({ name: "enroll" })} className="flex-1">Add student</Button>
            </div>
          </div>
        )}
        {data?.length === 0 && <EmptyState icon={UsersRound} title="No students yet" text="Add students one at a time, or import a CSV file." />}
        {data?.length > 0 && shown.length === 0 && <EmptyState icon={SearchX} title="No matches" text={`No student in this class matches “${search}”.`} />}

        <ul className="mt-3 divide-y divide-line">
          {shown.map((student) => {
            const name = `${student.first_name} ${student.last_name}`;
            return (
              <li key={student.id} className="flex items-center gap-4 py-3">
                <Avatar firstName={student.first_name} lastName={student.last_name} className="size-12 text-base" />
                <div className="min-w-0 flex-1 md:grid md:grid-cols-[minmax(0,1.1fr)_9rem_minmax(0,1.3fr)] md:items-center md:gap-4">
                  <div className="min-w-0">
                    <p className="truncate text-lg font-semibold">{student.last_name}, {student.first_name}</p>
                    <p className="tabular text-ink-soft">{student.student_number}</p>
                    {student.joined_on && <p className="text-ink-soft">Joined {shortDate(student.joined_on)}</p>}
                  </div>
                  <p className="hidden text-ink-soft md:block">{student.program_code}, year {student.year_level}</p>
                  <div className="min-w-0 text-ink-soft">
                    <p className="truncate">{student.email}</p>
                    {student.email_changed_at && <EmailNotice student={student} onDismissed={reload} />}
                  </div>
                </div>
                <Menu
                  trigger={<IconButton icon={EllipsisVertical} label={`Options for ${name}`} />}
                  items={[
                    student.is_shared
                      ? { label: "Details (locked)", icon: Lock, onSelect: () => setDialog({ name: "locked", student }) }
                      : { label: "Edit details", icon: Pencil, onSelect: () => setDialog({ name: "edit", student }) },
                    { label: "Set joining date", icon: CalendarClock, onSelect: () => setDialog({ name: "joined", student }) },
                    { label: "Remove from class", icon: UserMinus, onSelect: () => setDialog({ name: "remove", student }), danger: true },
                  ]}
                />
              </li>
            );
          })}
        </ul>
      </section>

      {dialog?.name === "enroll" && <AddStudentDialog classInfo={classInfo} onSaved={finish} onClose={close} />}
      {dialog?.name === "edit" && <EditStudentDialog student={dialog.student} onSaved={finish} onClose={close} />}
      {dialog?.name === "locked" && <LockedStudentDialog student={dialog.student} onClose={close} />}
      {dialog?.name === "joined" && <JoinedOnDialog classInfo={classInfo} student={dialog.student} onSaved={finish} onClose={close} />}
      {dialog?.name === "remove" && (
        <ConfirmDialog
          title={`Remove ${dialog.student.first_name} ${dialog.student.last_name}?`}
          description="Their scores and attendance in this class will be deleted. This can't be undone. Other classes are not affected."
          confirmLabel="Remove student"
          workingLabel="Removing…"
          onConfirm={async () => {
            await api.delete(classApi(classInfo, `enrollments/${dialog.student.enrollment_id}`));
            toast.success("Student removed");
            finish();
          }}
          onClose={close}
        />
      )}
    </TabPage>
  );
}
