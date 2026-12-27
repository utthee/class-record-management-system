import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { api } from "../../../api/client";
import { NotFoundPage } from "../../../app/ErrorPages";
import { useSession } from "../../../app/sessionContext";
import { isAdmin } from "../../../app/user";
import Button from "../../../components/ui/Button";
import Dialog from "../../../components/ui/Dialog";
import Notice from "../../../components/ui/Notice";
import { pageTitle } from "../../../lib/app.js";
import { count } from "../../../lib/count";
import ImportPage from "../../students/ImportPage";

const GROUPS = [
  { group: "error", title: "Need fixing", isOpen: true },
  { group: "similar", title: "Possible duplicates", text: "Check if this is the same person. You can also merge them later.", isOpen: true },
  { group: "changed", title: "Will change", text: "These students are already saved with other details.", isOpen: true },
  { group: "new", title: "New students", text: "They are created. No class is changed.", isOpen: true },
  { group: "same", title: "No change", isOpen: false },
  { group: "skipped", title: "Skipped", isOpen: false },
];

/** An admin imports the official list. Changes to saved students need one more confirmation. */
export default function StudentImportPage() {
  const { user } = useSession();
  const [changing, setChanging] = useState(null); // how many saved students would change
  const answer = useRef(null);
  const canSee = isAdmin(user);
  useEffect(() => {
    if (canSee) document.title = pageTitle("Import student list");
  }, [canSee]);
  if (!canSee) return <NotFoundPage />;

  const confirm = (number) => new Promise((resolve) => {
    answer.current = resolve;
    setChanging(number);
  });
  const finish = (isConfirmed) => {
    setChanging(null);
    answer.current(isConfirmed);
  };
  return (
    <>
      <ImportPage
        title="Import student list"
        subtitle="The official list of the school"
        intro="Existing students only need a student_id and the columns that change. Empty fields keep the saved value."
        groups={GROUPS}
        notice={({ new_programs }) => new_programs?.length > 0 && (
          <div className="pb-6"><Notice title={`New programs: ${new_programs.join(", ")}.`}>No student has them yet. Check the spelling. They will need outcomes in Programs.</Notice></div>
        )}
        backTo="/admin/students"
        saveLabel={() => "Import list"}
        canSave={(groups) => Boolean(groups.new || groups.changed || groups.same?.some(({ result }) => result.was_waiting))}
        preview={(rows) => api.post("/api/admin/students/import/preview", { rows })}
        save={async ({ values, preview, groups }) => {
          if (groups.changed && !(await confirm(groups.changed.length))) return false;
          const { created, changed, reviewed } = await api.post("/api/admin/students/import", { rows: values, token: preview.token });
          toast.success([`${created} created`, `${changed} changed`, ...(reviewed > 0 ? [`${reviewed} reviewed`] : [])].join(", "));
        }}
      />
      {changing !== null && (
        <Dialog
          open
          onClose={() => finish(false)}
          title={`Change ${count(changing, "saved student")}?`}
          description="The new details are used in every class. Teachers are told if an email changed, because grades are sent there."
          footer={
            <>
              <Button onClick={() => finish(false)}>Go back</Button>
              <Button variant="primary" onClick={() => finish(true)}>Yes, change {changing === 1 ? "it" : "them"}</Button>
            </>
          }
        />
      )}
    </>
  );
}
