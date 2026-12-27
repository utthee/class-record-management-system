import { RotateCcw } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../../api/client";
import { useSession } from "../../../app/sessionContext";
import { useLeaveGuard } from "../../../app/useLeaveGuard";
import Button from "../../../components/ui/Button";
import { FormBody, FormPage, FormSection } from "../../../components/ui/FormPage";
import Notice from "../../../components/ui/Notice";
import { ErrorState, Skeleton } from "../../../components/ui/States";
import { pageTitle } from "../../../lib/app.js";
import { classApi, classUrl, readId } from "../../../lib/classes";
import { scaleErrors, toMinimums, toValues } from "../../../lib/gradingScale";
import { finalGrade } from "../../../lib/labels";
import { useApi } from "../../../lib/useApi";
import { FieldError, useForm } from "../../../lib/useForm";
import ScaleDialog from "./ScaleDialog";
import ScaleFields from "./ScaleFields";
import ScaleTable, { ScaleLabel } from "./ScaleTable";

function ScaleForm({ classInfo, scale }) {
  const navigate = useNavigate();
  const { classes } = useSession();
  const [plan, setPlan] = useState(null); // what would change, with the scale it is for
  const [isResetting, setIsResetting] = useState(false);

  const review = async (minimums) => setPlan({ ...(await api.post(classApi(classInfo, "grading_scale/preview"), { minimums })), minimums });
  const form = useForm({
    initial: toValues(scale.minimums),
    validate: scaleErrors,
    send: async (values) => {
      try {
        await review(toMinimums(values));
      } catch (error) {
        throw error.data?.errors ? new FieldError(error.data.errors, error.message) : error;
      }
    },
  });
  const guard = useLeaveGuard(form.isDirty);

  const reset = async () => {
    setIsResetting(true);
    try {
      await review(scale.school_default);
    } catch (error) {
      toast.error(error.message);
    }
    setIsResetting(false);
  };
  const save = async () => {
    try {
      const { changed } = await api.put(classApi(classInfo, "grading_scale"), { minimums: plan.minimums, token: plan.token });
      toast.success(changed === 0 ? "Grading scale saved" : `Grading scale saved. ${changed} ${changed === 1 ? "grade" : "grades"} changed`);
    } catch (error) {
      // A score was changed in the meantime, so show how it is now
      if (error.code === "preview_changed") await review(plan.minimums);
      throw error;
    }
    guard.allow();
    classes.reload();
    navigate(classUrl(classInfo, "overview"), { replace: true });
  };

  return (
    <>
      <FormBody form={form} submitLabel="Review changes" sendingLabel="Checking…" cancelTo={classUrl(classInfo, "overview")}>
        <FormSection title="Percentages" text={`The lowest percentage for each ${finalGrade}. Up to two decimals.`}>
          <ScaleFields form={form} />
        </FormSection>
        {scale.status !== "default" && (
          <FormSection title="School default" text="The scale that new classes start with.">
            <ScaleTable minimums={scale.school_default} />
            <Button icon={RotateCcw} disabled={isResetting} onClick={reset}>Reset to school default</Button>
          </FormSection>
        )}
      </FormBody>
      {plan && <ScaleDialog plan={plan} onConfirm={save} onClose={() => setPlan(null)} />}
      {guard.dialog}
    </>
  );
}

/** A teacher changes the grading scale of one class. */
export default function ClassScalePage() {
  const id = readId(useParams().classId);
  const { data: classInfo, error, isLoading, reload } = useApi(`class/${id}/scale`, () => api.get(classApi({ id })));
  const data = classInfo?.grading_scale;
  useEffect(() => {
    document.title = pageTitle("Grading scale");
  }, []);

  return (
    <FormPage title="Grading scale" subtitle={classInfo && `${classInfo.course_code}, section ${classInfo.section_code}`}>
      {isLoading && <div className="mt-10 space-y-4"><Skeleton count={4} className="h-16" /></div>}
      {error && <ErrorState message={error.message} onRetry={reload} />}
      {data?.can_change && <ScaleForm key={id} classInfo={classInfo} scale={data} />}
      {data && !data.can_change && (
        <div className="mt-8 space-y-6 pb-10">
          <Notice title="You can't change this scale right now.">Custom grading scales are turned off by an administrator. This class keeps the scale it has.</Notice>
          <ScaleLabel status={data.status} />
          <ScaleTable minimums={data.minimums} />
        </div>
      )}
    </FormPage>
  );
}
