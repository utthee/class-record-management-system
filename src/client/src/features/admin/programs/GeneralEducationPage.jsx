import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../../api/client";
import BackLink from "../../../components/ui/BackLink";
import { ErrorState, Skeleton } from "../../../components/ui/States";
import { courseUrl } from "../../../lib/courses";
import { useApi } from "../../../lib/useApi";
import OutcomeManager from "./OutcomeManager";
import ProgramResults from "./ProgramResults";

/** General education (GE) has its own outcomes. Its courses are for the students of every program. */
export default function GeneralEducationPage() {
  const [version, setVersion] = useState(0);
  const { data, error, isLoading, reload } = useApi("admin/general-education", async () => {
    const [group, { programs }] = await Promise.all([api.get("/api/admin/general_education"), api.get("/api/admin/programs")]);
    return { group, programs: programs.filter(({ student_count }) => student_count > 0) };
  });

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="space-y-3"><Skeleton count={4} className="h-16" label="Loading general education" /></div>;

  const { group, programs } = data;
  return (
    <>
      <BackLink to="/admin/programs">All programs</BackLink>
      <h2 className="mt-2 text-2xl font-bold">General education (GE)</h2>
      <p className="mt-1 max-w-2xl text-ink-soft">GE has its own outcomes. Its courses are for the students of every program, so you don't have to link them to each one.</p>

      <OutcomeManager
        group={group}
        emptyText="There are no GE outcomes yet. Teachers of GE courses can link to them after you add them."
        onChanged={(changesResults) => {
          if (changesResults) setVersion(version + 1);
          return reload();
        }}
      />

      <section className="mt-10">
        <h3 className="text-xl font-bold">Courses</h3>
        {group.courses.length === 0 ? (
          <p className="mt-3 text-ink-soft">No course is general education yet. Open a course under <Link to="/admin/courses" className="font-semibold text-maroon underline">Courses</Link>, choose Edit, and mark it as general education.</p>
        ) : (
          <ul className="mt-2 divide-y divide-line">
            {group.courses.map((course) => (
              <li key={course.id}>
                <Link to={courseUrl(course)} className="flex min-h-12 items-center rounded-xl py-2 text-lg hover:bg-ground sm:px-2">
                  <span className="min-w-0 break-words"><strong className="font-semibold">{course.code}</strong> {course.name ?? "No official name yet"}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      <ProgramResults key={version} group={group} programs={programs} />
    </>
  );
}
