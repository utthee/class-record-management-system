import { FileUp, GitMerge } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../../api/client";
import Button from "../../../components/ui/Button";
import { ErrorState, Skeleton } from "../../../components/ui/States";
import { Centered } from "../../../components/ui/TabPage";
import { useApi } from "../../../lib/useApi";
import CorrectStudentDialog from "./CorrectStudentDialog";
import MergeStudentsDialog from "./MergeStudentsDialog";
import SharedStudents from "./SharedStudents";
import StudentReviewList from "./StudentReviewList";

const heading = "border-b-2 border-maroon pb-2 text-2xl font-bold text-maroon";

export default function StudentsTab() {
  const navigate = useNavigate();
  const [dialog, setDialog] = useState(null); // { name, student }
  const [version, setVersion] = useState(0);
  const { data, error, isLoading, reload } = useApi("admin/students/review", () => api.get("/api/admin/students/review"));
  const close = () => setDialog(null);
  const finish = () => {
    close();
    reload();
    setVersion(version + 1);
  };

  return (
    <>
      <div className="flex flex-wrap gap-3 sm:justify-end">
        <Button icon={GitMerge} onClick={() => setDialog({ name: "merge" })}>Merge a duplicate</Button>
        <Button variant="primary" icon={FileUp} onClick={() => navigate("/admin/students/import")}>Import student list</Button>
      </div>

      <Centered>
        <section className="mt-6">
          <h2 className={heading}>Needs review {data && <span className="text-lg font-semibold text-ink-soft">{data.students.length}{data.has_more && "+"}</span>}</h2>
          <p className="mt-3 max-w-2xl text-ink-soft">Teachers added these students. They can already be enrolled and graded. Check the details, or merge a student who is saved twice.</p>
          {error && <ErrorState message={error.message} onRetry={reload} />}
          {isLoading && <div className="mt-4 space-y-3"><Skeleton count={2} className="h-14" label="Loading students to review" /></div>}
          {data?.students.length === 0 && <p className="mt-4 font-semibold">Nobody is waiting for a review.</p>}
          {data?.students.length > 0 && (
            <StudentReviewList
              data={data}
              onReviewed={reload}
              onCorrect={(student) => setDialog({ name: "correct", student })}
              onMerge={(student) => setDialog({ name: "merge", student })}
            />
          )}
        </section>

        <section className="mt-12">
          <h2 className={`${heading} mb-3`}>Shared students</h2>
          <SharedStudents version={version} onCorrect={(student) => setDialog({ name: "correct", student })} />
        </section>
      </Centered>

      {dialog?.name === "correct" && <CorrectStudentDialog student={dialog.student} onClose={close} onSaved={finish} />}
      {dialog?.name === "merge" && <MergeStudentsDialog duplicateId={dialog.student?.student_number} onClose={close} onMerged={finish} />}
    </>
  );
}
