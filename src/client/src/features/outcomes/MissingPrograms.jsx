import { count } from "../../lib/programOutcomes";

/** Students of this class who don't count, because of their program. */
export default function MissingPrograms({ data }) {
  return (
    <>
      {data.not_set_up.map(({ code, student_count }) => (
        <p key={code}>{count(student_count, "student is", "students are")} in {code}, which has no program outcomes yet. An admin can add them.</p>
      ))}
      {data.without_program > 0 && (
        <p>{count(data.without_program, "student has", "students have")} no program, so {data.without_program === 1 ? "this student does" : "they do"} not count in any program outcome.</p>
      )}
    </>
  );
}
