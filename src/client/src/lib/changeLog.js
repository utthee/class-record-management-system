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
  edit_program: "Changed program",
  delete_program: "Deleted program",
  add_outcome: "Added outcome",
  edit_outcome: "Changed outcome",
  set_outcome_active: "Changed the status of outcome",
  delete_outcome: "Deleted outcome",
  order_outcomes: "Changed the order of the outcomes of",
  create_course: "A teacher added course",
  add_course: "Added course",
  edit_course: "Changed course",
  delete_course: "Deleted course",
  merge_courses: "Merged a duplicate into course",
  use_course_name: "Used the course name in class",
  link_course: "Linked to a program: course",
  edit_course_link: "Changed the program link of",
  unlink_course: "Removed a program from course",
  change_default_outcomes: "Changed the default outcomes of course",
  import_catalog: "Imported from the",
  update_from_catalog: "Changed from the catalog:",
  approve_catalog: "Approved what was imported for",
  add_college: "Added college",
  edit_college: "Changed college",
  delete_college: "Deleted college",
  add_department: "Added department",
  edit_department: "Changed department",
  delete_department: "Deleted department",
};

const FIELDS = {
  role: "Role",
  status: "Status",
  faculty_id: "Faculty ID",
  department: "Department",
  student_number: "Student ID",
  first_name: "First name",
  last_name: "Last name",
  year_level: "Year level",
  program_code: "Program",
  email: "Email",
  review: "Review",
  student_numbers: "Student IDs",
  // The names in entries from before the database was redesigned
  student_id: "Student ID",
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
  college: "College",
  college_name: "Name",
  department_name: "Department",
  course_code: "Code",
  course_name: "Name",
  is_ge: "General education",
  program: "Program",
  course_type: "Type",
  curriculum_year: "Curriculum year",
  learning_outcomes: "Learning outcomes",
  catalog_added: "Added",
  catalog_changed: "Changed",
  catalog_approved: "Approved",
  class_names: "Names in classes",
  program_double: "Same program link, removed",
};

const show = (field, value) => {
  if (value === null || value === "") return "empty";
  if (field === "is_ge") return value ? "yes" : "no";
  if (typeof value === "boolean") return value ? "active" : "not active";
  return value === "inactive" ? "deactivated" : String(value);
};

/** Turns an entry from Flask into text: { title, target, who, changes: [{ field, from, to }] } */
export function describeEntry({ action, target, changed_by, computer_user, changes }) {
  return {
    title: TITLES[action] ?? action,
    target,
    who: computer_user ? `${changed_by}, with a command on the computer account ${computer_user}` : changed_by,
    changes: Object.entries(changes).map(([field, [from, to]]) => ({ field: FIELDS[field] ?? field, from: show(field, from), to: show(field, to) })),
  };
}

export const shortDate = (date) => new Date(date).toLocaleDateString("en-PH", { month: "short", day: "numeric", year: "numeric" });

export const dateAndTime = (date) => new Date(date).toLocaleString("en-PH", { dateStyle: "medium", timeStyle: "short" });
