import { Pencil, SearchX, UsersRound } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../../api/client";
import Avatar from "../../components/ui/Avatar";
import Button from "../../components/ui/Button";
import SearchField from "../../components/ui/SearchField";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import { shortDate } from "../../lib/changeLog";
import { useApi } from "../../lib/useApi";
import CorrectStudentDialog from "./CorrectStudentDialog";

export default function SharedStudentsTab() {
  const [text, setText] = useState("");
  const [search, setSearch] = useState("");
  const [editing, setEditing] = useState(null);
  const { data, error, isLoading, reload } = useApi(`admin/students/${search}`, () => api.get("/api/admin/students", { search }));

  // Search after a short pause, not on every letter
  useEffect(() => {
    const timer = setTimeout(() => setSearch(text.trim()), 300);
    return () => clearTimeout(timer);
  }, [text]);

  return (
    <>
      <p className="max-w-2xl text-ink-soft">
        These students are in the classes of two or more teachers, so only an admin can correct their details. Their classes and
        scores are not shown here.
      </p>
      <SearchField label="Search by name, ID, or email" value={text} onChange={setText} className="mt-5 sm:w-96" />

      {error && <ErrorState message={error.message} onRetry={reload} />}
      {isLoading && <div className="mt-5 space-y-3"><Skeleton count={5} className="h-14" label="Loading students" /></div>}
      {data?.students.length === 0 && (search
        ? <EmptyState icon={SearchX} title="No matches" text={`No shared student matches “${search}”.`} />
        : <EmptyState icon={UsersRound} title="No shared students" text="No student is in the classes of two teachers yet." />)}
      <ul className="mt-3 divide-y divide-line">
        {data?.students.map((student) => (
          <li key={student.student_id} className="flex items-center gap-4 py-3">
            <Avatar firstName={student.first_name} lastName={student.last_name} className="size-12 text-base" />
            <div className="min-w-0 flex-1 md:grid md:grid-cols-2 md:items-center md:gap-4">
              <div className="min-w-0">
                <p className="truncate text-lg font-semibold">{student.last_name}, {student.first_name}</p>
                <p className="tabular text-ink-soft">{student.student_id}</p>
              </div>
              <div className="min-w-0 text-ink-soft">
                <p className="truncate">{student.email}</p>
                <p className="truncate">Teachers: {student.teachers.join(", ")}</p>
                {student.email_changed_at && <p className="text-sm font-semibold text-warn">Email changed on {shortDate(student.email_changed_at)}</p>}
              </div>
            </div>
            <Button icon={Pencil} aria-label={`Correct ${student.first_name} ${student.last_name}`} onClick={() => setEditing(student)} className="px-3 sm:px-5">
              <span className="hidden sm:inline">Correct</span>
            </Button>
          </li>
        ))}
      </ul>
      {data?.has_more && <p className="mt-4 text-ink-soft">Only the first {data.students.length} are shown. Search to find the others.</p>}
      {editing && (
        <CorrectStudentDialog
          student={editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            reload();
          }}
        />
      )}
    </>
  );
}
