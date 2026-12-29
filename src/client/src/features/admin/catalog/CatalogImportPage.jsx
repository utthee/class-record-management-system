import { ArrowRight, ChevronRight, FileUp } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../../api/client";
import { NotFoundPage } from "../../../app/ErrorPages";
import { useSession } from "../../../app/sessionContext";
import { useLeaveGuard } from "../../../app/useLeaveGuard";
import { isAdmin } from "../../../app/user";
import Button from "../../../components/ui/Button";
import Dialog from "../../../components/ui/Dialog";
import { FormError, TextField } from "../../../components/ui/Field";
import { FormPage, FormSection } from "../../../components/ui/FormPage";
import { Skeleton } from "../../../components/ui/States";
import { pageTitle } from "../../../lib/app.js";
import { count } from "../../../lib/count";
import { readText } from "../../../lib/csv";
import { countKinds, describeChanges, groupReasons, KINDS, readCatalog, sortItems, typedPrograms } from "./catalog";
import SourceLink from "./SourceLink";

const SHOWN = 50;

function List({ title, text, items, isOpen = false, children }) {
  const [isAll, setIsAll] = useState(false);
  if (items.length === 0) return null;
  return (
    <details open={isOpen} className="group border-t border-line py-4">
      <summary className="flex min-h-11 cursor-pointer list-none items-center rounded-xl text-xl font-bold [&::-webkit-details-marker]:hidden">
        <ChevronRight size={20} aria-hidden="true" className="mr-2 shrink-0 text-ink-soft transition-transform group-open:rotate-90" />
        {title} <span className="ml-2 text-lg font-semibold text-ink-soft">{items.length}</span>
      </summary>
      {text && <p className="max-w-prose text-ink-soft">{text}</p>}
      <ul className="mt-1 divide-y divide-line">{(isAll ? items : items.slice(0, SHOWN)).map(children)}</ul>
      {!isAll && items.length > SHOWN && <Button className="mt-3" onClick={() => setIsAll(true)}>Show all {items.length}</Button>}
    </details>
  );
}

function Item({ item }) {
  return (
    <li className="py-3">
      <p className="font-semibold break-words">{item.name}</p>
      {item.note && <p className="text-ink-soft">{item.note}</p>}
      <p><SourceLink url={item.source} /></p>
    </li>
  );
}

/** A saved record that is different in the files. It only changes if its box is checked. */
function Difference({ item, isChosen, onChange }) {
  return (
    <li className="py-4">
      <label className="flex cursor-pointer items-start gap-3">
        <input type="checkbox" checked={isChosen} onChange={(e) => onChange(e.target.checked)} className="mt-0.5 size-6 shrink-0 accent-maroon" />
        <span className="min-w-0 flex-1">
          <strong className="block font-semibold break-words">{item.name}</strong>
          {describeChanges(item.changes).map(({ field, from, to }) => (
            <span key={field} className="flex flex-wrap items-center gap-x-2">
              <span className="text-ink-soft">{field}:</span>
              <span className="min-w-0 break-words">{from}</span>
              <ArrowRight size={16} role="img" aria-label="changes to" className="shrink-0 text-ink-soft" />
              <strong className="min-w-0 font-semibold break-words">{to}</strong>
            </span>
          ))}
          {item.class_count > 0 && <span className="block text-warn">{count(item.class_count, "class uses", "classes use")} this course, and will show the change.</span>}
          {item.note && <span className="block text-ink-soft">{item.note}</span>}
        </span>
      </label>
      <p className="pl-9"><SourceLink url={item.source} /></p>
    </li>
  );
}

/** Codes and years that the official pages do not have. */
function OpenPrograms({ programs, unnamed, values, onChange }) {
  return (
    <FormSection title="Codes and years" text="The official pages do not show these. Leave a field empty to skip that program or its courses for now.">
      {unnamed.length > 0 && <p className="max-w-prose">Your students already use these codes, which have no name yet: <strong className="font-semibold">{unnamed.join(", ")}</strong>. If one of them is a program below, type the same code.</p>}
      <ul className="divide-y divide-line">
        {programs.map(({ name, college, code, source, note, needs_code, needs_year }) => (
          <li key={name} className="flex flex-col gap-3 py-4 first:pt-0 lg:flex-row lg:gap-6">
            <div className="min-w-0 flex-1">
              <p className="font-semibold break-words">{name}{!needs_code && ` (${code})`}</p>
              <p className="text-ink-soft">{college}{note && `. ${note}`}</p>
              <SourceLink url={source} />
            </div>
            <div className="flex shrink-0 gap-3">
              {needs_code && <TextField className="w-36" label="Code" aria-label={`Code of ${name}`} maxLength={10} autoComplete="off" value={values[name]?.code ?? ""} onChange={(value) => onChange(name, { code: value })} />}
              {needs_year && <TextField className="w-36" label="First year" aria-label={`First year of the curriculum of ${name}`} maxLength={4} inputMode="numeric" autoComplete="off" value={values[name]?.year ?? ""} onChange={(value) => onChange(name, { year: value })} />}
            </div>
          </li>
        ))}
      </ul>
    </FormSection>
  );
}

function ConfirmDialog({ found, isSaving, onSave, onClose }) {
  return (
    <Dialog
      open
      onClose={onClose}
      title="Import the catalog?"
      footer={
        <>
          <Button onClick={onClose}>Go back</Button>
          <Button variant="primary" disabled={isSaving} onClick={onSave}>{isSaving ? "Importing…" : "Yes, import"}</Button>
        </>
      }
    >
      <dl className="space-y-3">
        <div><dt className="text-ink-soft">Added</dt><dd className="font-semibold">{countKinds(found.added) || "Nothing"}</dd></div>
        <div><dt className="text-ink-soft">Changed, because you chose it</dt><dd className="font-semibold">{countKinds(found.changed) || "Nothing"}</dd></div>
      </dl>
      <p className="mt-4 text-ink-soft">Everything is marked “Needs review”. Teachers can already use it. Students, scores and grades do not change.</p>
    </Dialog>
  );
}

/** An admin imports the catalog of the school. The preview shows everything, and changes nothing. */
export default function CatalogImportPage() {
  const navigate = useNavigate();
  const { user } = useSession();
  const canSee = isAdmin(user);
  const input = useRef(null);
  const [catalog, setCatalog] = useState(null); // { files, ignored, names }
  const [values, setValues] = useState({}); // typed: { program: { code, year } }
  const [plan, setPlan] = useState(null); // the last preview, with what was typed for it
  const [accepted, setAccepted] = useState(new Set());
  const [isChecking, setIsChecking] = useState(false);
  const [isAsking, setIsAsking] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState("");
  const guard = useLeaveGuard(plan !== null);
  useEffect(() => {
    if (canSee) document.title = pageTitle("Import catalog");
  }, [canSee]);
  if (!canSee) return <NotFoundPage />;

  const typed = JSON.stringify(typedPrograms(values));
  const check = async (files, programs) => {
    setIsChecking(true);
    try {
      const found = await api.post("/api/admin/catalog/preview", { files, programs: JSON.parse(programs) });
      setPlan({ ...found, typed: programs });
      // A choice stays, unless there is nothing to choose anymore
      const choices = new Set(found.items.filter(({ status }) => status === "changed").map(({ key }) => key));
      setAccepted((current) => new Set([...current].filter((key) => choices.has(key))));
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
  const choose = (list) => run(async () => {
    const chosen = await Promise.all([...list].map(async (file) => ({ name: file.name, text: await readText(file) })));
    if (chosen.length === 0) return;
    setPlan(null);
    setCatalog(null);
    const found = readCatalog(chosen);
    setCatalog({ ...found, names: chosen.map(({ name }) => name) });
    await check(found.files, typed);
  });
  const save = () => run(async () => {
    setIsSaving(true);
    try {
      const { added, changed } = await api.post("/api/admin/catalog/import", { files: catalog.files, programs: JSON.parse(plan.typed), accepted: [...accepted], token: plan.token });
      toast.success(`${added} added, ${changed} changed`);
      guard.allow();
      navigate("/admin/programs/review", { replace: true });
    } catch (e) {
      setIsAsking(false);
      // Something changed since the preview, so show how it is now
      if (e.status === 409) await check(catalog.files, plan.typed);
      throw e;
    } finally {
      setIsSaving(false);
    }
  });

  const items = plan?.items ?? [];
  const found = sortItems(items, accepted);
  const differences = items.filter(({ status }) => status === "changed");
  const same = items.filter(({ status }) => status === "same");
  const isOld = plan !== null && plan.typed !== typed; // a code or year was typed after the preview
  const canImport = plan !== null && !isOld && !isChecking && plan.errors.length === 0 && found.added.length + found.changed.length > 0;
  const accept = (keys, isChosen) => setAccepted((current) => new Set(isChosen ? [...current, ...keys] : [...current].filter((key) => !keys.includes(key))));

  return (
    <FormPage title="Import catalog" subtitle="Colleges, programs, courses and outcomes of the school">
      <div className="mt-8 flex flex-1 flex-col">
        <FormSection title="Files" text="Choose all CSV files of the folder catalog together.">
          <p className="max-w-prose">You see everything before it is saved. What is saved already only changes if you choose it.</p>
          <button
            type="button"
            onClick={() => input.current.click()}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              choose(e.dataTransfer.files);
            }}
            className="flex w-full cursor-pointer flex-col items-center gap-2 rounded-2xl border-2 border-dashed border-line-strong px-6 py-8 text-center hover:bg-ground"
          >
            <FileUp size={30} aria-hidden="true" className="text-ink-soft" />
            <span className="font-semibold break-words">{catalog ? catalog.names.join(", ") : "Choose the CSV files or drop them here"}</span>
            {catalog && <span className="text-sm text-ink-soft">Choose other files</span>}
          </button>
          <input ref={input} type="file" accept=".csv" multiple aria-label="CSV files" tabIndex={-1} className="sr-only" onChange={(e) => {
            choose(e.target.files);
            e.target.value = "";
          }} />
          {catalog?.ignored.length > 0 && <p className="text-ink-soft">{catalog.ignored.join(" and ")} {catalog.ignored.length === 1 ? "is" : "are"} only for reading, and not imported.</p>}
        </FormSection>

        {isChecking && !plan && <div className="pb-8"><Skeleton className="h-40" label="Checking the files" /></div>}
        {plan?.open_programs.length > 0 && (
          <OpenPrograms programs={plan.open_programs} unnamed={plan.unnamed_programs} values={values} onChange={(name, change) => setValues((current) => ({ ...current, [name]: { ...current[name], ...change } }))} />
        )}
        {plan && (
          <section aria-label="Preview" className="pb-8">
            <h2 className="border-t border-line pt-8 text-2xl font-bold">Preview</h2>
            <p role="status" className="pt-1 pb-4 text-lg">
              {plan.errors.length > 0 ? `${count(plan.errors.length, "row needs", "rows need")} fixing in the files.` : isOld ? "You typed something new. Check again to see it here." : `New: ${countKinds(found.added) || "nothing"}.`} Nothing is saved yet.
            </p>
            <List title="Need fixing in the files" items={plan.errors} isOpen>
              {({ file, line, message }) => <li key={`${file}/${line}/${message}`} className="py-3"><p className="font-semibold text-bad">{message}</p><p className="text-ink-soft">{file}.csv, row {line}</p></li>}
            </List>
            <List title="Different from what is saved" text="Check a box to use the official version. The others stay as they are." items={differences} isOpen>
              {(item) => <Difference key={item.key} item={item} isChosen={accepted.has(item.key)} onChange={(isChosen) => accept([item.key], isChosen)} />}
            </List>
            {differences.length > 1 && (
              <div className="flex flex-wrap gap-3 pb-4">
                <Button onClick={() => accept(differences.map(({ key }) => key), true)}>Choose all {differences.length}</Button>
                <Button disabled={accepted.size === 0} onClick={() => setAccepted(new Set())}>Choose none</Button>
              </div>
            )}
            {KINDS.map(({ kind, title }) => (
              <List key={kind} title={`New: ${title.toLowerCase()}`} items={found.added.filter((item) => item.kind === kind)}>{(item) => <Item key={item.key} item={item} />}</List>
            ))}
            <List title="Wait for a choice above" text="These are only added if you check the box of their program or course." items={found.waiting}>{(item) => <Item key={item.key} item={item} />}</List>
            {groupReasons(items).map(({ reason, items: left }) => <List key={reason} title="Left out" text={reason} items={left}>{(item) => <Item key={item.key} item={item} />}</List>)}
            <List title="Already the same" items={same}>{(item) => <Item key={item.key} item={item} />}</List>
          </section>
        )}
        <div className="pb-5 empty:hidden"><FormError message={error} /></div>
        <div data-form-bar="" className="sticky bottom-0 z-10 -mx-5 mt-auto flex flex-wrap items-center justify-end gap-3 border-t border-line bg-sheet px-5 py-4 sm:-mx-10 sm:px-10">
          <Button onClick={() => navigate("/admin/programs")}>Cancel</Button>
          {isOld
            ? <Button variant="primary" disabled={isChecking} onClick={() => run(() => check(catalog.files, typed))}>{isChecking ? "Checking…" : "Check again"}</Button>
            : <Button variant="primary" disabled={!canImport} onClick={() => setIsAsking(true)}>Import</Button>}
        </div>
      </div>
      {isAsking && <ConfirmDialog found={found} isSaving={isSaving} onSave={save} onClose={() => setIsAsking(false)} />}
      {guard.dialog}
    </FormPage>
  );
}
