import { Link } from 'react-router-dom';

/** SBMVS mark + wordmark. `light` for dark backgrounds. */
export default function Logo({ light = false, tagline = false, to = '/' }) {
  return (
    <Link to={to} className="flex items-center gap-3" aria-label="SBMVS home">
      <svg viewBox="0 0 34 34" className="h-[30px] w-[30px] shrink-0" aria-hidden="true">
        <rect width="34" height="34" fill="#F4F1E9" />
        <path d="M34 0v34H0Z" fill="#AE563C" />
        <path d="M8 25V9h8l10 16h0" fill="none" stroke="#20251F" strokeWidth="2.2" />
      </svg>
      <span className="leading-none">
        <span className={`block font-serif text-[30px] ${light ? 'text-ivory' : 'text-forest'}`}>SBMVS</span>
        {tagline && <span className="mt-0.5 block font-np text-[11px] text-mute">सबै पसल, एउटै बजार</span>}
      </span>
    </Link>
  );
}
