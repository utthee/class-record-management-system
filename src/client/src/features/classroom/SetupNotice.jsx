import { Link } from "react-router-dom";
import Notice from "../../components/ui/Notice";
import { classUrl } from "../../lib/classes";

/** For classes from before learning outcomes were required. They keep working as they are. */
export default function SetupNotice({ item, name = "This class" }) {
  return (
    <Notice
      title="Needs setup."
      action={
        <Link to={classUrl(item, "edit")} aria-label={`Add outcomes to ${item.subject_code} ${item.section_code}`} className="inline-flex min-h-11 items-center rounded-full border border-line-strong bg-sheet px-5 font-semibold text-ink hover:bg-hover">
          Add outcomes
        </Link>
      }
    >
      {name} has no learning outcomes yet. Scores and grades still work.
    </Notice>
  );
}
