import { ArrowDown, ArrowUp, Plus, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useLeaveGuard } from "../../app/useLeaveGuard";
import Button, { IconButton } from "../../components/ui/Button";
import { FormError, SelectField, TextField } from "../../components/ui/Field";
import { FormBody, FormPage, FormSection } from "../../components/ui/FormPage";
import { ErrorState, Skeleton } from "../../components/ui/States";
import { pageTitle } from "../../lib/app.js";
import { COUNTING, totalWeight } from "../../lib/assessments";
import { classApi, classUrl, readId } from "../../lib/classes";
import { cn } from "../../lib/cn";
import { count } from "../../lib/count";
import { useApi } from "../../lib/useApi";
import { useForm } from "../../lib/useForm";
import { categoryErrors, formTotal, highestTotal, moved, toBody, toFormCategory } from "./categoryForm";
import { useGradeChanges } from "./useGradeChanges";

/** What the total means for grades, under the list. */
function Total({ total, highest }) {
  const isTooHigh = total > highest;
  const rest = Math.round((100 - total) * 100) / 100;
  return (
    <div role="status" className={cn("rounded-xl px-4 py-3", total === 100 ? "bg-good-tint text-good" : isTooHigh ? "bg-bad-tint text-bad" : "bg-warn-tint text-warn")}>
      <strong className="tabular font-semibold">Total: {total}%.</strong>{" "}
      {total < 100 && `${rest}% is left. Until the total is 100%, final percentages will be too low.`}
      {isTooHigh && (highest > 100 ? `The total can only go down from ${highest}%.` : `Lower the weights by ${-rest}%. The total can't go over 100%.`)}
      {total > 100 && !isTooHigh && "This class was above 100% already, so its percentages are too high. You can lower the weights, but not raise the total."}
    </div>
  );
}

function Row({ item, index, size, used, errors, isBlocked, onChange, onMove, onRemove, rowRef }) {
  const name = item.name.trim() || `category ${index + 1}`;
  return (
    <li ref={rowRef} className="py-5 first:pt-0">
      <div className="grid grid-cols-[minmax(0,1fr)_6.5rem] gap-x-3 gap-y-4 xl:grid-cols-[minmax(0,1fr)_6.5rem_10rem_auto] xl:items-start">
        <TextField label="Name" maxLength={100} value={item.name} error={errors[`name${index}`]} onChange={(value) => onChange("name", value)} />
        <TextField label="Weight" inputMode="decimal" suffix="%" value={item.weight} error={errors[`weight${index}`]} onChange={(value) => onChange("weight", value)} />
        <div className="flex items-end gap-2 max-xl:col-span-2 xl:contents">
          {item.isAttendance ? (
            <p className="min-w-0 flex-1 self-center text-ink-soft xl:pt-8">From attendance</p>
          ) : <SelectField className="min-w-0 flex-1" label="Assessments count" options={COUNTING} value={item.counting} onChange={(value) => onChange("counting", value)} />}
          <div className="flex pb-0.5 xl:pt-8">
            <IconButton icon={ArrowUp} label={`Move ${name} up`} aria-disabled={index === 0} className="aria-disabled:opacity-40" onClick={() => index > 0 && onMove(-1)} data-move="-1" />
            <IconButton icon={ArrowDown} label={`Move ${name} down`} aria-disabled={index === size - 1} className="aria-disabled:opacity-40" onClick={() => index < size - 1 && onMove(1)} data-move="1" />
            {!item.isAttendance && <IconButton icon={X} label={`Remove ${name}`} onClick={onRemove} />}
          </div>
        </div>
      </div>
      {used > 0 && !isBlocked && <p className="mt-2 text-sm text-ink-soft">{count(used, "assessment")}</p>}
      {item.isAttendance && <p className="mt-2 text-sm text-ink-soft">To take it out of the grade, open Attendance, then Settings.</p>}
      {isBlocked && (
        <p role="alert" className="mt-2 text-sm font-semibold text-bad">
          {used > 0 ? `${name} has ${count(used, "assessment")}. Move ${used === 1 ? "it" : "them"} to another category in Classwork first.` : "A class needs at least one category."}
        </p>
      )}
    </li>
  );
}

function CategoriesForm({ classInfo, categories, assessments }) {
  const navigate = useNavigate();
  const [blockedKey, setBlockedKey] = useState(null);
  const [status, setStatus] = useState("");
  const rows = useRef(new Map());
  const addRef = useRef(null);
  const focusNext = useRef(null); // what to focus after the list has changed

  const changes = useGradeChanges({
    request: (body) => api.put(classApi(classInfo, "categories"), body),
    onSaved: () => {
      toast.success("Categories saved");
      guard.allow();
      navigate(classUrl(classInfo, "classwork"), { replace: true });
    },
  });
  const highest = highestTotal(totalWeight(categories));
  const form = useForm({
    initial: { list: categories.map(toFormCategory) },
    validate: ({ list }) => ({
      ...categoryErrors(list),
      total: formTotal(list) > highest ? `The weights add up to ${formTotal(list)}%. They can't go over ${highest}%.` : undefined,
    }),
    send: ({ list }) => changes.send({ categories: toBody(list), saved_ids: categories.map(({ id }) => id) }),
  });
  const guard = useLeaveGuard(form.isDirty);
  const { list } = form.values;

  useEffect(() => {
    focusNext.current?.();
    focusNext.current = null;
  }, [list]);

  const setList = (next) => {
    form.set("list", next);
    form.set("total");
    setBlockedKey(null);
  };
  const usedBy = ({ id }) => (id === null ? 0 : assessments.filter(({ category_id }) => category_id === id).length);
  const change = (index, field, value) => {
    form.set(`${field}${index}`);
    setList(list.map((item, at) => (at === index ? { ...item, [field]: value } : item)));
  };
  /** The messages belong to a position, so they are cleared when positions change. */
  const clearErrors = () => list.forEach((_, index) => ["name", "weight"].forEach((field) => form.set(`${field}${index}`)));
  const move = (index, step) => {
    const { key, name } = list[index];
    // The button that was used moves with its row
    focusNext.current = () => rows.current.get(key).querySelector(`[data-move="${step}"]`).focus();
    clearErrors();
    setList(moved(list, index, step));
    setStatus(`${name} is now number ${index + step + 1} of ${list.length}`);
  };
  const remove = (index) => {
    if (usedBy(list[index]) > 0 || list.filter(({ isAttendance }) => !isAttendance).length === 1) {
      setBlockedKey(list[index].key);
      return;
    }
    focusNext.current = () => addRef.current.focus();
    clearErrors();
    setList(list.filter((_, at) => at !== index));
  };
  const add = () => {
    const item = toFormCategory();
    focusNext.current = () => rows.current.get(item.key).querySelector("input").focus();
    setList([...list, item]);
  };

  return (
    <>
      <FormBody form={form} submitLabel="Save categories" sendingLabel="Checking…" cancelTo={classUrl(classInfo, "classwork")}>
        <FormSection title="Categories" text="The weights should add up to 100%. If a change gives anyone another grade, you see the old and new grades first.">
          <ol className="divide-y divide-line">
            {list.map((item, index) => (
              <Row
                key={item.key}
                rowRef={(node) => (node ? rows.current.set(item.key, node) : rows.current.delete(item.key))}
                item={item}
                index={index}
                size={list.length}
                used={usedBy(item)}
                errors={form.errors}
                isBlocked={blockedKey === item.key}
                onChange={(field, value) => change(index, field, value)}
                onMove={(step) => move(index, step)}
                onRemove={() => remove(index)}
              />
            ))}
          </ol>
          <Button ref={addRef} icon={Plus} onClick={add}>Add category</Button>
          <Total total={formTotal(list)} highest={highest} />
          <FormError message={form.errors.total} />
          <p role="status" className="sr-only">{status}</p>
        </FormSection>
        <FormSection title="How assessments count" text="Choose this for each category.">
          <dl className="space-y-4">
            {COUNTING.map(({ value, label, text }) => (
              <div key={value}>
                <dt className="font-semibold">{label}</dt>
                <dd className="text-ink-soft">{text}</dd>
              </div>
            ))}
          </dl>
        </FormSection>
      </FormBody>
      {changes.dialog}
      {guard.dialog}
    </>
  );
}

/** A teacher adds, changes, reorders and removes the grade categories of a class. */
export default function CategoriesPage() {
  const id = readId(useParams().classId);
  const { data, error, isLoading, reload } = useApi(`class/${id}/categories`, async () => {
    const [classInfo, work] = await Promise.all([api.get(classApi({ id })), api.get(classApi({ id }, "assessments"))]);
    return { classInfo, ...work };
  });
  useEffect(() => {
    document.title = pageTitle("Grade categories");
  }, []);

  return (
    <FormPage title="Grade categories" subtitle={data && `${data.classInfo.course_code}, section ${data.classInfo.section_code}`}>
      {isLoading && <div className="mt-10 space-y-4"><Skeleton count={4} className="h-16" /></div>}
      {error && <ErrorState message={error.message} onRetry={reload} />}
      {data && !isLoading && <CategoriesForm key={id} classInfo={data.classInfo} categories={data.categories} assessments={data.assessments} />}
    </FormPage>
  );
}
