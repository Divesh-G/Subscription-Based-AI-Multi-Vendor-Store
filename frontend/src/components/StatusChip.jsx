/** Small uppercase status label with band colour (prototype `.st`). */
const TONES = {
  g: 'text-good border-good',
  a: 'text-warn border-warn',
  r: 'text-bad border-bad',
  n: 'text-mute border-line',
  f: 'bg-forest text-ivory border-forest',
  t: 'bg-terra text-white border-terra',
};

export const VENDOR_STATUS = {
  pending: ['Waiting', 'a'],
  active: ['Active', 'g'],
  rejected: ['Rejected', 'r'],
  suspended: ['Suspended', 'n'],
};

export default function StatusChip({ tone = 'n', children }) {
  return (
    <span className={`inline-block whitespace-nowrap border-[1.5px] px-2 py-1.5 text-[11px] font-extrabold uppercase leading-none tracking-[.07em] ${TONES[tone]}`}>
      {children}
    </span>
  );
}
