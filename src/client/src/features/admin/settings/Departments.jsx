import { EllipsisVertical, Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { api } from "../../../api/client";
import Badge from "../../../components/ui/Badge";
import Button, { IconButton } from "../../../components/ui/Button";
import ConfirmDialog from "../../../components/ui/ConfirmDialog";
import { SelectField, TextField } from "../../../components/ui/Field";
import FormDialog from "../../../components/ui/FormDialog";
import Menu from "../../../components/ui/Menu";
import { ErrorState, Skeleton } from "../../../components/ui/States";
import { count } from "../../../lib/count";
import { useApi } from "../../../lib/useApi";
import { FieldError, required, useForm } from "../../../lib/useForm";

function CollegeDialog({ college, onSaved, onClose }) {
  const form = useForm({
    initial: { code: college?.code ?? "", name: college?.name ?? "" },
    validate: ({ code, name }) => ({ code: required(code, "Enter the code of the college"), name: required(name, "Enter the name of the college") }),
    send: async (values) => {
      try {
        await (college ? api.put(`/api/admin/colleges/${college.id}`, values) : api.post("/api/admin/colleges", values));
      } catch (error) {
        throw error.status === 409 ? new FieldError("code", error.message) : error;
      }
      onSaved(college ? "College saved" : "College added");
    },
  });
  return (
    <FormDialog title={college ? `Edit ${college.code}` : "Add college"} form={form} submitLabel={college ? "Save college" : "Add college"} sendingLabel="Saving…" onClose={onClose}>
      <TextField label="College code" maxLength={10} hint="For example, CCS" {...form.field("code")} />
      <TextField label="College name" maxLength={128} {...form.field("name")} />
    </FormDialog>
  );
}

function DepartmentDialog({ department, colleges, onSaved, onClose }) {
  const form = useForm({
    initial: { name: department?.name ?? "", college: String(department?.college_id ?? "") },
    validate: ({ name, college }) => ({ name: required(name, "Enter the name of the department"), college: college ? undefined : "Choose a college" }),
    send: async ({ name, college }) => {
      const body = { name, college_id: Number(college) };
      try {
        await (department ? api.put(`/api/admin/departments/${department.id}`, body) : api.post("/api/admin/departments", body));
      } catch (error) {
        throw error.status === 409 ? new FieldError("name", error.message) : error;
      }
      onSaved(department ? "Department saved" : "Department added");
    },
  });
  return (
    <FormDialog title={department ? "Edit department" : "Add department"} form={form} submitLabel={department ? "Save department" : "Add department"} sendingLabel="Saving…" onClose={onClose}>
      <TextField label="Department name" maxLength={128} {...form.field("name")} />
      <SelectField label="College" placeholder="Choose a college" options={colleges.map(({ id, code, name }) => ({ value: String(id), label: `${code}, ${name}` }))} {...form.field("college")} />
    </FormDialog>
  );
}

const NeedsReview = () => <Badge tone="bg-warn-tint text-warn">Needs review</Badge>;

const DELETE = {
  college: { text: "This only works while it has no departments and no programs.", path: "colleges", done: "College deleted" },
  department: { text: "This only works while no course, program or teacher belongs to it.", path: "departments", done: "Department deleted" },
};

export default function Departments() {
  const { data, error, isLoading, reload } = useApi("admin/departments", () => api.get("/api/admin/departments"));
  const [dialog, setDialog] = useState(null); // { name, what, item }

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="mt-4 space-y-3"><Skeleton count={3} className="h-14" label="Loading departments" /></div>;

  const { colleges, departments } = data;
  const close = () => setDialog(null);
  const finish = (message) => {
    toast.success(message);
    close();
    reload();
  };
  const menu = (what, item, label) => (
    <Menu
      trigger={<IconButton icon={EllipsisVertical} label={`Options for ${label}`} />}
      items={[
        { label: "Edit", icon: Pencil, onSelect: () => setDialog({ name: "edit", what, item }) },
        { label: "Delete", icon: Trash2, onSelect: () => setDialog({ name: "delete", what, item }), danger: true },
      ]}
    />
  );
  const list = (items) => (
    <ul className="divide-y divide-line">
      {items.map((item) => (
        <li key={item.id} className="flex min-h-14 items-center gap-4 py-2 pl-4">
          <div className="min-w-0 flex-1">
            <p className="font-semibold break-words">{item.name}</p>
            <p className="text-ink-soft">{count(item.course_count, "course")}, {count(item.teacher_count, "teacher")}</p>
          </div>
          {item.needs_review && <NeedsReview />}
          {menu("department", item, item.name)}
        </li>
      ))}
    </ul>
  );
  const withoutCollege = departments.filter(({ college_id }) => college_id === null);

  return (
    <>
      <div className="mt-5 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <p className="max-w-xl text-ink-soft">A course belongs to the department that offers it. A teacher from any department can teach it.</p>
        <div className="flex shrink-0 flex-wrap gap-3">
          <Button icon={Plus} onClick={() => setDialog({ name: "edit", what: "college" })}>Add college</Button>
          <Button variant="primary" icon={Plus} disabled={colleges.length === 0} onClick={() => setDialog({ name: "edit", what: "department" })}>Add department</Button>
        </div>
      </div>
      {colleges.length === 0 && <p className="mt-4 font-semibold">Add a college first. Then you can add its departments.</p>}
      {withoutCollege.length > 0 && (
        <section className="mt-6">
          <h3 className="text-lg font-bold text-warn">No college yet</h3>
          <p className="text-ink-soft">These come from the details of teachers. Edit them to choose their college.</p>
          {list(withoutCollege)}
        </section>
      )}
      {colleges.map((college) => (
        <section key={college.id} className="mt-6">
          <div className="flex items-center gap-4 border-b border-line-strong pb-1">
            <h3 className="min-w-0 flex-1 text-lg font-bold break-words">{college.code}, {college.name}</h3>
            {college.needs_review && <NeedsReview />}
            {menu("college", college, college.code)}
          </div>
          {college.department_count === 0 ? <p className="py-3 pl-4 text-ink-soft">No departments yet</p> : list(departments.filter(({ college_id }) => college_id === college.id))}
        </section>
      ))}

      {dialog?.name === "edit" && dialog.what === "college" && <CollegeDialog college={dialog.item} onSaved={finish} onClose={close} />}
      {dialog?.name === "edit" && dialog.what === "department" && <DepartmentDialog department={dialog.item} colleges={colleges} onSaved={finish} onClose={close} />}
      {dialog?.name === "delete" && (
        <ConfirmDialog
          title={`Delete ${dialog.item.code ?? dialog.item.name}?`}
          description={DELETE[dialog.what].text}
          confirmLabel={`Delete ${dialog.what}`}
          workingLabel="Deleting…"
          onConfirm={async () => {
            await api.delete(`/api/admin/${DELETE[dialog.what].path}/${dialog.item.id}`, {});
            finish(DELETE[dialog.what].done);
          }}
          onClose={close}
        />
      )}
    </>
  );
}
