import { EllipsisVertical, Merge, NotebookPen, Pencil, Plus, SearchX, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import Badge from "../../components/ui/Badge";
import Button, { IconButton } from "../../components/ui/Button";
import ConfirmDialog from "../../components/ui/ConfirmDialog";
import Menu from "../../components/ui/Menu";
import SearchField from "../../components/ui/SearchField";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import TabPage, { Centered } from "../../components/ui/TabPage";
import TypeIcon from "../../components/ui/TypeIcon";
import { countingName, examsIn, forAssessments, groupByCategory, percent, shareText } from "../../lib/assessments";
import { longDate } from "../../lib/dates";
import { classApi, classUrl } from "../../lib/classes";
import { count } from "../../lib/count";
import { finalGrade, INCOMPLETE } from "../../lib/labels";
import { useApi } from "../../lib/useApi";
import { useClass } from "../classes/useClass";
import AssessmentDialog from "./AssessmentDialog";
import MergeCategoriesDialog from "./MergeCategoriesDialog";
import WeightNotice from "./WeightNotice";

function matches(item, category, search) {
  const text = [item.title, item.type, item.description, longDate(item.date_given), category.name, shareText(item), item.max_score];
  return text.join(" ").toLowerCase().includes(search.trim().toLowerCase());
}

function Assessment({ item, codes, onEdit, onDelete }) {
  return (
    <li className="flex items-start gap-4 py-4 sm:items-center">
      <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-(--cover) text-white">
        <TypeIcon type={item.type} />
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
        <p className="tabular ml-5 inline-block sm:ml-0 sm:text-right">
          {item.is_counted ? <><strong className="font-semibold">{shareText(item)}</strong> of grade</> : <Badge>Not counted</Badge>}
        </p>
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

function Category({ group, size, isSearching, codesOf, onAdd, onMerge, onEditCategories, onEdit, onDelete }) {
  const { category, items } = group;
  const isWaiting = !items.some(({ is_counted }) => is_counted);
  const exams = examsIn(items).length;
  return (
    <section className="mt-8">
      <div className="flex items-end gap-2 border-b-2 border-(--cover) pb-2">
        <div className="min-w-0 flex-1 sm:flex sm:items-baseline sm:justify-between sm:gap-6">
          <h2 className="text-2xl leading-tight font-bold wrap-anywhere text-(--cover)">{category.name}</h2>
          <p className="tabular shrink-0 text-ink-soft">
            <strong className="font-semibold text-ink">{percent(category.weight)}</strong> of grade, {countingName(category).toLowerCase()}
          </p>
        </div>
        <Menu
          trigger={<IconButton icon={EllipsisVertical} label={`Options for the category ${category.name}`} className="-my-1.5" />}
          items={[
            ...(category.is_attendance ? [] : [{ label: "Add assessment here", icon: Plus, onSelect: () => onAdd(category) }]),
            ...(size > 1 && !category.is_attendance ? [{ label: "Merge other categories into this", icon: Merge, onSelect: () => onMerge(category) }] : []),
            { label: "Edit categories", icon: Pencil, onSelect: onEditCategories },
          ]}
        />
      </div>
      {category.is_attendance && (
        <p className="pt-3 text-ink-soft">
          Its result is the attendance rate. <Link to="../attendance" relative="path" className="font-semibold text-maroon underline underline-offset-4">Open Attendance</Link>
        </p>
      )}
      {isWaiting && !isSearching && !category.is_attendance && (
        <p className="pt-3 text-ink-soft">
          {items.length === 0 ? "No assessments yet." : "Nothing in here counts yet."} Until it has scored work, it is left out and every {finalGrade} is {INCOMPLETE}.
        </p>
      )}
      {exams > 1 && !isSearching && (
        <p className="pt-3 text-ink-soft">
          This category has {count(exams, "exam")}. If they need different weights, such as a midterm and a final, give each its own category.
        </p>
      )}
      <ul className="divide-y divide-line">
        {items.map((item) => <Assessment key={item.id} item={item} codes={codesOf(item)} onEdit={onEdit} onDelete={onDelete} />)}
      </ul>
    </section>
  );
}

export default function ClassworkTab() {
  const navigate = useNavigate();
  const { classInfo } = useClass();
  const [editing, setEditing] = useState(null); // { item } for an assessment, or { categoryId } for a new one
  const [merging, setMerging] = useState(null); // a category
  const [deleting, setDeleting] = useState(null);
  const [search, setSearch] = useState("");
  const { data, error, isLoading, reload } = useApi(classUrl(classInfo, "classwork"), () =>
    api.get(classApi(classInfo, "assessments")),
  );

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <TabPage><div className="space-y-4"><Skeleton count={5} className="h-20" /></div></TabPage>;

  const finish = () => {
    setEditing(null);
    setDeleting(null);
    setMerging(null);
    reload();
  };
  const dialogs = (
    <>
      {editing && (
        <AssessmentDialog
          classInfo={classInfo}
          item={editing.item ?? null}
          categoryId={editing.categoryId}
          assessments={data.assessments}
          categories={forAssessments(data.categories)}
          learningOutcomes={data.learning_outcomes}
          onSaved={finish}
          onClose={() => setEditing(null)}
        />
      )}
      {merging && <MergeCategoriesDialog classInfo={classInfo} category={merging} categories={forAssessments(data.categories)} onSaved={finish} onClose={() => setMerging(null)} />}
      {deleting && (
        <ConfirmDialog
          title={`Delete ${deleting.title}?`}
          description="Every student's score for it will be deleted too. This can't be undone."
          confirmLabel="Delete assessment"
          workingLabel="Deleting…"
          onConfirm={async () => {
            await api.delete(classApi(classInfo, `assessments/${deleting.id}`));
            toast.success("Assessment deleted");
            finish();
          }}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  );

  const editCategories = () => navigate(classUrl(classInfo, "categories"));
  if (data.assessments.length === 0) {
    return (
      <>
        <EmptyState
          icon={NotebookPen}
          title="No classwork yet"
          text={`This class is graded with ${data.categories.map(({ name, weight }) => `${name} ${percent(weight)}`).join(", ")}. You can change that anytime.`}
          action={
            <div className="flex flex-wrap justify-center gap-3">
              <Button onClick={editCategories}>Edit categories</Button>
              <Button variant="primary" icon={Plus} onClick={() => setEditing({})}>Add assessment</Button>
            </div>
          }
        />
        {dialogs}
      </>
    );
  }

  const codesOf = ({ learning_outcome_ids }) => data.learning_outcomes.filter(({ id }) => learning_outcome_ids?.includes(id)).map(({ code }) => code);
  const isSearching = search.trim() !== "";
  const groups = groupByCategory(data, { showsEmpty: true })
    .map(({ category, items }) => ({ category, items: items.filter((item) => matches(item, category, search)) }))
    .filter(({ items }) => !isSearching || items.length > 0);
  return (
    <TabPage isWide>
      <div className="flex flex-col gap-3 sm:flex-row sm:justify-between">
        <SearchField label="Search classwork" value={search} onChange={setSearch} className="sm:w-80" />
        <div className="flex flex-col gap-3 sm:flex-row">
          <Button onClick={editCategories}>Edit categories</Button>
          <Button variant="primary" icon={Plus} onClick={() => setEditing({})}>Add assessment</Button>
        </div>
      </div>
      <Centered>
        <div className="mt-5 empty:hidden"><WeightNotice classInfo={classInfo} categories={data.categories} hasButton={false} /></div>

        {groups.length === 0 && <EmptyState icon={SearchX} title="No matches" text={`Nothing in this class matches “${search}”.`} />}
        {groups.map((group) => (
          <Category
            key={group.category.id}
            group={group}
            size={forAssessments(data.categories).length}
            isSearching={isSearching}
            codesOf={codesOf}
            onAdd={({ id }) => setEditing({ categoryId: id })}
            onMerge={setMerging}
            onEditCategories={editCategories}
            onEdit={(item) => setEditing({ item })}
            onDelete={setDeleting}
          />
        ))}
      </Centered>
      {dialogs}
    </TabPage>
  );
}
