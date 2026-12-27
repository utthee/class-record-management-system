import { Plus, X } from "lucide-react";
import { useEffect } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../../api/client";
import { NotFoundPage } from "../../../app/ErrorPages";
import { useSession } from "../../../app/sessionContext";
import { useLeaveGuard } from "../../../app/useLeaveGuard";
import { isAdmin } from "../../../app/user";
import Button, { IconButton } from "../../../components/ui/Button";
import { TextArea } from "../../../components/ui/Field";
import { FormBody, FormPage, FormSection } from "../../../components/ui/FormPage";
import { ErrorState, Skeleton } from "../../../components/ui/States";
import { pageTitle } from "../../../lib/app.js";
import { courseUrl, defaultErrors } from "../../../lib/courses";
import { groupKey } from "../../../lib/programOutcomes";
import { useAddedFocus } from "../../../lib/useAddedFocus";
import { useApi } from "../../../lib/useApi";
import { useForm } from "../../../lib/useForm";

/** Boxes for the outcomes that one learning outcome supports, per program. */
function LinkBoxes({ number, groups, ids, onChange }) {
  return groups.map((group) => (
    <fieldset key={groupKey(group)} className="mt-3">
      <legend className="text-sm font-semibold text-ink-soft">LO{number} supports these outcomes of {group.id === null ? "general education" : group.code}</legend>
      <div className="mt-1 flex flex-wrap gap-2">
        {group.outcomes.map(({ id, code, description }) => (
          <label key={id} title={description} className="flex min-h-11 cursor-pointer items-center gap-2 rounded-full border border-line-strong px-4 font-semibold hover:bg-hover">
            <input type="checkbox" checked={ids.includes(id)} onChange={(e) => onChange(e.target.checked ? [...ids, id] : ids.filter((other) => other !== id))} className="size-5 accent-maroon" />
            {code}
          </label>
        ))}
      </div>
    </fieldset>
  ));
}

function DefaultsForm({ course }) {
  const navigate = useNavigate();
  const groups = course.available_outcomes;
  const form = useForm({
    initial: { outcomes: course.learning_outcomes.length > 0 ? course.learning_outcomes : [{ description: "", outcome_ids: [] }] },
    draftKey: `course/${course.id}/outcomes`,
    validate: ({ outcomes }) => defaultErrors(outcomes),
    send: async ({ outcomes }) => {
      await api.put(`/api/admin/courses/${course.id}/learning_outcomes`, {
        learning_outcomes: outcomes.map(({ description, outcome_ids }) => ({ description: description.trim(), outcome_ids })),
        saved_outcomes: course.learning_outcomes,
      });
      guard.allow();
      toast.success("Default outcomes saved");
      navigate(courseUrl(course), { replace: true });
    },
  });
  const guard = useLeaveGuard(form.isDirty);
  const { values: { outcomes }, errors, set } = form;
  const { listRef, addRef } = useAddedFocus(outcomes.length);

  const change = (index, part) => {
    set("outcomes", outcomes.map((old, i) => (i === index ? { ...old, ...part } : old)));
    set(`outcome${index}`, undefined);
  };
  const remove = (index) => {
    set("outcomes", outcomes.filter((_, i) => i !== index));
    outcomes.forEach((_, i) => set(`outcome${i}`, undefined));
  };

  return (
    <FormBody form={form} submitLabel="Save outcomes" cancelTo={courseUrl(course)}>
      <FormSection title="Learning outcomes" text="New classes start with these. The teacher can change them for the class.">
        <ol ref={listRef} className="space-y-7">
          {outcomes.map(({ description, outcome_ids }, index) => (
            <li key={index} className="flex items-start gap-2">
              <div className="min-w-0 flex-1">
                <TextArea label={`Learning outcome ${index + 1} (LO${index + 1})`} value={description} error={errors[`outcome${index}`]} onChange={(text) => change(index, { description: text })} />
                <LinkBoxes number={index + 1} groups={groups} ids={outcome_ids} onChange={(ids) => change(index, { outcome_ids: ids })} />
              </div>
              <IconButton icon={X} label={`Remove learning outcome ${index + 1}`} className="mt-8" onClick={() => remove(index)} />
            </li>
          ))}
        </ol>
        {outcomes.length === 0 && <p className="text-ink-soft">No default outcomes. Teachers type their own in each class.</p>}
        <Button ref={addRef} icon={Plus} onClick={() => set("outcomes", [...outcomes, { description: "", outcome_ids: [] }])}>Add outcome</Button>
      </FormSection>
      {groups.length === 0 ? (
        <FormSection title="Program outcomes" text="What the learning outcomes can support.">
          <p className="text-ink-soft">{course.is_ge ? "There are no GE outcomes yet." : "Link this course to a program with outcomes first."} You can add the links later.</p>
        </FormSection>
      ) : groups.map((group) => (
        <FormSection key={groupKey(group)} title={`Outcomes of ${group.id === null ? "GE" : group.code}`} text={group.name ?? ""}>
          <ul className="space-y-2">
            {group.outcomes.map(({ id, code, description }) => <li key={id} className="break-words"><strong className="font-semibold">{code}</strong> {description}</li>)}
          </ul>
        </FormSection>
      ))}
      {guard.dialog}
    </FormBody>
  );
}

export default function CourseOutcomesPage() {
  const { user } = useSession();
  const { courseId } = useParams();
  const canSee = isAdmin(user);
  const { data, error, isLoading, reload } = useApi(`admin/courses/${courseId}/outcomes`, () => (canSee ? api.get(`/api/admin/courses/${courseId}`) : null));

  useEffect(() => {
    if (canSee) document.title = pageTitle("Default outcomes");
  }, [canSee]);

  if (!canSee) return <NotFoundPage />;
  return (
    <FormPage title="Default outcomes" subtitle={data && `${data.code}, ${data.name ?? "no official name yet"}`}>
      {error && <ErrorState message={error.message} onRetry={reload} />}
      {isLoading && <div className="mt-10 space-y-4"><Skeleton count={4} className="h-16" label="Loading the course" /></div>}
      {data && <DefaultsForm key={data.id} course={data} />}
    </FormPage>
  );
}
