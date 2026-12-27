import { BookOpen, ChevronRight, Plus, SearchX } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import Badge from "../../components/ui/Badge";
import Button from "../../components/ui/Button";
import SearchField from "../../components/ui/SearchField";
import Select from "../../components/ui/Select";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import { ATTENTION, courseUrl } from "../../lib/courses";
import { count } from "../../lib/programOutcomes";
import { useApi } from "../../lib/useApi";
import { CourseDialog } from "./CourseDialogs";

const heading = "border-b-2 border-maroon pb-2 text-2xl font-bold text-maroon";

export default function CoursesTab() {
  const navigate = useNavigate();
  // In the address, so the list is the same after going back from a course
  const [params, setParams] = useSearchParams();
  const search = params.get("search") ?? "";
  const show = params.get("show") === "attention" ? "attention" : "all";
  const [text, setText] = useState(search);
  const [isAdding, setIsAdding] = useState(false);
  const { data, error, isLoading, reload } = useApi(`admin/courses/${show}/${search}`, () =>
    api.get("/api/admin/courses", { search, ...(show === "attention" && { attention: true }) }));
  const [waiting, setWaiting] = useState(0);
  if (data && data.attention_count !== waiting) setWaiting(data.attention_count); // keep it while another list loads

  const change = (next) => {
    const values = { search, show, ...next };
    const used = Object.entries(values).filter(([name, value]) => value && !(name === "show" && value === "all"));
    setParams(Object.fromEntries(used), { replace: true });
  };
  // Search after a short pause, not on every letter
  useEffect(() => {
    if (text.trim() === search) return;
    const timer = setTimeout(() => change({ search: text.trim() }), 300);
    return () => clearTimeout(timer);
  });

  return (
    <section>
      <h2 className={heading}>Courses</h2>
      <p className="mt-3 max-w-2xl text-ink-soft">Teachers choose from these courses, or add a new one. Correct them here, link them to programs, and set the learning outcomes that new classes start with.</p>
      <div className="mt-5 flex flex-col gap-3 sm:flex-row">
        <SearchField label="Search courses" value={text} onChange={setText} className="sm:w-72" />
        <Select aria-label="Show" value={show} onChange={(value) => change({ show: value })} options={[{ value: "all", label: "All courses" }, { value: "attention", label: `Needs attention (${waiting})` }]} />
        <Button variant="primary" icon={Plus} className="sm:ml-auto" onClick={() => setIsAdding(true)}>Add course</Button>
      </div>

      {error && <ErrorState message={error.message} onRetry={reload} />}
      {isLoading && <div className="mt-5 space-y-3"><Skeleton count={5} className="h-14" label="Loading courses" /></div>}
      {data?.courses.length === 0 && (search
        ? <EmptyState icon={SearchX} title="No matches" text={`No course matches “${search}”.`} as="h3" />
        : <EmptyState icon={BookOpen} title={show === "attention" ? "Nothing to check" : "No courses yet"} text={show === "attention" ? "Every course is set up." : "Add the first course."} as="h3" />)}
      <ul className="mt-3 divide-y divide-line">
        {data?.courses.map((course) => (
          <li key={course.id}>
            <Link to={courseUrl(course)} className="flex items-center gap-4 rounded-xl py-3 hover:bg-ground sm:px-2">
              <span className="min-w-0 flex-1 sm:flex sm:items-center sm:gap-4">
                <span className="block min-w-0 flex-1">
                  <span className="block text-lg font-semibold break-words">{course.code}, {course.name ?? "no official name yet"}</span>
                  <span className="block text-ink-soft">{course.department ?? "No department"}, {count(course.class_count, "class", "classes")}</span>
                </span>
                <span className="flex flex-wrap gap-2 max-sm:mt-2 max-sm:empty:hidden sm:max-w-64 sm:justify-end">
                  {course.is_ge && <Badge>GE</Badge>}
                  {course.attention.map((reason) => <Badge key={reason} tone="bg-warn-tint text-warn">{ATTENTION[reason]}</Badge>)}
                </span>
              </span>
              <ChevronRight size={22} aria-hidden="true" className="shrink-0 text-ink-soft" />
            </Link>
          </li>
        ))}
      </ul>
      {data?.has_more && <p className="mt-4 text-ink-soft">Only the first {data.courses.length} are shown. Search to find the others.</p>}

      {isAdding && (
        <CourseDialog
          onSaved={(id) => {
            toast.success("Course added");
            navigate(courseUrl({ id }));
          }}
          onClose={() => setIsAdding(false)}
        />
      )}
    </section>
  );
}
