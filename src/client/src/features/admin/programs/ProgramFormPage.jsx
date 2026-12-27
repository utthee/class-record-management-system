import { useEffect } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../../api/client";
import { NotFoundPage } from "../../../app/ErrorPages";
import { useSession } from "../../../app/sessionContext";
import { useLeaveGuard } from "../../../app/useLeaveGuard";
import { isAdmin } from "../../../app/user";
import { TextField } from "../../../components/ui/Field";
import { FormBody, FormPage, FormSection } from "../../../components/ui/FormPage";
import OutcomeFields from "../../../components/ui/OutcomeFields";
import { ErrorState, Skeleton } from "../../../components/ui/States";
import { pageTitle } from "../../../lib/app.js";
import { outcomeActions } from "../../../lib/outcomeActions";
import { useApi } from "../../../lib/useApi";
import { FieldError, useForm } from "../../../lib/useForm";
import { cleanProgram, findProgram, programFieldOf, programUrl, validateProgram } from "./programs";

/** `id` and `code` are the program that needs setup. A new one has none. */
function ProgramForm({ id, code = "" }) {
  const navigate = useNavigate();
  const form = useForm({
    initial: { code, name: "", outcomes: [""] },
    draftKey: `program/${code}`,
    validate: validateProgram,
    send: async (values) => {
      const program = cleanProgram(values);
      let saved;
      try {
        saved = await api.post(id ? `/api/admin/programs/${id}/setup` : "/api/admin/programs", program);
      } catch (error) {
        const field = programFieldOf(error);
        throw field ? new FieldError(field, error.message) : error;
      }
      guard.allow();
      toast.success("Program added");
      // The back button should not return to a form that is already saved
      navigate(programUrl(saved), { replace: true });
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
function SetupForm({ programId }) {
  const { data, error, isLoading, reload } = useApi(`admin/programs/${programId}/setup`, async () => findProgram((await api.get("/api/admin/programs")).programs, programId) ?? "missing");
  if (error) return <ErrorState as="h1" message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="mt-10 space-y-4"><Skeleton count={4} className="h-16" label="Loading the program" /></div>;
  // Someone else may have finished it, or the page was opened from the history
  if (data === "missing") return <Navigate to="/admin/programs" replace />;
  if (data.name !== null) return <Navigate to={programUrl(data)} replace />;
  return <ProgramForm id={data.id} code={data.code} />;
}

export default function ProgramFormPage() {
  const { user } = useSession();
  const { programId } = useParams();
  const canSee = isAdmin(user);
  const title = programId ? "Set up program" : "New program";

  useEffect(() => {
    if (canSee) document.title = pageTitle(title);
  }, [canSee, title]);

  if (!canSee) return <NotFoundPage />;
  return (
    <FormPage title={title} subtitle={programId && "Students already use this program. Add its name and outcomes."}>
      {programId ? <SetupForm key={programId} programId={programId} /> : <ProgramForm />}
    </FormPage>
  );
}
