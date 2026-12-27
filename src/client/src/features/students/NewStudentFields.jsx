import { SelectField, TextField } from "../../components/ui/Field";
import { SCHOOL_DOMAIN } from "../../lib/schoolEmail";

/** The details of a student who is not in the system yet. `programs` is null while it loads. */
export default function NewStudentFields({ field, programs, withId = false }) {
  return (
    <div className="grid gap-5 sm:grid-cols-2">
      {withId && <TextField label="Student ID" maxLength={10} hint="For example, 2026-0001" className="sm:col-span-2" {...field("student_number")} />}
      <TextField label="First name" maxLength={50} autoComplete="off" {...field("first_name")} />
      <TextField label="Last name" maxLength={50} autoComplete="off" {...field("last_name")} />
      <TextField label="School email" type="email" maxLength={255} hint={`Ends in @${SCHOOL_DOMAIN}`} autoComplete="off" className="sm:col-span-2" {...field("email")} />
      <SelectField
        label="Program"
        placeholder={programs ? "Choose a program" : "Loading…"}
        options={(programs ?? []).map(({ code, name }) => ({ value: code, label: name ? `${code}, ${name}` : code }))}
        {...field("program_code")}
      />
      <TextField label="Year level" inputMode="numeric" maxLength={1} hint="From 1 to 9" {...field("year_level")} />
    </div>
  );
}
