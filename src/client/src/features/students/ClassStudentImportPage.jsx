import { useEffect } from "react";
import { useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import { ErrorState, Skeleton } from "../../components/ui/States";
import { pageTitle } from "../../lib/app.js";
import { classApi, classUrl, readId } from "../../lib/classes";
import { count } from "../../lib/count";
import { useApi } from "../../lib/useApi";
import ImportPage from "./ImportPage";

const GROUPS = [
  { group: "error", title: "Need fixing", isOpen: true },
  { group: "similar", title: "Possible duplicates", text: "Check if this is the same person. If it is, fix the ID or skip the row.", isOpen: true },
  { group: "new", title: "New students", text: "They are created and added to the class. An administrator checks their details later.", isOpen: true },
  { group: "existing", title: "Already in the system", text: "They are added to the class. Their saved details do not change.", isOpen: true },
  { group: "enrolled", title: "Already in this class", text: "Nothing happens to them.", isOpen: false },
  { group: "skipped", title: "Skipped", isOpen: false },
];
const total = (groups) => (groups.new?.length ?? 0) + (groups.existing?.length ?? 0);

/** A teacher adds many students to one class. */
export default function ClassStudentImportPage() {
  const id = readId(useParams().classId);
  const { classes } = useSession();
  const { data: classInfo, error, reload } = useApi(`class/${id}/import`, () => api.get(classApi({ id })));
  useEffect(() => {
    document.title = pageTitle("Import students");
  }, []);

  if (error) return <ErrorState as="h1" message={error.message} onRetry={reload} />;
  if (!classInfo) return <div className="p-6 sm:p-10"><Skeleton className="h-80" /></div>;
  return (
    <ImportPage
      title="Import students"
      subtitle={`${classInfo.course_code}, section ${classInfo.section_code}`}
      intro="Students who are already in the system only need a student_id. New students need every column."
      groups={GROUPS}
      backTo={classUrl(classInfo, "people")}
      saveLabel={(groups) => (total(groups) > 0 ? `Add ${count(total(groups), "student")}` : "Add students")}
      canSave={(groups) => total(groups) > 0}
      preview={(rows) => api.post(classApi(classInfo, "students/import/preview"), { rows })}
      save={async ({ values, confirmedIds }) => {
        const { enrolled, created } = await api.post(classApi(classInfo, "students/import"), { rows: values, not_duplicates: confirmedIds });
        classes.reload();
        toast.success(`${count(enrolled, "student")} added${created > 0 ? `, ${created} of them new` : ""}`);
      }}
    />
  );
}
