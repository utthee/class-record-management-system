import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useLeaveGuard } from "../../app/useLeaveGuard";
import Button from "../../components/ui/Button";
import { FormError } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { FormPage, FormSection } from "../../components/ui/FormPage";
import { Skeleton } from "../../components/ui/States";
import { readStudents } from "../../lib/csv";
import { count } from "../../lib/programOutcomes";
import { countProblems, groupRows, withResults } from "../../lib/studentImport";
import { useForm } from "../../lib/useForm";
import { FilePicker, TemplateButton } from "./FilePicker";
import ImportGroup from "./ImportGroups";
import NewStudentFields from "./NewStudentFields";
import { usePrograms } from "./usePrograms";

/** Changes one row of the file. It is checked by Flask again afterwards. */
function FixDialog({ row, programs, onSave, onClose }) {
  const form = useForm({ initial: row.values, validate: () => ({}), send: onSave });
  const errors = row.result.errors ?? {};
  // The messages of the last check stay until the field is changed
  const field = (name) => {
    const props = form.field(name);
    return { ...props, error: props.error ?? (form.values[name] === row.values[name] ? errors[name] : undefined) };
  };
  return (
    <FormDialog title={`Fix row ${row.line}`} description="This changes only what is imported, not your file." form={form} submitLabel="Check again" sendingLabel="Checking…" onClose={onClose}>
      <NewStudentFields withId field={field} programs={programs} />
    </FormDialog>
  );
}

/**
 * Import students from a CSV file. `preview(values)` returns { results } of Flask, one per row, and
 * `save({ values, confirmedIds, preview })` saves them and returns when it is done.
 */
export default function ImportPage({ title, subtitle, intro, groups: titles, notice, backTo, saveLabel, canSave, preview, save }) {
  const navigate = useNavigate();
  const programs = usePrograms();
  const [fileName, setFileName] = useState(null);
  const [rows, setRows] = useState([]);
  const [answer, setAnswer] = useState(null); // the last preview
  const [fixing, setFixing] = useState(null);
  const [isChecking, setIsChecking] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState("");
  const guard = useLeaveGuard(rows.length > 0);

  const check = async (next) => {
    setIsChecking(true);
    try {
      const active = next.filter(({ isSkipped }) => !isSkipped);
      const found = active.length > 0 ? await preview(active.map(({ values }) => values)) : { results: [] };
      setAnswer(found);
      setRows(withResults(next, found.results));
    } finally {
      setIsChecking(false);
    }
  };
  const run = async (action) => {
    setError("");
    try {
      await action();
    } catch (e) {
      setError(e.message);
    }
  };
  const choose = (file) => run(async () => {
    if (!file.name.toLowerCase().endsWith(".csv")) throw new Error("Choose a CSV file. In Excel, use Save As and pick CSV.");
    setRows([]);
    setAnswer(null);
    setFileName(null);
    const found = readStudents(await file.text()).map((row) => ({ ...row, key: row.line, isSkipped: false, isConfirmed: false }));
    setFileName(file.name);
    await check(found);
  });
  const change = (row, changes) => rows.map((other) => (other.key === row.key ? { ...other, ...changes } : other));
  const actions = {
    fix: setFixing,
    confirm: (row) => setRows(change(row, { isConfirmed: true })),
    // A skipped row may free an ID or email for another row, so everything is checked again
    skip: (row) => run(() => check(change(row, { isSkipped: true }))),
    unskip: (row) => run(() => check(change(row, { isSkipped: false, isConfirmed: false }))),
  };

  const groups = answer ? groupRows(rows) : {};
  const problems = countProblems(groups);
  const isReady = answer !== null && !isChecking && !isSaving && problems === 0 && canSave(groups);

  const submit = () => run(async () => {
    setIsSaving(true);
    const active = rows.filter(({ isSkipped }) => !isSkipped);
    try {
      const wasSaved = await save({
        values: active.map(({ values }) => values),
        confirmedIds: active.filter(({ isConfirmed }) => isConfirmed).map(({ values }) => values.student_number.trim()),
        preview: answer,
        groups,
      });
      if (wasSaved === false) return; // cancelled
      guard.allow();
      navigate(backTo, { replace: true });
    } catch (e) {
      // Something changed since the preview, so show how it is now
      if (e.status === 409) await check(rows);
      throw e;
    } finally {
      setIsSaving(false);
    }
  });

  return (
    <FormPage title={title} subtitle={subtitle}>
      <div className="mt-8 flex flex-1 flex-col">
        <FormSection title="File" text="A CSV file with one student per row.">
          <p className="max-w-prose">{intro}</p>
          <TemplateButton />
          <FilePicker fileName={fileName} onChoose={choose} />
        </FormSection>
        {isChecking && !answer && <div className="pb-8"><Skeleton className="h-40" label="Checking the file" /></div>}
        {answer && (
          <section aria-label="Preview" className="pb-8">
            <p role="status" className="pb-4 text-lg font-semibold">
              {problems > 0 ? `${count(problems, "row needs", "rows need")} your attention.` : "Every row is ready."} Nothing is saved yet.
            </p>
            {notice?.(answer)}
            {titles.map((item) => <ImportGroup key={item.group} {...item} rows={groups[item.group]} actions={actions} />)}
          </section>
        )}
        <div className="pb-5 empty:hidden"><FormError message={error} /></div>
        <div data-form-bar="" className="sticky bottom-0 z-10 -mx-5 mt-auto flex flex-wrap items-center justify-end gap-3 border-t border-line bg-sheet px-5 py-4 sm:-mx-10 sm:px-10">
          {problems > 0 && <p className="mr-auto w-full text-ink-soft sm:w-auto">Fix or skip {count(problems, "row")} first.</p>}
          <Button onClick={() => navigate(backTo)}>Cancel</Button>
          <Button variant="primary" disabled={!isReady} onClick={submit}>{isSaving ? "Saving…" : isChecking ? "Checking…" : saveLabel(groups)}</Button>
        </div>
      </div>
      {fixing && (
        <FixDialog
          row={fixing}
          programs={programs}
          onClose={() => setFixing(null)}
          onSave={async (values) => {
            setError("");
            await check(change(fixing, { values, isConfirmed: false }));
            setFixing(null);
          }}
        />
      )}
      {guard.dialog}
    </FormPage>
  );
}
