/**
 * Star rating display and picker. Stars are forest, not terracotta (terracotta is only for actions).
 * The picker is a radio group, so it works with the keyboard and screen readers.
 */
import { useId } from 'react';

const PATH = 'M10 1.5l2.6 5.4 5.9.8-4.3 4.1 1 5.8L10 14.8l-5.2 2.8 1-5.8L1.5 7.7l5.9-.8z';

function Star({ fill = 1, size = 16 }) {
  const id = `star${useId().replace(/:/g, '')}`; // unique per star: ids must not repeat on a page
  return (
    <svg width={size} height={size} viewBox="0 0 20 20" aria-hidden="true" className="shrink-0">
      <defs>
        <clipPath id={id}><rect width={20 * fill} height="20" /></clipPath>
      </defs>
      <path d={PATH} fill="none" stroke="currentColor" strokeWidth="1.3" />
      <path d={PATH} fill="currentColor" clipPath={`url(#${id})`} />
    </svg>
  );
}

/** Five stars filled to `value` (e.g. 4.3), with an accessible label. */
export default function Stars({ value, size = 16, className = '' }) {
  const v = Number(value) || 0;
  return (
    <span className={`inline-flex items-center gap-0.5 text-forest ${className}`} role="img" aria-label={`${v.toFixed(1)} out of 5 stars`}>
      {[0, 1, 2, 3, 4].map((i) => <Star key={i} size={size} fill={Math.max(0, Math.min(1, v - i))} />)}
    </span>
  );
}

/** "★ 4.7 (182 reviews)" or nothing when there are no reviews yet. */
export function RatingLine({ average, count, href }) {
  if (!count) return null;
  const body = (
    <>
      <Stars value={average} size={14} />
      <b className="tabular-nums">{Number(average).toFixed(1)}</b>
      <span className="text-mute">({count} review{count > 1 ? 's' : ''})</span>
    </>
  );
  return href
    ? <a href={href} className="inline-flex items-center gap-1.5 text-[14px] hover:underline">{body}</a>
    : <span className="inline-flex items-center gap-1.5 text-[13px]">{body}</span>;
}

const WORDS = ['', 'Poor', 'Fair', 'Good', 'Very good', 'Excellent'];

/** Pick 1 to 5 stars. */
export function StarInput({ value, onChange, error }) {
  return (
    <fieldset>
      <legend className="field-label mb-2">Your rating{value ? <span className="ml-2 normal-case tracking-normal text-forest">{WORDS[value]}</span> : null}</legend>
      <div className="flex gap-1 text-forest">
        {[1, 2, 3, 4, 5].map((n) => (
          <label key={n} className="cursor-pointer p-1 has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-forest">
            <input type="radio" name="rating" value={n} checked={value === n} onChange={() => onChange(n)} className="sr-only" />
            <span className="sr-only">{n} star{n > 1 ? 's' : ''}, {WORDS[n]}</span>
            <Star size={28} fill={value >= n ? 1 : 0} />
          </label>
        ))}
      </div>
      {error && <p className="mt-1 text-[13px] font-semibold text-bad">{error}</p>}
    </fieldset>
  );
}
