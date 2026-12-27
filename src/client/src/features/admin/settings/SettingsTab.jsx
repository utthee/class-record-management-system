import Departments from "./Departments";
import ScaleSettings from "./ScaleSettings";
import SchoolYears from "./SchoolYears";

const heading = "border-b-2 border-maroon pb-2 text-2xl font-bold text-maroon";

export default function SettingsTab() {
  return (
    <>
      <section>
        <h2 className={heading}>School years</h2>
        <SchoolYears />
      </section>
      <section className="mt-12">
        <h2 className={heading}>Grading scale</h2>
        <ScaleSettings />
      </section>
      <section className="mt-12">
        <h2 className={heading}>Colleges and departments</h2>
        <Departments />
      </section>
    </>
  );
}
