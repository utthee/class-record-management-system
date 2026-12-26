import { useEffect } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { NotFoundPage } from "../../app/ErrorPages";
import { useSession } from "../../app/sessionContext";
import { useLeaveGuard } from "../../app/useLeaveGuard";
import { isAdmin } from "../../app/user";
import { TextField } from "../../components/ui/Field";
import { FormBody, FormPage, FormSection } from "../../components/ui/FormPage";
import OutcomeFields from "../../components/ui/OutcomeFields";
import { ErrorState, Skeleton } from "../../components/ui/States";
import { outcomeActions } from "../../lib/outcomeFields";
import { cleanProgram, programFieldOf, programUrl, validateProgram } from "../../lib/programs";
import { useApi } from "../../lib/useApi";
import { FieldError, useForm } from "../../lib/useForm";

/** `code` is the program that needs setup, or "" for a new one. */
function ProgramForm({ code }) {
  const navigate = useNavigate();
  const form = useForm({
    initial: { code, name: "", outcomes: [""] },
    draftKey: `program/${code}`,
    validate: validateProgram,
    send: async (values) => {
      const program = cleanProgram(values);
      try {
        await api.post("/api/admin/programs", program);
      } catch (error) {
        const field = programFieldOf(error);
        throw field ? new FieldError(field, error.message) : error;
      }
      guard.allow();
      toast.success("Program added");
      // The back button should not return to a form that is already saved
      navigate(programUrl(program.code), { replace: true });
    },
  });
  const guard = useLeaveGuard(form.isDirty);
  const { values, errors } = form;
  const outcomes = outcomeActions(form);

  return (
    <FormBody form={form} submitLabel="Save program" cancelTo="/admin/programs">
      <FormSection title="Program" text="The code connects students to their program.">
        <TextField
          label="Program code"
          maxLength={10}
          hint={code ? "Students already use this code, so it can't be changed here" : "The same code as in the student details, such as BSCS"}
          readOnly={code !== ""}
          autoFocus={code === ""}
          {...form.field("code")}
        />
        <TextField label="Program name" maxLength={128} hint="For example, BS Computer Science" autoFocus={code !== ""} {...form.field("name")} />
      </FormSection>
      <FormSection title="Program outcomes" text="Teachers link their learning outcomes to these.">
        {/* Flask gives them the same codes, in this order */}
        <OutcomeFields
          outcomes={values.outcomes}
          label={(index) => `Program outcome ${index + 1} (PO${index + 1})`}
          errors={errors}
          onChange={outcomes.change}
          canRemove={() => values.outcomes.length > 1}
          onRemove={outcomes.remove}
          onAdd={outcomes.add}
          note={values.outcomes.length === 1 && "A program needs at least one outcome. You can add more now or later."}
        />
      </FormSection>
      {guard.dialog}
    </FormBody>
  );
}

/** Set up a program that students already use. */
function SetupForm({ code }) {
  const { data, error, isLoading, reload } = useApi(`admin/programs/${code}/setup`, async () => (await api.get("/api/admin/programs")).programs.find((item) => item.code === code) ?? "missing");
  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="mt-10 space-y-4"><Skeleton count={4} className="h-16" label="Loading the program" /></div>;
  // Someone else may have finished it, or the page was opened from the history
  if (data === "missing") return <Navigate to="/admin/programs" replace />;
  if (data.name !== null) return <Navigate to={programUrl(code)} replace />;
  return <ProgramForm code={code} />;
}

export default function ProgramFormPage() {
  const { user } = useSession();
  const { code } = useParams();
  const canSee = isAdmin(user);
  const title = code ? `Set up ${code}` : "New program";

  useEffect(() => {
    if (canSee) document.title = `${title} | Class Record System`;
  }, [canSee, title]);

  if (!canSee) return <NotFoundPage />;
  return (
    <FormPage title={title} subtitle={code && "Students already use this program. Add its name and outcomes."}>
      {code ? <SetupForm key={code} code={code} /> : <ProgramForm code="" />}
    </FormPage>
  );
}
