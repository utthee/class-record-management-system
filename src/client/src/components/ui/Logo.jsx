/** The app's own mark: one motif of a woven band. */
export default function Logo({ size = 36 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 36 36" aria-hidden="true">
      <rect width="36" height="36" rx="9" fill="#a51d22" />
      <path d="M18 5L31 18L18 31L5 18Z" fill="#7d1419" />
      <path d="M18 9L27 18L18 27L9 18Z" fill="#ffffff" />
      <path d="M13.5 18.2L16.8 21.4L22.6 15" fill="none" stroke="#a51d22" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
