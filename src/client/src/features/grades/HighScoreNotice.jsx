import Button from "../../components/ui/Button";
import Notice from "../../components/ui/Notice";

const SHOWN = 5;

/**
 * Lists saved scores above the highest score. Older versions of the app did not refuse them.
 * The app never lowers them, because only the teacher knows the right score.
 */
export default function HighScoreNotice({ scores, nameOf, onCorrect }) {
  if (scores.length === 0) return null;
  const isOne = scores.length === 1;
  const [first] = scores;
  return (
    <Notice
      title={`${scores.length} ${isOne ? "score is" : "scores are"} above the highest score.`}
      action={<Button onClick={() => onCorrect(first)}>Correct {isOne ? "score" : "scores"}</Button>}
      list={[
        ...scores.slice(0, SHOWN).map(({ student_number, title, score, max_score }) => `${nameOf(student_number)}, ${title}: ${score} out of ${max_score}`),
        ...(scores.length > SHOWN ? [`and ${scores.length - SHOWN} more`] : []),
      ]}
    >
      Grades and results that use {isOne ? "it" : "them"} may be wrong until you correct {isOne ? "it" : "them"}.
    </Notice>
  );
}
