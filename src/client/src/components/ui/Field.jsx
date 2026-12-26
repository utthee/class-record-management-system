import { useEffect, useId, useRef } from "react";
import { cn } from "../../lib/cn";

const control = (error) =>
  cn(
    "h-12 w-full min-w-0 rounded-xl border bg-sheet px-4 text-base disabled:bg-ground",
    error ? "border-bad ring-1 ring-bad" : "border-line-strong",
  );

function Field({ id, label, hint, error, className, children }) {
  return (
    <div className={className}>
      <label htmlFor={id} className="mb-1.5 block font-semibold">{label}</label>
      {children}
      {error ? (
        <p id={`${id}-note`} className="mt-1.5 text-sm font-semibold text-bad">{error}</p>
      ) : (
        hint && <p id={`${id}-note`} className="mt-1.5 text-sm text-ink-soft">{hint}</p>
      )}
    </div>
  );
}

const noteProps = (id, hint, error) => ({
  id,
  "aria-invalid": error ? true : undefined,
  "aria-describedby": hint || error ? `${id}-note` : undefined,
});

/** `suffix` is a short unit shown inside the box, such as %. */
export function TextField({ label, hint, error, className, suffix, onChange, ...props }) {
  const id = useId();
  return (
    <Field id={id} label={label} hint={hint} error={error} className={className}>
      <span className="relative block">
        <input
          {...noteProps(id, hint, error)}
          onChange={(e) => onChange(e.target.value)}
          className={cn(control(error), suffix && "pr-10")}
          {...props}
        />
        {suffix && <span aria-hidden="true" className="pointer-events-none absolute inset-y-0 right-4 grid place-items-center text-ink-soft">{suffix}</span>}
      </span>
    </Field>
  );
}

/** options: ["A", "B"] or [{ value, label }] */
export function SelectField({ label, hint, error, className, options, onChange, ...props }) {
  const id = useId();
  return (
    <Field id={id} label={label} hint={hint} error={error} className={className}>
      <select {...noteProps(id, hint, error)} onChange={(e) => onChange(e.target.value)} className={control(error)} {...props}>
        {options.map((option) => {
          const { value, label: text } = typeof option === "string" ? { value: option, label: option } : option;
          return <option key={value} value={value}>{text}</option>;
        })}
      </select>
    </Field>
  );
}

/** Why a form could not be sent. Long forms scroll to it. */
export function FormError({ message }) {
  const ref = useRef(null);
  useEffect(() => {
    if (message) ref.current.scrollIntoView({ block: "nearest" });
  }, [message]);
  return (
    <div ref={ref} role="alert">
      {message && <p className="rounded-xl bg-bad-tint px-4 py-3 font-semibold text-bad">{message}</p>}
    </div>
  );
}
