import { useNavigate } from "react-router-dom";
import Button from "../../../components/ui/Button";
import { classUrl } from "../../../lib/classes";
import ScaleTable, { ScaleLabel } from "./ScaleTable";

/** The grading scale in the class Overview. */
export default function ScaleSection({ classInfo, scale }) {
  const navigate = useNavigate();
  return (
    <section>
      <h2 className="text-xl font-bold">Grading scale</h2>
      <div className="mt-2 flex min-h-11 flex-wrap items-center gap-x-3 gap-y-1">
        <ScaleLabel status={scale.status} />
        {scale.can_change && <Button className="text-sm" aria-label="Change grading scale" onClick={() => navigate(classUrl(classInfo, "scale"))}>Change</Button>}
      </div>
      {!scale.can_change && <p className="text-ink-soft">Only administrators decide on the scale right now.</p>}
      <ScaleTable minimums={scale.minimums} className="mt-3" />
    </section>
  );
}
