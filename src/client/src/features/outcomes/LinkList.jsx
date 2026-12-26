/** The same boxes for phones, as a list per LO with room for the full text. */
export default function LinkList({ learningOutcomes, outcomes, setLink }) {
  return (
    <div className="space-y-6 sm:hidden">
      {learningOutcomes.map((learningOutcome) => (
        <fieldset key={learningOutcome.code}>
          <legend className="mb-2 text-lg"><strong className="font-bold">LO{learningOutcome.code}</strong> {learningOutcome.description}</legend>
          <div className="divide-y divide-line rounded-xl border border-line-strong">
            {outcomes.map((outcome) => (
              <label key={outcome.id} className="flex min-h-12 cursor-pointer items-start gap-3 px-4 py-3">
                <input
                  type="checkbox"
                  checked={outcome.linked.includes(learningOutcome.code)}
                  onChange={(e) => setLink(outcome, learningOutcome, e.target.checked)}
                  className="mt-0.5 size-5 shrink-0 accent-(--cover)"
                />
                <span className="min-w-0 break-words"><strong className="font-semibold">{outcome.code}</strong> {outcome.description}</span>
              </label>
            ))}
          </div>
        </fieldset>
      ))}
    </div>
  );
}
