import { useNavigate } from "react-router-dom";
import Button from "../../components/ui/Button";
import Notice from "../../components/ui/Notice";
import { totalWeight } from "../../lib/assessments";
import { classUrl } from "../../lib/classes";

/** A reminder that never blocks the teacher. The page can have its own Edit categories button. */
export default function WeightNotice({ classInfo, categories, hasButton = true }) {
  const navigate = useNavigate();
  const total = totalWeight(categories);
  if (total === 100) return null;
  return (
    <Notice
      title={`Weights add up to ${total}%, not 100%.`}
      action={hasButton && <Button onClick={() => navigate(classUrl(classInfo, "categories"))}>Edit categories</Button>}
    >
      You can keep working, but final percentages will be too {total < 100 ? "low" : "high"} until this is fixed.
      {total > 100 && " You can lower the weights, but not raise the total."}
    </Notice>
  );
}
