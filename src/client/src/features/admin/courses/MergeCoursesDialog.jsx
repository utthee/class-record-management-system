import { SearchX } from "lucide-react";
import { useState } from "react";
import { api } from "../../../api/client";
import Button from "../../../components/ui/Button";
import Dialog from "../../../components/ui/Dialog";
import { FormError } from "../../../components/ui/Field";
import SearchField from "../../../components/ui/SearchField";
import { EmptyState, ErrorState, Skeleton } from "../../../components/ui/States";
import { count } from "../../../lib/count";
import { classLine, findCourses, typeName } from "../../../lib/courses";
import { useApi } from "../../../lib/useApi";

const nameOf = ({ code, name }) => `${code}, ${name ?? "no official name yet"}`;

/** One kind of thing that moves. */
function Moves({ title, empty, children }) {
  return (
    <section className="mt-5">
      <h3 className="font-semibold">{title}</h3>
      {empty ? <p className="text-ink-soft">{empty}</p> : <ul className="mt-1 divide-y divide-line">{children}</ul>}
    </section>
  );
}

function ConfirmStep({ plan, onMerged, onBack, onClose }) {
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState("");
  const { duplicate, correct, classes, programs, learning_outcomes, blocked, problems } = plan;
  const merge = async () => {
    setIsSaving(true);
    setError("");
    try {
      await api.post("/api/admin/courses/merge", { duplicate_id: duplicate.id, correct_id: correct.id, token: plan.token });
      onMerged(correct);
    } catch (e) {
      setError(e.message);
      setIsSaving(false);
    }
  };
  return (
    <Dialog
      open
      onClose={onClose}
      title={blocked ? "These courses can't be merged yet" : "Merge these courses?"}
      footer={
        <>
          <Button onClick={onBack}>Back</Button>
          {blocked
            ? <Button variant="primary" onClick={onClose}>Done</Button>
            : <Button variant="primary" disabled={isSaving} onClick={merge}>{isSaving ? "Merging…" : "Merge courses"}</Button>}
        </>
      }
    >
      <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2">
        <dt className="text-ink-soft">Duplicate</dt><dd className="font-semibold break-words">{nameOf(duplicate)}</dd>
        <dt className="text-ink-soft">Keep</dt><dd className="font-semibold break-words">{nameOf(correct)}</dd>
      </dl>
      {blocked && (
        <div className="mt-5 rounded-xl bg-bad-tint px-4 py-3 text-bad">
          <p className="font-semibold">{blocked}</p>
          {problems.length > 0 && <ul className="mt-2 list-disc pl-5">{problems.map((text) => <li key={text} className="break-words">{text}</li>)}</ul>}
        </div>
      )}
      <Moves title={count(classes.length, "class", "classes")} empty={classes.length === 0 && "The duplicate has no class."}>
        {classes.map((item) => (
          <li key={item.id} className="py-2">
            <p className="font-semibold break-words">{item.course_name}</p>
            <p className="text-ink-soft">{classLine(item)}</p>
          </li>
        ))}
      </Moves>
      <Moves title={count(programs.length, "program link")} empty={programs.length === 0 && "The duplicate is in no program."}>
        {programs.map((link) => (
          <li key={link.id} className="py-2">
            <p className="font-semibold break-words">{link.code}, curriculum {link.curriculum_year}</p>
            <p className="text-ink-soft">{link.existing_type ? `${correct.code} has this one already, as ${typeName(link.existing_type)}. That one stays` : typeName(link.type)}</p>
          </li>
        ))}
      </Moves>
      <Moves title={count(learning_outcomes.length, "default outcome")} empty={learning_outcomes.length === 0 && "The duplicate has no default outcomes."}>
        {learning_outcomes.map((outcome) => (
          <li key={outcome.id} className="py-2">
            <p className="font-semibold break-words">{outcome.description}</p>
            <p className="text-ink-soft">
              {outcome.existing_id ? `${correct.code} has this one already. ${outcome.links ? `It also gets the links to ${outcome.links}` : "Nothing is added"}` : outcome.links ? `Linked to ${outcome.links}` : "Not linked yet"}
            </p>
          </li>
        ))}
      </Moves>
      {!blocked && (
        <>
          <p className="mt-5 text-ink-soft">
            All of this moves to {correct.code}, and {duplicate.code} is removed. Every class keeps its name, students, scores and grades. Its code will be {correct.code}. This can’t be undone.
          </p>
          {plan.changes_ge && (
            <p className="mt-3 font-semibold text-warn">
              {correct.is_ge ? `${correct.code} is general education and ${duplicate.code} is not, so these classes will also show the GE outcomes.` : `${duplicate.code} is general education and ${correct.code} is not, so these classes will only show GE outcomes that they are linked to already.`}
            </p>
          )}
        </>
      )}
      <div className="mt-4 empty:hidden"><FormError message={error} /></div>
    </Dialog>
  );
}

/** Moves everything of `duplicate` to the correct course. Shows it first, and asks. */
export default function MergeCoursesDialog({ duplicate, onMerged, onClose }) {
  const [search, setSearch] = useState("");
  const [plan, setPlan] = useState(null);
  const [error, setError] = useState("");
  const list = useApi("admin/courses/merge", async () => (await api.get("/api/courses")).courses.filter(({ id }) => id !== duplicate.id));
  const choose = async (course) => {
    setError("");
    try {
      setPlan(await api.post("/api/admin/courses/merge/preview", { duplicate_id: duplicate.id, correct_id: course.id }));
    } catch (e) {
      setError(e.message);
    }
  };
  if (plan) return <ConfirmStep plan={plan} onMerged={onMerged} onBack={() => setPlan(null)} onClose={onClose} />;

  const { shown, more } = findCourses(list.data ?? [], search);
  return (
    <Dialog
      open
      onClose={onClose}
      title={`Merge ${duplicate.code} into another course`}
      description={`Choose the correct course. ${duplicate.code} is the duplicate and will be removed. You see what moves first.`}
      footer={<Button onClick={onClose}>Cancel</Button>}
    >
      <SearchField label="Search courses" value={search} onChange={setSearch} className="mt-4" />
      {list.error && <ErrorState message={list.error.message} onRetry={list.reload} />}
      {list.isLoading && <div className="mt-3 space-y-2"><Skeleton count={3} className="h-14" label="Loading courses" /></div>}
      {list.data && shown.length === 0 && <EmptyState icon={SearchX} title="No matches" text="Check the code, or add the correct course first." as="h3" />}
      <ul className="mt-2 divide-y divide-line">
        {shown.map((course) => (
          <li key={course.id}>
            <button type="button" onClick={() => choose(course)} className="flex min-h-14 w-full cursor-pointer items-center rounded-xl px-2 py-2 text-left font-semibold break-words hover:bg-ground">{nameOf(course)}</button>
          </li>
        ))}
      </ul>
      {more > 0 && <p className="mt-2 text-ink-soft">{more} more. Type to find them.</p>}
      <div className="mt-4 empty:hidden"><FormError message={error} /></div>
    </Dialog>
  );
}
