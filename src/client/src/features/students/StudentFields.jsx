import { TextField } from "../../components/ui/Field";

export default function StudentFields({ field }) {
  return (
    <div className="grid gap-5 sm:grid-cols-2">
      <TextField label="First name" maxLength={50} {...field("first_name")} />
      <TextField label="Last name" maxLength={50} {...field("last_name")} />
      <TextField label="Student ID" maxLength={10} className="sm:col-span-2" {...field("student_number")} />
      <TextField label="Program" maxLength={10} {...field("program_code")} />
      <TextField label="Year level" inputMode="numeric" {...field("year_level")} />
      <TextField label="Email" type="email" maxLength={255} className="sm:col-span-2" {...field("email")} />
    </div>
  );
}
