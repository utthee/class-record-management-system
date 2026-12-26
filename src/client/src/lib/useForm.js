import { useRef, useState } from "react";

/**
 * Form state with checks before sending. `validate(values)` returns
 * { [field]: message } and `send(values)` may throw an error with a message.
 */
export function useForm({ initial, validate, send }) {
  const [values, setValues] = useState(initial);
  const [errors, setErrors] = useState({});
  const [sendError, setSendError] = useState("");
  const [isSending, setIsSending] = useState(false);
  const formRef = useRef(null);

  const set = (field, value) => {
    setValues((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    // A dialog can sit inside another form's page
    e.stopPropagation();
    if (isSending) return;

    const found = validate(values);
    setErrors(found);
    setSendError("");
    if (Object.values(found).some(Boolean)) {
      // After the messages are shown, go to the first field that needs fixing
      setTimeout(() => formRef.current?.querySelector("[aria-invalid=true]")?.focus());
      return;
    }

    setIsSending(true);
    try {
      await send(values);
    } catch (error) {
      setSendError(error.message);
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
    formProps: { ref: formRef, onSubmit: handleSubmit, noValidate: true },
    /** Value, error and change handler of one field. */
    field: (name) => ({ value: values[name], error: errors[name], onChange: (value) => set(name, value) }),
  };
}

export const required = (value, message) => (String(value ?? "").trim() === "" ? message : undefined);
