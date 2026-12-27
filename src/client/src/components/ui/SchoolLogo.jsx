import { useSchoolLogo } from "../../lib/schoolLogo";

/** The logo of the school, or nothing if there is none. `className` sets the height, and the width follows from it. */
export default function SchoolLogo({ className }) {
  const logo = useSchoolLogo();
  return logo ? <img src={logo.url} width={logo.width} height={logo.height} alt={logo.alt} className={`w-auto shrink-0 ${className}`} /> : null;
}
