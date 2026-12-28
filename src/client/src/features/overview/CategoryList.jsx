import { useNavigate } from "react-router-dom";
import { countingName, percent, totalWeight } from "../../lib/assessments";
import { classUrl } from "../../lib/classes";
import Section from "./Section";

/** How much every category counts, and how the class does in it. */
export default function CategoryList({ classInfo, categories }) {
  const navigate = useNavigate();
  return (
    <Section title="Grade categories" label="grade categories" onEdit={() => navigate(classUrl(classInfo, "categories"))}>
      <dl className="divide-y divide-line border-y border-line">
        {categories.map((category) => (
          <div key={category.id} className="flex items-baseline justify-between gap-4 py-2">
            <dt className="min-w-0 wrap-anywhere">
              {category.name}
              <span className="tabular block text-sm text-ink-soft">{countingName(category)}{category.average !== null && `, class average ${category.average}%`}</span>
            </dt>
            <dd className="tabular font-semibold">{percent(category.weight)}</dd>
          </div>
        ))}
        <div className="flex justify-between gap-4 py-2 font-semibold"><dt>Total</dt><dd className="tabular">{totalWeight(categories)}%</dd></div>
      </dl>
    </Section>
  );
}
