import { Check, EllipsisVertical, GitMerge, Pencil } from "lucide-react";
import { toast } from "sonner";
import { api } from "../../../api/client";
import Avatar from "../../../components/ui/Avatar";
import Button, { IconButton } from "../../../components/ui/Button";
import Menu from "../../../components/ui/Menu";
import { shortDate } from "../../../lib/dates";

/** Students that teachers added. They can already be graded. */
export default function StudentReviewList({ data, onCorrect, onMerge, onReviewed }) {
  const approve = async (student) => {
    try {
      await api.put(`/api/admin/students/${student.id}/review`, student);
      toast.success(`${student.first_name} ${student.last_name} reviewed`);
    } catch (error) {
      toast.error(error.message);
    }
    onReviewed();
  };
  return (
    <>
      <ul className="mt-1 divide-y divide-line">
        {data.students.map((student) => {
          const name = `${student.first_name} ${student.last_name}`;
          return (
            <li key={student.id} className="flex flex-col gap-3 py-4 sm:flex-row sm:gap-4 md:items-center">
              <Avatar firstName={student.first_name} lastName={student.last_name} className="hidden size-12 text-base sm:grid" />
              <div className="min-w-0 flex-1 md:grid md:grid-cols-2 md:items-center md:gap-4">
                <div className="min-w-0">
                  <p className="text-lg font-semibold break-words">{student.last_name}, {student.first_name}</p>
                  <p className="tabular text-ink-soft">{student.student_number}</p>
                </div>
                <div className="min-w-0 text-ink-soft">
                  <p className="break-all">{student.email}</p>
                  <p>{student.program_code}, year {student.year_level}</p>
                  <p>Added by {student.added_by} on {shortDate(student.added_at)}</p>
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-1">
                <Button icon={Check} aria-label={`Mark ${name} as correct`} onClick={() => approve(student)}>Correct as is</Button>
                <Menu
                  trigger={<IconButton icon={EllipsisVertical} label={`Options for ${name}`} />}
                  items={[
                    { label: "Edit details", icon: Pencil, onSelect: () => onCorrect(student) },
                    { label: "Merge into another student", icon: GitMerge, onSelect: () => onMerge(student) },
                  ]}
                />
              </div>
            </li>
          );
        })}
      </ul>
      {data.has_more && <p className="mt-4 text-ink-soft">Only the first {data.students.length} are shown. The next ones appear when these are reviewed.</p>}
    </>
  );
}
