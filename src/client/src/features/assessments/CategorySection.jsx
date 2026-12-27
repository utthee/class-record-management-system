import { useNavigate } from "react-router-dom";
import Button from "../../components/ui/Button";
import { countingName, percent, totalWeight } from "../../lib/assessments";
import { classUrl } from "../../lib/classes";

/** The grade categories in the class Overview. */
export default function CategorySection({ classInfo, categories }) {
  const navigate = useNavigate();
  return (
    <section>
      <div className="flex min-h-11 flex-wrap items-center justify-between gap-x-3 gap-y-1">
        <h2 className="text-xl font-bold">Grade categories</h2>
        <Button className="text-sm" aria-label="Change grade categories" onClick={() => navigate(classUrl(classInfo, "categories"))}>Change</Button>
      </div>
      <dl className="mt-3 divide-y divide-line border-y border-line">
        {categories.map((category) => (
          <div key={category.id} className="flex items-baseline justify-between gap-4 py-2">
            <dt className="min-w-0 wrap-anywhere">{category.name} <span className="block text-sm text-ink-soft">{countingName(category)}</span></dt>
            <dd className="tabular font-semibold">{percent(category.weight)}</dd>
          </div>
        ))}
        <div className="flex justify-between gap-4 py-2 font-semibold"><dt>Total</dt><dd className="tabular">{totalWeight(categories)}%</dd></div>
      </dl>
    </section>
  );
}
