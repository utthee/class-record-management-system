export const required = (value, message) => (String(value ?? "").trim() === "" ? message : undefined);
