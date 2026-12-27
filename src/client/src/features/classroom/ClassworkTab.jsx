import { EllipsisVertical, NotebookPen, Pencil, Plus, SearchX, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { api } from "../../api/client";
import Button, { IconButton } from "../../components/ui/Button";
import ConfirmDialog from "../../components/ui/ConfirmDialog";
import Menu from "../../components/ui/Menu";
import SearchField from "../../components/ui/SearchField";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import TypeIcon from "../../components/ui/TypeIcon";
import { groupByType, longDate, percent } from "../../lib/assessments";
import { classApi, classUrl } from "../../lib/classes";
import { useApi } from "../../lib/useApi";
import AssessmentDialog from "./AssessmentDialog";
import { useClass } from "./useClass";
import WeightNotice from "./WeightNotice";

function matches(item, search) {
  const text = [item.title, item.type, item.description, longDate(item.date_given), percent(item.weight), item.max_score];
  return text.join(" ").toLowerCase().includes(search.trim().toLowerCase());
}

function Assessment({ item, codes, type, onEdit, onDelete }) {
  return (
    <li className="flex items-start gap-4 py-4 sm:items-center">
      <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-(--cover) text-white">
        <TypeIcon type={type} />
      </span>
      <div className="min-w-0 flex-1 sm:grid sm:grid-cols-[minmax(0,1fr)_7rem_7rem] sm:items-center sm:gap-4">
        <div className="min-w-0">
          <h3 className="text-lg leading-snug font-semibold">{item.title}</h3>
          <p className="text-ink-soft">{item.description}</p>
          <p className="mt-0.5 text-sm text-ink-soft">
            {longDate(item.date_given)}
            {codes.length > 0 && `, for ${codes.map((code) => `LO${code}`).join(", ")}`}
          </p>
        </div>
        <p className="tabular mt-1 inline-block sm:mt-0 sm:text-right"><strong className="font-semibold">{item.max_score}</strong> points</p>
        <p className="tabular ml-5 inline-block sm:ml-0 sm:text-right"><strong className="font-semibold">{percent(item.weight)}</strong> of grade</p>
      </div>
      <Menu
        trigger={<IconButton icon={EllipsisVertical} label={`Options for ${item.title}`} />}
        items={[
          { label: "Edit", icon: Pencil, onSelect: () => onEdit(item) },
          { label: "Delete", icon: Trash2, onSelect: () => onDelete(item), danger: true },
        ]}
      />
    </li>
  );
}

export default function ClassworkTab() {
  const { section } = useClass();
  const [editing, setEditing] = useState(null); // an assessment, or "new"
  const [deleting, setDeleting] = useState(null);
  const [search, setSearch] = useState("");
  const { data, error, isLoading, reload } = useApi(classUrl(section, "classwork"), () =>
    api.get(classApi(section, "assessments")),
  );

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="mx-auto max-w-5xl space-y-4 p-6 sm:p-10"><Skeleton count={5} className="h-20" /></div>;

  const finish = () => {
    setEditing(null);
    setDeleting(null);
    reload();
  };
  const dialogs = (
    <>
      {editing && (
        <AssessmentDialog
          section={section}
          item={editing === "new" ? null : editing}
          assessments={data.assessments}
          learningOutcomes={data.learning_outcomes}
          onSaved={finish}
          onClose={() => setEditing(null)}
        />
      )}
      {deleting && (
        <ConfirmDialog
          title={`Delete ${deleting.title}?`}
          description="Every student's score for it will be deleted too. This can't be undone."
          confirmLabel="Delete assessment"
          workingLabel="Deleting…"
          onConfirm={async () => {
            await api.delete(classApi(section, `assessments/${deleting.id}`));
            toast.success("Assessment deleted");
            finish();
          }}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  );

  if (data.assessments.length === 0) {
    return (
      <>
        <EmptyState
          icon={NotebookPen}
          title="No classwork yet"
          text="Add an exam, quiz, or activity. It becomes a column in Grades."
          action={<Button variant="primary" icon={Plus} onClick={() => setEditing("new")}>Add assessment</Button>}
        />
        {dialogs}
      </>
    );
  }

  const codesOf = ({ learning_outcome_ids }) => data.learning_outcomes.filter(({ id }) => learning_outcome_ids?.includes(id)).map(({ code }) => code);
  const groups = groupByType(data.assessments.filter((item) => matches(item, search)));
  return (
    <div className="mx-auto max-w-5xl px-5 py-6 sm:px-10 sm:py-8">
      <div className="flex flex-col gap-3 sm:flex-row sm:justify-between">
        <SearchField label="Search classwork" value={search} onChange={setSearch} className="sm:w-80" />
        <Button variant="primary" icon={Plus} onClick={() => setEditing("new")}>Add assessment</Button>
      </div>
      <div className="mt-5"><WeightNotice assessments={data.assessments} /></div>

      {groups.length === 0 && <EmptyState icon={SearchX} title="No matches" text={`Nothing in this class matches “${search}”.`} />}
      {groups.map(({ name, plural, items }) => (
        <section key={name} className="mt-8">
          <h2 className="border-b-2 border-(--cover) pb-2 text-2xl font-bold text-(--cover)">{plural}</h2>
          <ul className="divide-y divide-line">
            {items.map((item) => <Assessment key={item.id} item={item} codes={codesOf(item)} type={name} onEdit={setEditing} onDelete={setDeleting} />)}
          </ul>
        </section>
      ))}
      {dialogs}
    </div>
  );
}
