/** Teachers sign in with this domain. Flask has the same rule in config.py. */
export const SCHOOL_DOMAIN = "g.msuiit.edu.ph";

export const isSchoolEmail = (email) => new RegExp(`^[^@\\s]+@${SCHOOL_DOMAIN.replaceAll(".", "\\.")}$`, "i").test(email.trim());
