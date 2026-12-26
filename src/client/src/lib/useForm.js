import { useEffect, useRef, useState } from "react";
import { useDraftOwner } from "../app/sessionContext";
import { readDraft, removeDraft, saveDraft } from "./drafts";

export { required } from "./formRules";

/** An error from the server that belongs beside its field, or { [field]: message } for several. */
export class FieldError extends Error {
  constructor(field, message) {
    super(message);
    this.errors = typeof field === "string" ? { [field]: message } : field;
  }
}

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

/**
 * Form state with checks before sending. `validate(values)` returns
 * { [field]: message } and `send(values)` may throw an error with a message, or a
 * FieldError. With a `draftKey`, the text survives being signed out while saving.
 */
export function useForm({ initial, validate, send, draftKey }) {
  const owner = useDraftOwner();
  const draftName = draftKey && `draft/${owner}/${draftKey}`;
  const [saved, setSaved] = useState(initial); // to know if something was changed
  const [draft] = useState(() => (draftName ? readDraft(draftName, initial) : null));
  const [values, setValues] = useState(draft ?? initial);
  const [errors, setErrors] = useState({});
  const [sendError, setSendError] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [problems, setProblems] = useState(0); // how often fields had to be fixed
  const formRef = useRef(null);

  // Runs after the messages are on the page
  useEffect(() => {
    if (problems > 0) formRef.current?.querySelector("[aria-invalid=true]")?.focus();
  }, [problems]);

  useEffect(() => {
    if (draftName) removeDraft(draftName);
  }, [draftName]);

  const set = (field, value) => {
    // Clearing the message of a field that is not a value, such as outcome0
    if (field in values) setValues((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
  };

  /** Shows messages and moves to the first field that needs fixing. */
  const showErrors = (found) => {
    setErrors(found);
    setProblems((count) => count + 1);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    // A dialog can sit inside another form's page
    e.stopPropagation();
    if (isSending) return;

    const found = validate(values);
    setSendError("");
    if (Object.values(found).some(Boolean)) {
      showErrors(found);
      return;
    }

    setErrors({});
    setIsSending(true);
    try {
      await send(values);
    } catch (error) {
      if (error.status === 401 && draftName) saveDraft(draftName, saved, values);
      if (error instanceof FieldError) showErrors(error.errors);
      else setSendError(error.message);
    } finally {
      setIsSending(false);
    }
  };

  return {
    values,
    set,
    errors,
    sendError,
    isSending,
    isRestored: draft !== null,
    isDirty: !same(values, saved),
    /** For a part that was saved by itself. `change(saved)` returns the new saved values. */
    markSaved: (change) => setSaved(change),
    formProps: { ref: formRef, onSubmit: handleSubmit, noValidate: true },
    /** Value, error and change handler of one field. */
    field: (name) => ({ value: values[name], error: errors[name], onChange: (value) => set(name, value) }),
  };
}
