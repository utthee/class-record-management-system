import { Pencil } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../../api/client";
import Button from "../../../components/ui/Button";
import { ErrorState, Skeleton } from "../../../components/ui/States";
import { termLabel } from "../../../lib/classes";
import { count } from "../../../lib/count";
import { useApi } from "../../../lib/useApi";
import ScaleTable from "../../grades/gradingScale/ScaleTable";

/** The school default, who can change a scale, and the classes with their own one. */
export default function ScaleSettings() {
  const navigate = useNavigate();
  const [isSaving, setIsSaving] = useState(false);
  const { data, error, isLoading, reload } = useApi("admin/scale", () => api.get("/api/admin/grading_scale"));

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="mt-4"><Skeleton className="h-80" label="Loading the grading scale" /></div>;

  const { minimums, can_customize, custom_classes, earlier_count } = data;
  const change = async (next) => {
    setIsSaving(true);
    try {
      await api.put("/api/admin/grading_scale/custom", { can_customize: next });
      toast.success(next ? "Teachers can customize their scales" : "Teachers can only see their scales now");
    } catch (e) {
      toast.error(e.message);
    }
    await reload();
    setIsSaving(false);
  };
  return (
    <div className="mt-5 grid gap-x-16 gap-y-10 lg:grid-cols-2">
      <div>
        <h3 className="text-xl font-bold">School default</h3>
        <p className="mt-1 text-ink-soft">New classes start with this scale. Existing classes keep the one they have.</p>
        <ScaleTable minimums={minimums} className="mt-3" />
        <Button icon={Pencil} className="mt-5" onClick={() => navigate("/admin/settings/scale")}>Change default</Button>
      </div>
      <div>
        <h3 className="text-xl font-bold">Custom scales</h3>
        <label className="mt-3 flex min-h-11 cursor-pointer items-start gap-3">
          <input type="checkbox" checked={can_customize} disabled={isSaving} onChange={(e) => change(e.target.checked)} className="mt-1 size-5 shrink-0 accent-maroon" />
          <span>
            <span className="block text-lg font-semibold">Allow teachers to customize the grading scale</span>
            <span className="text-ink-soft">When this is off, teachers can only see the scale. Scales and grades that exist already do not change.</span>
          </span>
        </label>
        <h4 className="mt-6 text-lg font-semibold">Classes with a custom scale <span className="text-ink-soft">{custom_classes.length}</span></h4>
        {custom_classes.length === 0 && <p className="mt-1 text-ink-soft">Every class uses a school scale.</p>}
        <ul className="mt-1 divide-y divide-line">
          {custom_classes.map((item) => (
            <li key={[item.academic_year, item.semester, item.section_code, item.course_code].join("/")} className="py-3">
              <p className="font-semibold break-words">{item.course_code}, section {item.section_code}</p>
              <p className="text-ink-soft">{termLabel(item)}</p>
              <p className="break-words text-ink-soft">{item.teacher}</p>
              <details className="mt-1">
                <summary className="inline-block min-h-9 cursor-pointer rounded py-1 font-semibold underline underline-offset-4" aria-label={`Show the scale of ${item.course_code} ${item.section_code}`}>Show scale</summary>
                <ScaleTable minimums={item.minimums} className="mt-1" />
              </details>
            </li>
          ))}
        </ul>
        {earlier_count > 0 && <p className="mt-4 text-ink-soft">{count(earlier_count, "class", "classes")} still {earlier_count === 1 ? "has" : "have"} an earlier school default.</p>}
      </div>
    </div>
  );
}
