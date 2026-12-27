import { BookOpen, LogOut } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useSession } from "../../app/sessionContext";
import { UserAvatar } from "../../app/UserAvatar";
import Button from "../../components/ui/Button";
import { SelectField } from "../../components/ui/Field";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import { pageTitle } from "../../lib/app.js";
import { classUrl, groupClassesByTerm } from "../../lib/classes";

export default function ProfilePage() {
  const { user, signOut, classes } = useSession();
  const [term, setTerm] = useState("all");

  useEffect(() => {
    document.title = pageTitle("Profile");
  }, []);

  const terms = groupClassesByTerm(classes.data ?? []);
  const shown = terms.filter(({ key }) => term === "all" || key === term);

  return (
    <div className="mx-auto max-w-5xl px-5 py-8 sm:px-10 sm:py-12">
      <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
        <UserAvatar className="size-24 text-3xl" />
        <div className="min-w-0 flex-1">
          <h1 className="text-3xl font-bold tracking-tight break-words sm:text-4xl">{user.name}</h1>
          <p className="mt-1 text-lg break-all text-ink-soft">{user.email}</p>
          {(user.faculty_id || user.department) && (
            <p className="mt-1 text-ink-soft">{[user.faculty_id && `Faculty ID ${user.faculty_id}`, user.department].filter(Boolean).join(", ")}</p>
          )}
        </div>
        <Button icon={LogOut} onClick={signOut}>Sign out</Button>
      </div>

      <section className="mt-12">
        <div className="flex flex-wrap items-end justify-between gap-4 border-b-2 border-maroon pb-4">
          <h2 className="text-2xl font-bold">Teaching load</h2>
          {terms.length > 0 && (
            <SelectField
              label="Term"
              value={term}
              onChange={setTerm}
              options={[{ value: "all", label: "All terms" }, ...terms.map(({ key }) => key)]}
              className="w-full sm:w-64"
            />
          )}
        </div>
        {classes.isLoading && <div className="mt-6 space-y-3"><Skeleton count={4} className="h-14" label="Loading classes" /></div>}
        {classes.error && <ErrorState message={classes.error.message} onRetry={classes.reload} />}
        {classes.data?.length === 0 && <EmptyState icon={BookOpen} title="No classes yet" text="Classes you create will be listed here." />}
        {shown.map(({ key, classes: items }) => (
          <div key={key} className="mt-8">
            <h3 className="font-semibold text-ink-soft">{key}</h3>
            <table className="mt-2 w-full text-left">
              <thead className="sr-only">
                <tr><th scope="col">Course</th><th scope="col">Section</th><th scope="col">Students</th></tr>
              </thead>
              <tbody className="divide-y divide-line">
                {items.map((item) => (
                  <tr key={classUrl(item)}>
                    <th scope="row" className="py-3 pr-4 font-normal">
                      <Link to={classUrl(item, "overview")} className="text-lg font-semibold underline-offset-4 hover:underline">{item.course_name}</Link>
                      <span className="block text-ink-soft">{item.course_code}<span className="sm:hidden">, section {item.section_code}</span></span>
                    </th>
                    <td className="hidden w-40 py-3 pr-4 sm:table-cell">Section {item.section_code}</td>
                    <td className="tabular w-32 py-3 text-right text-ink-soft">{item.student_count} {item.student_count === 1 ? "student" : "students"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      </section>
    </div>
  );
}
