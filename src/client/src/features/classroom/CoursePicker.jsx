import { Check, Plus } from "lucide-react";
import { useId, useState } from "react";
import Button from "../../components/ui/Button";
import { TextField } from "../../components/ui/Field";
import SearchField from "../../components/ui/SearchField";
import { findCourses } from "../../lib/courses";

/** Enter in the search field would send the whole form. */
const submitNothing = (e) => e.key === "Enter" && e.preventDefault();

/** Chooses a course from the list, or adds one that is not in it. `onChoose` gets the course that was chosen. */
export default function CoursePicker({ courses, form, canRename, onChoose }) {
  const { values, field, set, errors } = form;
  const [isSearching, setIsSearching] = useState(false);
  const [search, setSearch] = useState("");
  const [wasChosen, setWasChosen] = useState(false); // so the cursor stays in this part of the form
  const id = useId();
  const course = courses.find((item) => item.id === values.courseId);

  const choose = (item) => {
    set("courseId", item.id);
    set("courseName", "");
    setIsSearching(false);
    setSearch("");
    setWasChosen(true);
    onChoose(item);
  };
  const setNew = (isNew) => () => {
    set("isNewCourse", isNew);
    set("courseId", null);
    set("courseCode", isNew ? search.trim() : "");
    set("courseName", "");
  };

  if (values.isNewCourse) {
    return (
      <>
        <div className="grid gap-5 sm:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
          <TextField label="Course code" maxLength={10} hint="For example, CCC101" autoFocus {...field("courseCode")} />
          <TextField label="Course name" maxLength={128} {...field("courseName")} />
        </div>
        <p className="text-ink-soft">Other teachers can use this course too. An administrator reviews it later. You can already use your class.</p>
        <Button onClick={setNew(false)}>Choose from the list</Button>
      </>
    );
  }

  if (course && !isSearching) {
    return (
      <>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-2xl bg-ground px-4 py-3">
          <p className="min-w-0 flex-1 text-lg break-words"><strong className="font-semibold">{course.code}</strong> {course.name ?? "No official name yet"}</p>
          <Button autoFocus={wasChosen} aria-label="Change course" onClick={() => setIsSearching(true)}>Change</Button>
        </div>
        {(canRename || course.name === null) && (
          <TextField
            label="Course name in this class"
            maxLength={128}
            placeholder={course.name ?? undefined}
            hint={course.name === null ? "Classes use different names for this course. An administrator still has to choose the official one" : "Only if this class uses another name than the course"}
            {...field("courseName")}
          />
        )}
      </>
    );
  }

  const { shown, more } = findCourses(courses, search);
  return (
    <>
      <div>
        <SearchField
          label="Find a course by code or name"
          value={search}
          onChange={setSearch}
          onKeyDown={submitNothing}
          autoFocus={isSearching}
          aria-invalid={errors.courseId ? true : undefined}
          aria-describedby={errors.courseId ? `${id}-error` : undefined}
        />
        {errors.courseId && <p id={`${id}-error`} className="mt-1.5 text-sm font-semibold text-bad">{errors.courseId}</p>}
      </div>
      {shown.length > 0 && (
        <ul aria-label="Courses" className="divide-y divide-line overflow-hidden rounded-xl border border-line-strong">
          {shown.map((item) => (
            <li key={item.id}>
              <button type="button" onClick={() => choose(item)} className="flex min-h-12 w-full items-center gap-3 px-4 py-2.5 text-left hover:bg-hover focus-visible:-outline-offset-3">
                <span className="min-w-0 flex-1 break-words"><strong className="font-semibold">{item.code}</strong> {item.name ?? "No official name yet"}</span>
                {item.id === values.courseId && <Check size={20} aria-label="Chosen" className="shrink-0 text-maroon" />}
              </button>
            </li>
          ))}
        </ul>
      )}
      <p role="status" className="text-ink-soft empty:hidden">
        {shown.length === 0 && (courses.length === 0 ? "There are no courses yet. Add the first one." : `No course matches “${search}”.`)}
        {more > 0 && `${more} more. Type a code or name to find them.`}
      </p>
      <div className="flex flex-wrap gap-3">
        <Button icon={Plus} onClick={setNew(true)}>Add a new course</Button>
        {course && <Button onClick={() => setIsSearching(false)}>Keep {course.code}</Button>}
      </div>
    </>
  );
}
