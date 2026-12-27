import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { api } from "../../../api/client";
import Button from "../../../components/ui/Button";
import ConfirmDialog from "../../../components/ui/ConfirmDialog";
import { TextField } from "../../../components/ui/Field";
import FormDialog from "../../../components/ui/FormDialog";
import { ErrorState, Skeleton } from "../../../components/ui/States";
import { count } from "../../../lib/count";
import { useApi } from "../../../lib/useApi";
import { FieldError, required, useForm } from "../../../lib/useForm";
import SchoolYearNotice from "./SchoolYearNotice";

function AddYearDialog({ nextYear, onSaved, onClose }) {
  const form = useForm({
    initial: { year: nextYear },
    validate: ({ year }) => ({ year: required(year, "Enter a school year") }),
    send: async ({ year }) => {
      try {
        await api.post("/api/admin/school_years", { academic_year: year.trim() });
      } catch (error) {
        throw error.status === 400 || error.status === 409 ? new FieldError("year", error.message) : error;
      }
      toast.success(`${year.trim()} added`);
      onSaved();
    },
  });
  return (
    <FormDialog title="Add school year" description="Teachers can create classes in it right away, in both semesters and the summer term." form={form} submitLabel="Add school year" sendingLabel="Adding…" onClose={onClose}>
      <TextField label="School year" hint="For example, 2027-2028" maxLength={9} autoComplete="off" {...form.field("year")} />
    </FormDialog>
  );
}

/** What uses a year. A deleted class can be restored, so it counts too. */
function usage({ class_count, deleted_count }) {
  if (class_count + deleted_count === 0) return "Not used yet";
  return [class_count > 0 && count(class_count, "class", "classes"), deleted_count > 0 && count(deleted_count, "deleted class", "deleted classes")].filter(Boolean).join(", ");
}

export default function SchoolYears() {
  const { data, error, isLoading, reload } = useApi("admin/years", () => api.get("/api/admin/school_years"));
  const [isAdding, setIsAdding] = useState(false);
  const [removing, setRemoving] = useState(null);

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="mt-4 space-y-3"><Skeleton count={3} className="h-14" label="Loading school years" /></div>;

  return (
    <>
      {data.is_current_missing && <div className="mt-5"><SchoolYearNotice year={data.current_year} /></div>}
      <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="max-w-xl text-ink-soft">Teachers can create classes in these years. A year with classes can&apos;t be removed, even if they are deleted.</p>
        <Button variant="primary" icon={Plus} onClick={() => setIsAdding(true)}>Add school year</Button>
      </div>
      <ul className="mt-3 divide-y divide-line">
        {data.years.map((item) => (
          <li key={item.academic_year} className="flex min-h-16 items-center gap-4 py-3">
            <div className="min-w-0 flex-1">
              <p className="flex flex-wrap items-center gap-x-3 text-lg font-semibold">
                <span className="tabular">{item.academic_year}</span>
                {item.academic_year === data.current_year && <span className="rounded-full bg-good-tint px-3 py-1 text-sm font-semibold text-good">Current</span>}
              </p>
              <p className="text-ink-soft">{usage(item)}</p>
            </div>
            {item.class_count + item.deleted_count === 0 && (
              <Button icon={Trash2} aria-label={`Remove ${item.academic_year}`} onClick={() => setRemoving(item.academic_year)}>Remove</Button>
            )}
          </li>
        ))}
      </ul>
      {isAdding && (
        <AddYearDialog
          nextYear={data.next_year}
          onClose={() => setIsAdding(false)}
          onSaved={() => {
            setIsAdding(false);
            reload();
          }}
        />
      )}
      {removing && (
        <ConfirmDialog
          title={`Remove ${removing}?`}
          description="Teachers can't create classes in this year anymore. You can add it again later."
          confirmLabel="Remove year"
          workingLabel="Removing…"
          onClose={() => setRemoving(null)}
          onConfirm={async () => {
            await api.delete("/api/admin/school_years", { academic_year: removing });
            toast.success(`${removing} removed`);
            setRemoving(null);
            reload();
          }}
        />
      )}
    </>
  );
}
