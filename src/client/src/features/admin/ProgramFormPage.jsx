import { Plus, X } from "lucide-react";
import { useEffect } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { NotFoundPage } from "../../app/ErrorPages";
import { useSession } from "../../app/sessionContext";
import { useLeaveGuard } from "../../app/useLeaveGuard";
import { isAdmin } from "../../app/user";
import Button, { IconButton } from "../../components/ui/Button";
import { TextArea, TextField } from "../../components/ui/Field";
import { FormBody, FormPage, FormSection } from "../../components/ui/FormPage";
import { ErrorState, Skeleton } from "../../components/ui/States";
import { cn } from "../../lib/cn";
import { nextOutcomeCode } from "../../lib/outcomeCodes";
import { cleanProgram, programFieldOf, programUrl, validateProgram } from "../../lib/programs";
import { useAddedFocus } from "../../lib/useAddedFocus";
import { useApi } from "../../lib/useApi";
import { FieldError, useForm } from "../../lib/useForm";

/** Code, description and remove button in one row. On phones the description is below. */
function OutcomeRow({ number, outcome, codeError, descriptionError, onCode, onDescription, onRemove }) {
  const label = cn(number > 1 && "sm:sr-only");
  return (
    <li>
      <fieldset>
        <legend className="sr-only">Outcome {number}</legend>
        <div className="grid grid-cols-[minmax(0,1fr)_2.75rem] items-start gap-x-2 gap-y-3 sm:grid-cols-[7rem_minmax(0,1fr)_2.75rem]">
          <TextField label="Code" labelClassName={label} maxLength={10} value={outcome.code} error={codeError} onChange={onCode} />
          <TextArea
            label="Description"
            labelClassName={label}
            value={outcome.description}
            error={descriptionError}
            onChange={onDescription}
            className="col-span-2 row-start-2 sm:col-span-1 sm:col-start-2 sm:row-start-1"
          />
          {onRemove && (
            <IconButton icon={X} label={`Remove outcome ${number}`} onClick={onRemove} className={cn("col-start-2 row-start-1 mt-8 sm:col-start-3", number > 1 && "sm:mt-0.5")} />
          )}
        </div>
      </fieldset>
    </li>
  );
}

/** `code` is the program that needs setup, or "" for a new one. */
function ProgramForm({ code }) {
  const navigate = useNavigate();
  const form = useForm({
    initial: { code, name: "", outcomes: [{ code: "PO1", description: "" }] },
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
  const { values, set, errors } = form;
  const { listRef, addRef } = useAddedFocus(values.outcomes.length);

  const change = (index, key) => (text) => {
    set("outcomes", values.outcomes.map((outcome, i) => (i === index ? { ...outcome, [key]: text } : outcome)));
    set(`${key}${index}`, undefined);
  };
  const remove = (index) => {
    set("outcomes", values.outcomes.filter((_, i) => i !== index));
    values.outcomes.forEach((_, i) => ["code", "description"].forEach((key) => set(`${key}${i}`, undefined)));
  };
  const add = () => set("outcomes", [...values.outcomes, { code: nextOutcomeCode(values.outcomes.map((outcome) => outcome.code)), description: "" }]);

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
        <ol ref={listRef} className="space-y-6 sm:space-y-3">
          {values.outcomes.map((outcome, index) => (
            <OutcomeRow
              key={index}
              number={index + 1}
              outcome={outcome}
              codeError={errors[`code${index}`]}
              descriptionError={errors[`description${index}`]}
              onCode={change(index, "code")}
              onDescription={change(index, "description")}
              onRemove={values.outcomes.length > 1 ? () => remove(index) : null}
            />
          ))}
        </ol>
        {values.outcomes.length === 1 && <p className="text-ink-soft">A program needs at least one outcome. You can add more now or later.</p>}
        <Button ref={addRef} icon={Plus} onClick={add}>Add outcome</Button>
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
