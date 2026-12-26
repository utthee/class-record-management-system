const TITLES = {
  approve: "Approved",
  decline: "Declined",
  deactivate: "Deactivated",
  reactivate: "Reactivated",
  add_teacher: "Added and approved",
  make_admin: "Made admin with a command",
  change_role: "Changed the role of",
  change_details: "Changed the details of",
  correct_student: "Corrected student",
};

const FIELDS = {
  role: "Role",
  status: "Status",
  faculty_id: "Faculty ID",
  department: "Department",
  student_id: "Student ID",
  first_name: "First name",
  last_name: "Last name",
  year_level: "Year level",
  program_code: "Program",
  email: "Email",
};

const show = (value) => {
  if (value === null || value === "") return "empty";
  return value === "inactive" ? "deactivated" : String(value);
};

/** Turns an entry from Flask into text: { title, target, who, changes: [{ field, from, to }] } */
export function describeEntry({ action, target, changed_by, computer_user, changes }) {
  return {
    title: TITLES[action] ?? action,
    target,
    who: computer_user ? `${changed_by}, with a command on the computer account ${computer_user}` : changed_by,
    changes: Object.entries(changes).map(([field, [from, to]]) => ({ field: FIELDS[field] ?? field, from: show(from), to: show(to) })),
  };
}

export const shortDate = (date) => new Date(date).toLocaleDateString("en-PH", { month: "short", day: "numeric", year: "numeric" });

export const dateAndTime = (date) => new Date(date).toLocaleString("en-PH", { dateStyle: "medium", timeStyle: "short" });
