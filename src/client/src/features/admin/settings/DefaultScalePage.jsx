import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../../api/client";
import { NotFoundPage } from "../../../app/ErrorPages";
import { useSession } from "../../../app/sessionContext";
import { useLeaveGuard } from "../../../app/useLeaveGuard";
import { isAdmin } from "../../../app/user";
import { FormBody, FormPage, FormSection } from "../../../components/ui/FormPage";
import { ErrorState, Skeleton } from "../../../components/ui/States";
import { pageTitle } from "../../../lib/app.js";
import { scaleErrors, toMinimums, toValues } from "../../../lib/gradingScale";
import { finalGrade } from "../../../lib/labels";
import { useApi } from "../../../lib/useApi";
import { FieldError, useForm } from "../../../lib/useForm";
import ScaleFields from "../../grades/gradingScale/ScaleFields";

function DefaultScaleForm({ minimums }) {
  const navigate = useNavigate();
  const form = useForm({
    initial: toValues(minimums),
    validate: scaleErrors,
    send: async (values) => {
      try {
        await api.put("/api/admin/grading_scale", { minimums: toMinimums(values), saved_minimums: minimums });
      } catch (error) {
        throw error.data?.errors ? new FieldError(error.data.errors, error.message) : error;
      }
      guard.allow();
      toast.success("School default saved");
      navigate("/admin/settings", { replace: true });
    },
  });
  const guard = useLeaveGuard(form.isDirty);
  return (
    <>
      <FormBody form={form} submitLabel="Save default" cancelTo="/admin/settings">
        <FormSection title="Percentages" text={`The lowest percentage for each ${finalGrade}. Up to two decimals.`}>
          <p>Only classes that are created from now on start with this scale. Existing classes and their grades do not change.</p>
          <ScaleFields form={form} />
        </FormSection>
      </FormBody>
      {guard.dialog}
    </>
  );
}

/** An admin changes the scale that new classes start with. */
export default function DefaultScalePage() {
  const { user } = useSession();
  const canSee = isAdmin(user);
  const { data, error, isLoading, reload } = useApi(`admin/scale/${canSee}`, () => (canSee ? api.get("/api/admin/grading_scale") : null));
  useEffect(() => {
    if (canSee) document.title = pageTitle("School grading scale");
  }, [canSee]);
  if (!canSee) return <NotFoundPage />;
  return (
    <FormPage title="School grading scale" subtitle="The default for new classes">
      {isLoading && <div className="mt-10 space-y-4"><Skeleton count={4} className="h-16" /></div>}
      {error && <ErrorState message={error.message} onRetry={reload} />}
      {data && <DefaultScaleForm minimums={data.minimums} />}
    </FormPage>
  );
}
