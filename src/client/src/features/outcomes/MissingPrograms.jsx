import { NEEDS_SETUP } from "../../lib/programOutcomes";
import { count } from "../../lib/count";

/** Students of this class who don't count, because of their program. */
export default function MissingPrograms({ data }) {
  return (
    <>
      {data.needs_setup && data.programs.length > 0 && <p>This course is not linked to a program yet. {NEEDS_SETUP}</p>}
      {data.not_counted.map(({ code, student_count, is_set_up }) => (
        <p key={code}>
          {count(student_count, "student is", "students are")} in {code}, {is_set_up ? "which is not linked to this course" : "which has no program outcomes yet"}. An admin can change this.
        </p>
      ))}
      {data.without_program > 0 && (
        <p>{count(data.without_program, "student has", "students have")} no program, so {data.without_program === 1 ? "this student does" : "they do"} not count in any program outcome.</p>
      )}
    </>
  );
}
