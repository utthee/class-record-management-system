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
  edit_student: "Changed student",
  create_student: "Added new student",
  import_students: "Imported from the official list:",
  update_student: "Updated from the official list: student",
  review_student: "Reviewed student",
  merge_student: "Merged student",
  delete_class: "Deleted class",
  restore_class: "Restored class",
  change_class_scale: "Changed the grading scale of",
  change_default_scale: "Changed the school grading scale",
  allow_custom_scales: "Changed the use of custom grading scales",
  add_school_year: "Added school year",
  remove_school_year: "Removed school year",
  add_program: "Added program",
  rename_program: "Renamed program",
  delete_program: "Deleted program",
  add_outcome: "Added outcome",
  edit_outcome: "Changed outcome",
  set_outcome_active: "Changed the status of outcome",
  delete_outcome: "Deleted outcome",
  order_outcomes: "Changed the order of the outcomes of",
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
  review: "Review",
  student_ids: "Student IDs",
  classes: "Moved classes",
  program_name: "Name",
  outcomes: "Outcomes",
  outcome_code: "Code",
  description: "Description",
  is_active: "Status",
  order: "Order",
  class_status: "Status",
  grading_scale: "Lowest percentages",
  can_customize_scale: "Allowed",
  year_status: "Status",
};

const show = (value) => {
  if (value === null || value === "") return "empty";
  if (typeof value === "boolean") return value ? "active" : "not active";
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
