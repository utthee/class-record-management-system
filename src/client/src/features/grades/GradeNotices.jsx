import { TriangleAlert } from "lucide-react";
import { useId, useState } from "react";
import { useNavigate } from "react-router-dom";
import Button from "../../components/ui/Button";
import { totalWeight } from "../../lib/assessments";
import { classUrl } from "../../lib/classes";
import { count } from "../../lib/count";

const SHOWN = 5; // scores in one warning

/** Everything to fix in these grades, the most serious first: [{ title, text, list, action, onAction }] */
function findNotices({ classInfo, categories, highScores, oldZeros, nameOf, onCorrect, onReview, navigate }) {
  const notices = [];
  const total = totalWeight(categories);
  if (total !== 100) {
    notices.push({
      title: `Weights add up to ${total}%, not 100%.`,
      text: `You can keep working, but final percentages will be too ${total < 100 ? "low" : "high"} until this is fixed.${total > 100 ? " You can lower the weights, but not raise the total." : ""}`,
      action: "Edit categories",
      onAction: () => navigate(classUrl(classInfo, "categories")),
    });
  }
  if (highScores.length > 0) {
    const isOne = highScores.length === 1;
    notices.push({
      title: `${count(highScores.length, "score is", "scores are")} above the highest score.`,
      text: `Grades and results that use ${isOne ? "it" : "them"} may be wrong until you correct ${isOne ? "it" : "them"}.`,
      list: [
        ...highScores.slice(0, SHOWN).map(({ student_number, title, score, max_score }) => `${nameOf(student_number)}, ${title}: ${score} out of ${max_score}`),
        ...(highScores.length > SHOWN ? [`and ${highScores.length - SHOWN} more`] : []),
      ],
      action: `Correct ${isOne ? "score" : "scores"}`,
      onAction: () => onCorrect(highScores[0]),
    });
  }
  if (oldZeros > 0) {
    notices.push({
      title: `${count(oldZeros, "old zero", "old zeros")} to review.`,
      text: `${oldZeros === 1 ? "It may be a missing score. Until you decide, it counts" : "They may be missing scores. Until you decide, they count"} as 0.`,
      action: "Review",
      onAction: onReview,
    });
  }
  return notices;
}

/** The warnings above the scores in one line, so more students fit on the screen. One warning is a line by itself. */
export default function GradeNotices(props) {
  const navigate = useNavigate();
  const [isOpen, setIsOpen] = useState(false);
  const listId = useId();
  const notices = findNotices({ ...props, navigate });
  if (notices.length === 0) return null;

  const [first] = notices;
  const isOne = notices.length === 1;
  return (
    <section aria-label="Needs attention" className="overflow-hidden rounded-2xl bg-warn-tint text-warn">
      <div className="flex items-center gap-3 py-1.5 pr-2 pl-4">
        <TriangleAlert size={22} aria-hidden="true" className="shrink-0" />
        <p className="min-w-0 flex-1 leading-snug font-semibold">{isOne ? first.title : `${notices.length} things need attention`}</p>
        {isOne
          ? <Button onClick={first.onAction}>{first.action}</Button>
          : <Button aria-expanded={isOpen} aria-controls={listId} onClick={() => setIsOpen(!isOpen)}>{isOpen ? "Hide" : "Show"}</Button>}
      </div>
      {!isOne && (
        <ul id={listId} hidden={!isOpen}>
          {notices.map(({ title, text, list, action, onAction }) => (
            <li key={action} className="flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-warn/15 py-2 pr-2 pl-4 sm:pl-12.5">
              <div className="min-w-56 flex-1">
                <p><strong className="font-semibold">{title}</strong> {text}</p>
                {list && <ul className="list-disc pl-5">{list.map((line) => <li key={line} className="break-words">{line}</li>)}</ul>}
              </div>
              <Button onClick={onAction}>{action}</Button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
