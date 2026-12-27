import { required } from "../../../lib/formRules.js";

const DESCRIPTION_LENGTH = 500; // the limit in Flask

export const programUrl = ({ id }, page = "") => `/admin/programs/${id}${page}`;

/** The program of an address. Old addresses have its code in place of the ID. */
export const findProgram = (programs, text) =>
  programs.find(({ id }) => String(id) === text) ?? programs.find(({ code }) => code === text?.toUpperCase());

/** A pasted text is never cut off without saying so. */
export function checkDescription(text) {
  const length = text.trim().length;
  return required(text, "Describe this outcome") ?? (length > DESCRIPTION_LENGTH ? `Use up to ${DESCRIPTION_LENGTH} characters. This has ${length}.` : undefined);
}

export function validateProgram({ code, name, outcomes }) {
  const errors = { code: required(code, "Enter the code of the program"), name: required(name, "Enter the name of the program") };
  outcomes.forEach((text, index) => {
    errors[`outcome${index}`] = checkDescription(text);
  });
  return errors;
}

/** Flask gives the outcomes their codes, PO1 and so on. */
export const cleanProgram = ({ code, name, outcomes }) => ({
  code: code.trim().toUpperCase(),
  name: name.trim(),
  outcomes: outcomes.map((text) => ({ description: text.trim() })),
});

/** The field that Flask complained about, or null if it is not about one field. */
export function programFieldOf({ status, message }) {
  if (status === 409 || message.startsWith("Code ")) return "code";
  return message.startsWith("Name ") ? "name" : null;
}
