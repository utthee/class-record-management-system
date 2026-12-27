import { useEffect } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useLeaveGuard } from "../../app/useLeaveGuard";
import { TextField } from "../../components/ui/Field";
import { FormBody, FormPage, FormSection } from "../../components/ui/FormPage";
import { ErrorState, Skeleton } from "../../components/ui/States";
import { pageTitle } from "../../lib/app.js";
import { classApi, classUrl, readId } from "../../lib/classes";
import { useApi } from "../../lib/useApi";
import { FieldError, useForm } from "../../lib/useForm";
import { useGradeChanges } from "../assessments/useGradeChanges";
import { settingErrors, toForm, toPercentText, toSettings, totalWith } from "./attendance";

function Check({ label, text, ...props }) {
  return (
    <label className="flex min-h-11 cursor-pointer items-start gap-3">
      <input type="checkbox" className="mt-1 size-5 shrink-0 accent-maroon" {...props} />
      <span><span className="block font-semibold">{label}</span>{text && <span className="text-ink-soft">{text}</span>}</span>
    </label>
  );
}

function SettingsForm({ classInfo, data }) {
  const navigate = useNavigate();
  const back = classUrl(classInfo, "attendance");
  const changes = useGradeChanges({
    request: (body) => api.put(classApi(classInfo, "attendance/settings"), body),
    onSaved: () => {
      toast.success("Attendance settings saved");
      guard.allow();
      navigate(back, { replace: true });
    },
  });
  const form = useForm({
    initial: toForm(data),
    validate: settingErrors,
    send: async (values) => {
      try {
        await changes.send(toSettings(values, data));
      } catch (error) {
        throw error.code === "over_100" ? new FieldError("weight", error.message) : error;
      }
    },
  });
  const guard = useLeaveGuard(form.isDirty);
  const { isCounted, keepTotal } = form.values;
  const wasCounted = data.category !== null;
  const isWeightChanged = "weight" in toSettings(form.values, data);
  const total = totalWith(form.values, data);
  const before = Math.round(data.total_weight * 10000) / 100;
  return (
    <>
      <FormBody form={form} submitLabel="Save settings" sendingLabel="Checking…" cancelTo={back}>
        <FormSection title="Absence limit" text="You see a warning when a student is near it or over it. It never changes a grade.">
          <TextField label="Absences allowed" inputMode="numeric" hint="Leave it empty for no warnings. Only Absent counts, not Late or Excused." className="max-w-xs" {...form.field("limit")} />
        </FormSection>
        <FormSection title="Late" text="How much of a class day a late student gets, in the attendance rate and in the grade.">
          <TextField label="Late counts" inputMode="decimal" suffix="%" className="max-w-xs" {...form.field("late")} />
          <p className="text-ink-soft">Present is always 100% and Absent 0%. Excused is left out.</p>
        </FormSection>
        <FormSection title="Grade" text="If a change can affect grades, you see the old and new ones before anything is saved.">
          <Check label="Count attendance in the grade" text="It becomes one more category. Learning outcomes and program outcomes never use it." checked={isCounted} onChange={(e) => form.set("isCounted", e.target.checked)} />
          {isCounted && <TextField label="Weight" inputMode="decimal" suffix="%" className="max-w-xs" {...form.field("weight")} />}
          {isWeightChanged && (
            <Check
              label={`Keep the total of all weights at ${before}%`}
              text={isCounted && !wasCounted ? "The other categories get lower in the same proportions." : isCounted ? "The other categories change in the same proportions." : `The other categories share the ${toPercentText(data.category.weight)}% in the same proportions.`}
              checked={keepTotal}
              onChange={(e) => form.set("keepTotal", e.target.checked)}
            />
          )}
          {isWeightChanged && !keepTotal && total !== 100 && (
            <p role="status" className={total > Math.max(100, before) ? "rounded-xl bg-bad-tint px-4 py-3 text-bad" : "rounded-xl bg-warn-tint px-4 py-3 text-warn"}>
              All weights would add up to {total}%. {total > Math.max(100, before) ? "They can't go over 100%." : total < 100 ? "Below 100%, final percentages are too low." : ""}
            </p>
          )}
          {isCounted && (
            <p className="text-ink-soft">
              Without any marked class day, a student's final grade is INC. If a student was only excused, attendance is left out for them.
            </p>
          )}
        </FormSection>
      </FormBody>
      {changes.dialog}
      {guard.dialog}
    </>
  );
}

/** What Late counts, the absence limit, and if attendance counts in the grade. */
export default function AttendanceSettingsPage() {
  const id = readId(useParams().classId);
  const { data, error, isLoading, reload } = useApi(`class/${id}/attendance/settings`, async () => {
    const [classInfo, attendance] = await Promise.all([api.get(classApi({ id })), api.get(classApi({ id }, "attendance"))]);
    return { classInfo, attendance };
  });
  useEffect(() => {
    document.title = pageTitle("Attendance settings");
  }, []);

  return (
    <FormPage title="Attendance settings" subtitle={data && `${data.classInfo.course_code}, section ${data.classInfo.section_code}`}>
      {isLoading && <div className="mt-10 space-y-4"><Skeleton count={3} className="h-24" /></div>}
      {error && <ErrorState message={error.message} onRetry={reload} />}
      {data && !isLoading && <SettingsForm key={id} classInfo={data.classInfo} data={data.attendance} />}
    </FormPage>
  );
}
