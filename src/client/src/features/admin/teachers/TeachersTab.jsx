import { Check, EllipsisVertical, IdCard, SearchX, ShieldCheck, ShieldOff, UserPlus, UserRoundCheck, UserRoundX, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { api } from "../../../api/client";
import { useSession } from "../../../app/sessionContext";
import Avatar from "../../../components/ui/Avatar";
import Button, { IconButton } from "../../../components/ui/Button";
import ConfirmDialog from "../../../components/ui/ConfirmDialog";
import Menu from "../../../components/ui/Menu";
import SearchField from "../../../components/ui/SearchField";
import { EmptyState, ErrorState, Skeleton } from "../../../components/ui/States";
import { cn } from "../../../lib/cn";
import { useApi } from "../../../lib/useApi";
import { AddTeacherDialog, TeacherDetailsDialog } from "./TeacherDialogs";

const heading = "border-b-2 border-maroon pb-2 text-2xl font-bold text-maroon";
const nameOf = ({ name, email }) => name ?? email;

/** What each confirmation says and does. `person` is the account. */
const ACTIONS = {
  approve: {
    title: (name) => `Approve ${name}?`,
    text: "They can use the app and create classes.",
    button: "Approve",
    done: "approved",
    change: ["status", { status: "active" }],
  },
  decline: {
    title: (name) => `Decline ${name}?`,
    text: "They can't use the app, also if they sign in again. You can approve them later.",
    button: "Decline",
    done: "declined",
    change: ["status", { status: "declined" }],
  },
  deactivate: {
    title: (name) => `Deactivate ${name}?`,
    text: "They lose access right away, and scores they have not saved are lost. Their classes and grades are kept.",
    button: "Deactivate",
    done: "deactivated",
    change: ["status", { status: "inactive" }],
  },
  reactivate: {
    title: (name) => `Reactivate ${name}?`,
    text: "They can sign in again and use their own classes.",
    button: "Reactivate",
    done: "reactivated",
    change: ["status", { status: "active" }],
  },
  makeAdmin: {
    title: (name) => `Make ${name} an admin?`,
    text: "Admins can manage teachers and programs, correct shared students, and see the change log. They only see totals of other teachers' classes, never names or scores.",
    button: "Make admin",
    done: "is an admin now",
    change: ["role", { role: "admin" }],
  },
  makeTeacher: {
    title: (name) => `Remove ${name} as admin?`,
    text: "They stay a teacher and keep their own classes.",
    button: "Remove as admin",
    done: "is a teacher now",
    change: ["role", { role: "teacher" }],
  },
};

function Label({ children, tone = "bg-ground text-ink-soft" }) {
  return <span className={cn("rounded-full px-3 py-1 text-sm font-semibold whitespace-nowrap", tone)}>{children}</span>;
}

function Person({ person, children }) {
  const names = nameOf(person).split(" ");
  return (
    <li className="flex items-center gap-4 py-3">
      <Avatar firstName={names[0]} lastName={names.length > 1 ? names.at(-1) : ""} className="size-12 text-base" />
      {children}
    </li>
  );
}

export default function TeachersTab() {
  const { user: me } = useSession();
  const [search, setSearch] = useState("");
  const [dialog, setDialog] = useState(null); // { name, person }
  const { data, error, isLoading, reload } = useApi("admin/users", async () => (await api.get("/api/admin/users")).users);

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="space-y-3"><Skeleton count={5} className="h-14" label="Loading teachers" /></div>;

  const close = () => setDialog(null);
  const finish = () => {
    close();
    reload();
  };
  const open = (name, person) => () => setDialog({ name, person });
  const waiting = data.filter(({ status }) => status === "waiting");
  const words = search.toLowerCase().split(/\s+/);
  const others = data.filter(({ status }) => status !== "waiting");
  const shown = others.filter((person) => {
    const text = [person.name, person.email, person.faculty_id, person.department].join(" ").toLowerCase();
    return words.every((word) => text.includes(word));
  });

  const menuFor = (person) => {
    const items = [{ label: "Edit details", icon: IdCard, onSelect: open("details", person) }];
    if (person.id === me.id) return items; // nobody changes their own role or status
    if (person.status === "active") {
      items.push(
        person.role === "admin"
          ? { label: "Remove as admin", icon: ShieldOff, onSelect: open("makeTeacher", person) }
          : { label: "Make admin", icon: ShieldCheck, onSelect: open("makeAdmin", person) },
        { label: "Deactivate", icon: UserRoundX, onSelect: open("deactivate", person), danger: true },
      );
    }
    if (person.status === "inactive") items.push({ label: "Reactivate", icon: UserRoundCheck, onSelect: open("reactivate", person) });
    if (person.status === "declined") items.push({ label: "Approve", icon: UserRoundCheck, onSelect: open("approve", person) });
    return items;
  };

  const action = ACTIONS[dialog?.name];
  return (
    <>
      {waiting.length > 0 && (
        <section className="mb-10">
          <h2 className={heading}>Waiting for approval <span className="text-lg font-semibold text-ink-soft">{waiting.length}</span></h2>
          <ul className="mt-1 divide-y divide-line">
            {waiting.map((person) => (
              <Person key={person.id} person={person}>
                <div className="flex min-w-0 flex-1 flex-col gap-3 sm:flex-row sm:items-center">
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-lg font-semibold">{nameOf(person)}</p>
                    <p className="truncate text-ink-soft">{person.email}</p>
                    {person.class_count > 0 && <p className="text-ink-soft">Already has {person.class_count} {person.class_count === 1 ? "class" : "classes"}</p>}
                  </div>
                  <div className="flex gap-2">
                    <Button icon={X} aria-label={`Decline ${nameOf(person)}`} onClick={open("decline", person)}>Decline</Button>
                    <Button variant="primary" icon={Check} aria-label={`Approve ${nameOf(person)}`} onClick={open("approve", person)}>Approve</Button>
                  </div>
                </div>
              </Person>
            ))}
          </ul>
        </section>
      )}

      <section>
        <h2 className={heading}>Teachers and admins <span className="text-lg font-semibold text-ink-soft">{others.length}</span></h2>
        <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:justify-between">
          <SearchField label="Search teachers" value={search} onChange={setSearch} className="sm:w-80" />
          <Button variant="primary" icon={UserPlus} onClick={open("add")}>Add teacher</Button>
        </div>
        {shown.length === 0 && <EmptyState icon={SearchX} title="No matches" text={`Nobody matches “${search}”.`} />}
        <ul className="mt-3 divide-y divide-line">
          {shown.map((person) => (
            <Person key={person.id} person={person}>
              <div className="min-w-0 flex-1 md:grid md:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_8.5rem] md:items-center md:gap-4">
                <div className="min-w-0">
                  <p className="truncate text-lg font-semibold">{nameOf(person)}{person.id === me.id && <span className="font-normal text-ink-soft"> (you)</span>}</p>
                  <p className="truncate text-ink-soft">{person.email}</p>
                </div>
                <div className="min-w-0 text-ink-soft">
                  <p className="truncate">{person.department ?? "No department"}</p>
                  <p className="truncate">{person.faculty_id ? `ID ${person.faculty_id}` : "No Faculty ID"}, {person.class_count} {person.class_count === 1 ? "class" : "classes"}</p>
                </div>
                <div className="mt-2 flex flex-wrap gap-2 md:mt-0 md:justify-end">
                  {person.role === "admin" && <Label tone="bg-maroon-tint text-maroon-deep">Admin</Label>}
                  {person.status === "inactive" && <Label>Deactivated</Label>}
                  {person.status === "declined" && <Label>Declined</Label>}
                </div>
              </div>
              <Menu trigger={<IconButton icon={EllipsisVertical} label={`Options for ${nameOf(person)}`} />} items={menuFor(person)} />
            </Person>
          ))}
        </ul>
      </section>

      {dialog?.name === "add" && <AddTeacherDialog onSaved={finish} onClose={close} />}
      {dialog?.name === "details" && <TeacherDetailsDialog person={dialog.person} onSaved={finish} onClose={close} />}
      {action && (
        <ConfirmDialog
          title={action.title(nameOf(dialog.person))}
          description={action.text}
          confirmLabel={action.button}
          workingLabel="Saving…"
          onConfirm={async () => {
            const [what, body] = action.change;
            await api.put(`/api/admin/users/${dialog.person.id}/${what}`, body);
            toast.success(`${nameOf(dialog.person)} ${action.done}`);
            finish();
          }}
          onClose={close}
        />
      )}
    </>
  );
}
