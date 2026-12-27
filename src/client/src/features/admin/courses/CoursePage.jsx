import { Check, EllipsisVertical, Merge, Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../../api/client";
import BackLink from "../../../components/ui/BackLink";
import Badge from "../../../components/ui/Badge";
import Button, { IconButton } from "../../../components/ui/Button";
import ConfirmDialog from "../../../components/ui/ConfirmDialog";
import Menu from "../../../components/ui/Menu";
import Notice from "../../../components/ui/Notice";
import { ErrorState, Skeleton } from "../../../components/ui/States";
import { count } from "../../../lib/count";
import { classLine, courseUrl, linkedOutcomes, typeName } from "../../../lib/courses";
import { useApi } from "../../../lib/useApi";
import SourceLink from "../catalog/SourceLink";
import { CourseDialog, ProgramLinkDialog } from "./CourseDialogs";
import MergeCoursesDialog from "./MergeCoursesDialog";

const heading = "text-xl font-bold";

/** Programs that are probably right for this course. Nothing is linked until an admin confirms it. */
function Suggestions({ programs, onConfirm }) {
  const reasons = ({ link_count, student_count }) => [
    link_count > 0 && `its outcomes are already linked in ${link_count === 1 ? "1 place" : `${link_count} places`} in classes`,
    student_count > 0 && `${count(student_count, "student")} of it ${student_count === 1 ? "is" : "are"} in the classes`,
  ].filter(Boolean).join(", and ");
  return (
    <div className="mt-5 rounded-2xl bg-ground px-4 py-4 sm:px-5">
      <h4 className="font-bold">Suggested programs</h4>
      <p className="text-ink-soft">Check each one. Nothing is linked until you confirm it.</p>
      <ul className="mt-2 divide-y divide-line">
        {programs.map((program) => (
          <li key={program.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3">
            <p className="min-w-48 flex-1 break-words"><strong className="font-semibold">{program.code}</strong>{program.name && `, ${program.name}`}<span className="block text-ink-soft">Because {reasons(program)}</span></p>
            <Button icon={Check} aria-label={`Confirm ${program.code}`} onClick={() => onConfirm(program)}>Confirm</Button>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Classes that use another name than the course. */
function OtherNames({ course, onUse }) {
  return (
    <section className="mt-10">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className={heading}>Classes with another name</h3>
        {course.name !== null && course.other_names.length > 1 && <Button onClick={() => onUse(course.other_names)}>Use the course name in all</Button>}
      </div>
      <p className="mt-1 max-w-2xl text-ink-soft">
        These classes keep their own name until you change it. {course.name === null && "Edit the course first, to choose its official name."}
      </p>
      <ul className="mt-2 divide-y divide-line">
        {course.other_names.map((item) => (
          <li key={item.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3">
            <div className="min-w-48 flex-1">
              <p className="text-lg font-semibold break-words">{item.course_name}</p>
              <p className="text-ink-soft">{classLine(item)}</p>
            </div>
            {course.name !== null && <Button aria-label={`Use the course name in section ${item.section_code}`} onClick={() => onUse([item])}>Use the course name</Button>}
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function CoursePage() {
  const { courseId } = useParams();
  const navigate = useNavigate();
  const [dialog, setDialog] = useState(null); // { name, link, program, classes }
  const { data, error, isLoading, reload } = useApi(`admin/courses/${courseId}`, async () => {
    const [course, { programs }] = await Promise.all([api.get(`/api/admin/courses/${courseId}`), api.get("/api/admin/programs")]);
    return { course, programs };
  });

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="space-y-3"><Skeleton count={4} className="h-16" label="Loading the course" /></div>;

  const { course, programs } = data;
  const close = () => setDialog(null);
  const finish = (message) => {
    toast.success(message);
    close();
    reload();
  };
  const markReviewed = async () => {
    try {
      const { code, name, department_id, is_ge } = course;
      await api.put(`/api/admin/courses/${course.id}`, { code, name, department_id, is_ge });
      toast.success("Course reviewed");
    } catch (e) {
      toast.error(e.message);
    }
    reload();
  };
  const names = [...new Set(course.other_names.map(({ course_name }) => course_name))];
  const edit = () => setDialog({ name: "edit" });
  const needs = (reason) => course.attention.includes(reason);

  return (
    <>
      <BackLink to="/admin/courses">All courses</BackLink>
      <div className="mt-2 flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <h2 className="text-2xl font-bold break-words">{course.code}, {course.name ?? "no official name yet"}</h2>
          <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-ink-soft">
            {course.is_ge && <Badge>General education</Badge>}
            <span>{course.department ?? "No department"}, {count(course.class_count, "class", "classes")}</span>
            <SourceLink url={course.source} />
          </p>
        </div>
        <Menu
          trigger={<IconButton icon={EllipsisVertical} label={`Options for ${course.code}`} />}
          items={[
            { label: "Edit", icon: Pencil, onSelect: edit },
            { label: "Merge into another course", icon: Merge, onSelect: () => setDialog({ name: "merge" }) },
            { label: "Delete course", icon: Trash2, onSelect: () => setDialog({ name: "delete" }), danger: true },
          ]}
        />
      </div>

      <div className="mt-6 space-y-3 empty:hidden">
        {needs("review") && (course.name === null ? (
          <Notice title="This course has no official name yet." action={<Button onClick={edit}>Choose the name</Button>}>Classes used different names for {course.code}.</Notice>
        ) : (
          <Notice title="This course needs a review." action={<div className="flex flex-wrap gap-2"><Button onClick={edit}>Edit</Button><Button icon={Check} onClick={markReviewed}>It is correct</Button></div>}>Check its code, name and department. Classes can already use it.</Notice>
        ))}
        {needs("setup") && <Notice title="This course needs setup.">Link it to at least one program, or edit it and mark it as general education. Until then, its classes only show the program outcomes that they were linked to already.</Notice>}
        {needs("swapped") && (
          <Notice title="A code and a section may be swapped." list={course.swapped_classes.map((item) => `${item.course_code} is the course and ${item.section_code} is the section: ${classLine(item)}`)}>
            Nothing was changed. The teacher can correct the class with Edit class, if it is wrong.
          </Notice>
        )}
      </div>

      <section className="mt-10">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className={heading}>Programs</h3>
          <Button icon={Plus} onClick={() => setDialog({ name: "link" })}>Link a program</Button>
        </div>
        {course.is_ge && <p className="mt-1 max-w-2xl text-ink-soft">A general education course is for the students of every program already. Only link it if it also supports the outcomes of a program.</p>}
        {course.programs.length === 0 && !course.is_ge && <p className="mt-2 text-ink-soft">Not linked to any program yet.</p>}
        <ul className="mt-2 divide-y divide-line">
          {course.programs.map((link) => (
            <li key={link.id} className="flex items-center gap-4 py-3">
              <div className="min-w-0 flex-1">
                <p className="text-lg font-semibold break-words">{link.code}{link.name && `, ${link.name}`}</p>
                <p className="text-ink-soft">{typeName(link.type)}, curriculum {link.curriculum_year}{link.needs_review && ". Imported, needs review"}</p>
              </div>
              <Menu
                trigger={<IconButton icon={EllipsisVertical} label={`Options for ${link.code}, ${link.curriculum_year}`} />}
                items={[
                  { label: "Edit", icon: Pencil, onSelect: () => setDialog({ name: "link", link }) },
                  { label: "Remove link", icon: Trash2, onSelect: () => setDialog({ name: "unlink", link }), danger: true },
                ]}
              />
            </li>
          ))}
        </ul>
        {course.suggested_programs.length > 0 && <Suggestions programs={course.suggested_programs} onConfirm={(program) => setDialog({ name: "link", program })} />}
      </section>

      <section className="mt-10">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className={heading}>Default learning outcomes</h3>
          <Button icon={Pencil} onClick={() => navigate(courseUrl(course, "/outcomes"))}>{course.learning_outcomes.length === 0 ? "Add outcomes" : "Edit outcomes"}</Button>
        </div>
        <p className="mt-1 max-w-2xl text-ink-soft">New classes of this course start with these, together with their links. Classes that exist already do not change.</p>
        <ol className="mt-2 divide-y divide-line">
          {course.learning_outcomes.map(({ description, outcome_ids }, index) => (
            <li key={description} className="py-3">
              <p className="text-lg break-words"><strong className="font-semibold">LO{index + 1}</strong> {description}</p>
              <p className="text-ink-soft">{linkedOutcomes(course.available_outcomes, outcome_ids)}</p>
            </li>
          ))}
        </ol>
      </section>

      {course.other_names.length > 0 && <OtherNames course={course} onUse={(classes) => setDialog({ name: "names", classes })} />}

      {dialog?.name === "edit" && <CourseDialog course={course} names={names} onSaved={() => finish("Course saved")} onClose={close} />}
      {dialog?.name === "merge" && (
        <MergeCoursesDialog
          duplicate={course}
          onMerged={(correct) => {
            toast.success(`${course.code} merged into ${correct.code}`);
            close(); // the page of the other course is the same component
            navigate(courseUrl(correct), { replace: true });
          }}
          onClose={close}
        />
      )}
      {dialog?.name === "link" && (
        <ProgramLinkDialog course={course} link={dialog.link} suggested={dialog.program} programs={programs} onSaved={finish} onClose={close} />
      )}
      {dialog?.name === "unlink" && (
        <ConfirmDialog
          title={`Remove ${dialog.link.code} from ${course.code}?`}
          description="Links that teachers already made in their classes are kept, and still count."
          confirmLabel="Remove link"
          workingLabel="Removing…"
          onConfirm={async () => {
            await api.delete(`/api/admin/courses/${course.id}/programs/${dialog.link.id}`, {});
            finish("Link removed");
          }}
          onClose={close}
        />
      )}
      {dialog?.name === "names" && (
        <ConfirmDialog
          title={dialog.classes.length === 1 ? `Rename section ${dialog.classes[0].section_code}?` : `Rename ${dialog.classes.length} classes?`}
          description={`${dialog.classes.length === 1 ? "The class" : "They"} will be shown as “${course.name}”. Scores and grades do not change.`}
          confirmLabel="Use the course name"
          workingLabel="Saving…"
          onConfirm={async () => {
            await api.put(`/api/admin/courses/${course.id}/class_names`, { class_ids: dialog.classes.map(({ id }) => id) });
            finish("Course name used");
          }}
          onClose={close}
        />
      )}
      {dialog?.name === "delete" && (
        <ConfirmDialog
          title={`Delete ${course.code}?`}
          description="Its links to programs and its default outcomes are deleted too. This only works while no class uses the course."
          confirmLabel="Delete course"
          workingLabel="Deleting…"
          onConfirm={async () => {
            await api.delete(`/api/admin/courses/${course.id}`, {});
            toast.success("Course deleted");
            navigate("/admin/courses");
          }}
          onClose={close}
        />
      )}
    </>
  );
}
