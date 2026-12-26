import ScaleSettings from "./ScaleSettings";

const heading = "border-b-2 border-maroon pb-2 text-2xl font-bold text-maroon";

export default function SettingsTab() {
  return (
    <section>
      <h2 className={heading}>Grading scale</h2>
      <ScaleSettings />
    </section>
  );
}
