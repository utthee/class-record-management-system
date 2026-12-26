import { required } from "./formRules.js";

export const DESCRIPTION_LENGTH = 500; // the limit in Flask

export const programUrl = (code, page = "") => `/admin/programs/${encodeURIComponent(code)}${page}`;

/** A pasted text is never cut off without saying so. */
export function checkDescription(text) {
  const length = text.trim().length;
  return required(text, "Describe this outcome") ?? (length > DESCRIPTION_LENGTH ? `Use up to ${DESCRIPTION_LENGTH} characters. This has ${length}.` : undefined);
}

export function validateProgram({ code, name, outcomes }) {
  const errors = { code: required(code, "Enter the code of the program"), name: required(name, "Enter the name of the program") };
  const codes = outcomes.map((outcome) => outcome.code.trim().toUpperCase());
  outcomes.forEach((outcome, index) => {
    errors[`code${index}`] = required(outcome.code, "Enter a code") ?? (codes.indexOf(codes[index]) < index ? "Already used" : undefined);
    errors[`description${index}`] = checkDescription(outcome.description);
  });
  return errors;
}

export const cleanProgram = ({ code, name, outcomes }) => ({
  code: code.trim().toUpperCase(),
  name: name.trim(),
  outcomes: outcomes.map((outcome) => ({ code: outcome.code.trim(), description: outcome.description.trim() })),
});

/** The field that Flask complained about, or null if it is not about one field. */
export function programFieldOf({ status, message }) {
  if (status === 409 || message.startsWith("Code ")) return "code";
  return message.startsWith("Name ") ? "name" : null;
}
