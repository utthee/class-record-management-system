import { useEffect } from "react";
import { createPortal } from "react-dom";
import { FULL_NAME } from "../../lib/app";
import { today } from "../../lib/dates";
import { useSchoolLogo } from "../../lib/schoolLogo";
import SchoolLogo from "./SchoolLogo";

/** The borders and room of a table cell on paper. */
export const PAPER_CELL = "border border-black px-1.5 py-px text-left";

// In the margins of the paper. The name of the app is small, because the document belongs to the school
const MARGINS = `@page {
  margin: 10mm 13mm 12mm;
  @bottom-left { content: "Made with ${FULL_NAME}"; font: 6.5pt "Segoe UI", Arial, sans-serif; color: #555; }
  @bottom-right { content: "Page " counter(page) " of " counter(pages); font: 8pt "Segoe UI", Arial, sans-serif; }
}`;

/**
 * Something to print. It is only on the page while printing: it opens the print window, then calls onDone.
 * The rest of the app is hidden on paper, see theme.css.
 */
export function PrintPage({ onDone, children }) {
  const isReady = useSchoolLogo() !== undefined; // or the logo could be missing on paper
  useEffect(() => {
    if (!isReady) return undefined;
    document.documentElement.dataset.printing = "";
    window.addEventListener("afterprint", onDone);
    // Give the browser a moment to lay out the page
    const timer = setTimeout(() => window.print(), 100);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("afterprint", onDone);
      delete document.documentElement.dataset.printing;
    };
  }, [onDone, isReady]);

  return createPortal(
    <div id="print-page" className="hidden bg-white text-[10pt] leading-[1.15] text-black print:block">
      <style>{MARGINS}</style>
      {children}
    </div>,
    document.body,
  );
}

/** A table with a title and headings that the browser repeats on every page. A heading that is `wide` gets the room that is left. */
export function PaperTable({ title, classInfo, courseName, teacher, notes, headings, children }) {
  const facts = [
    ["Class", `${classInfo.course_code} ${classInfo.section_code}, ${courseName}`],
    ["Term", `${classInfo.semester}, SY ${classInfo.academic_year}`],
    ["Teacher", teacher],
    ["Date", today()],
  ];
  return (
    <table className="tabular w-full border-collapse">
      <thead>
        <tr>
          <td colSpan={headings.length} className="pb-1.5">
            <div className="flex items-center gap-4">
              <SchoolLogo className="h-[0.85in]" />
              <div className="min-w-0 flex-1">
                <p>Mindanao State University - Iligan Institute of Technology</p>
                <h1 className="mb-1 text-[15pt] leading-tight font-bold">{title}</h1>
                <dl className="grid grid-cols-[auto_1fr_auto_auto] gap-x-2">
                  {facts.map(([name, value]) => <div key={name} className="contents"><dt>{name}:</dt><dd className="font-semibold">{value}</dd></div>)}
                </dl>
              </div>
            </div>
            {notes}
          </td>
        </tr>
        <tr>{headings.map(({ name, wide }) => <th key={name} scope="col" className={`${PAPER_CELL} py-0.5 whitespace-nowrap ${wide ? "w-full" : ""}`}>{name}</th>)}</tr>
      </thead>
      {children}
    </table>
  );
}
