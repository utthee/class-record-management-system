import { CircleCheck } from "lucide-react";
import { useState } from "react";
import { api } from "../../api/client";
import Button from "../../components/ui/Button";
import Dialog from "../../components/ui/Dialog";
import { FormError } from "../../components/ui/Field";
import { classApi } from "../../lib/classes";

const keyOf = ({ studentId, title }) => `${studentId}\n${title}`;

/**
 * Old zeros may be missing scores, because the app used to save both as 0. The
 * teacher decides for each one. `items` is a list of { studentId, title, enrollment_id, assessment_id }.
 */
export default function ReviewZerosDialog({ classInfo, items, nameOf, onClose }) {
  const [waiting, setWaiting] = useState(items);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState("");
  const titles = [...new Set(waiting.map(({ title }) => title))];
  const close = () => !isSaving && onClose(waiting.length < items.length);

  const answer = async (choice, chosen) => {
    setIsSaving(true);
    setError("");
    try {
      await api.post(classApi(classInfo, "scores/review"), {
        answer: choice,
        items: chosen.map(({ enrollment_id, assessment_id }) => ({ enrollment_id, assessment_id })),
      });
      const done = new Set(chosen.map(keyOf));
      setWaiting((list) => list.filter((item) => !done.has(keyOf(item))));
    } catch (e) {
      setError(e.message);
    }
    setIsSaving(false);
  };

  const small = "text-sm";
  return (
    <Dialog
      open
      onClose={close}
      title="Review old zeros"
      description="The app used to save a missing score as 0. Keep the real zeros, and mark the others as missing so they are left out of the grade. Until then, they count as 0."
      footer={<Button variant="primary" onClick={close}>Done</Button>}
    >
      <div className="mt-4 empty:hidden"><FormError message={error} /></div>
      {waiting.length === 0 && (
        <p role="status" className="mt-5 flex items-center gap-3 rounded-xl bg-good-tint px-4 py-3 font-semibold text-good">
          <CircleCheck size={22} aria-hidden="true" /> Every old zero is reviewed.
        </p>
      )}
      {titles.map((title) => {
        const group = waiting.filter((item) => item.title === title);
        return (
          <section key={title} aria-label={title} className="mt-6">
            <h3 className="text-lg font-bold">{title}</h3>
            {group.length > 1 && (
              <div className="mt-2 flex flex-wrap gap-2">
                <Button className={small} disabled={isSaving} onClick={() => answer("keep", group)}>Keep all {group.length} as 0</Button>
                <Button className={small} disabled={isSaving} onClick={() => answer("missing", group)}>Mark all {group.length} as missing</Button>
              </div>
            )}
            <ul className="mt-2 divide-y divide-line">
              {group.map((item) => {
                const name = nameOf(item.studentId);
                return (
                  <li key={item.studentId} className="flex flex-wrap items-center gap-2 py-2">
                    <span className="basis-full font-medium sm:min-w-40 sm:flex-1 sm:basis-0">{name}</span>
                    <Button className={small} disabled={isSaving} aria-label={`Keep 0 for ${name}, ${title}`} onClick={() => answer("keep", [item])}>Keep 0</Button>
                    <Button className={small} disabled={isSaving} aria-label={`Mark ${name}, ${title} as missing`} onClick={() => answer("missing", [item])}>Mark as missing</Button>
                  </li>
                );
              })}
            </ul>
          </section>
        );
      })}
    </Dialog>
  );
}
