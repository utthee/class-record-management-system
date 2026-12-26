import { useCallback } from "react";
import { useNavigate } from "react-router-dom";
import Button from "./Button";
import { FormError } from "./Field";

/** A form that has its own page and address, such as New class. The form itself is a FormBody. */
export function FormPage({ title, subtitle, children }) {
  return (
    <div className="mx-auto flex min-h-[inherit] max-w-5xl flex-col px-5 pt-8 sm:px-10 sm:pt-12">
      <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{title}</h1>
      {subtitle && <p className="mt-2 text-lg text-ink-soft">{subtitle}</p>}
      {children}
    </div>
  );
}

/** The title is on the left and the fields are on the right. */
export function FormSection({ title, text, children }) {
  return (
    <section className="grid gap-x-12 gap-y-5 border-t border-line py-8 md:grid-cols-[15rem_minmax(0,1fr)] lg:max-xl:grid-cols-[11rem_minmax(0,1fr)] lg:max-xl:gap-x-8">
      <div>
        <h2 className="text-xl font-bold">{title}</h2>
        <p className="mt-1 text-ink-soft">{text}</p>
      </div>
      <div className="space-y-5">{children}</div>
    </section>
  );
}

/** Around the sections of a useForm form, with Cancel and Save at the bottom of the screen. */
export function FormBody({ form, submitLabel, sendingLabel = "Saving…", cancelTo, children }) {
  const navigate = useNavigate();
  const cancel = useCallback(() => {
    // Without an earlier page in the app, such as after opening a link, there is nothing to go back to
    if (window.history.state?.idx > 0) navigate(-1);
    else navigate(cancelTo, { replace: true });
  }, [navigate, cancelTo]);

  return (
    <form {...form.formProps} className="mt-8 flex flex-1 flex-col">
      {form.isRestored && (
        <p role="status" className="mb-6 rounded-2xl bg-good-tint px-4 py-3 text-good">You were signed out before this was saved. What you typed is back.</p>
      )}
      {children}
      <div className="pb-5 empty:hidden"><FormError message={form.sendError} /></div>
      <div data-form-bar="" className="sticky bottom-0 z-10 -mx-5 mt-auto flex justify-end gap-3 border-t border-line bg-sheet px-5 py-4 sm:-mx-10 sm:px-10">
        <Button onClick={cancel}>Cancel</Button>
        <Button type="submit" variant="primary" disabled={form.isSending}>{form.isSending ? sendingLabel : submitLabel}</Button>
      </div>
    </form>
  );
}
