/**
 * Seller plan choice (optional vendor plans, VENDOR_PLANS_ENABLED). Used by V1 Apply and /vendor/plan.
 * Prices, lengths and listing limits come from the API (admin-editable data).
 */
import { rs } from '../lib/format.js';

function per(p) {
  return p.period_days >= 360 ? 'year' : p.period_days >= 28 && p.period_days <= 31 ? 'month' : `${p.period_days} days`;
}

/** saving = shorter plan price × (this length ÷ its length) − this price */
function saving(p, plans) {
  const shorter = plans.filter((x) => x.period_days < p.period_days).sort((a, b) => a.period_days - b.period_days)[0];
  if (!shorter) return `Up to ${p.listing_limit} live products`;
  const saved = Math.round(Number(shorter.price) * (p.period_days / shorter.period_days) - Number(p.price));
  return `${saved > 0 ? `Save ${rs(saved)}, ` : ''}up to ${p.listing_limit} live products`;
}

export default function PlanPicker({ plans, value, onChange, legend = 'Plan' }) {
  return (
    <fieldset className="border-t-[1.5px] border-forest">
      <legend className="sr-only">{legend}</legend>
      {plans.map((p) => (
        <label key={p.id} className={`flex min-h-[68px] cursor-pointer items-center gap-4 border-b border-line px-1 py-3.5 ${value === p.id ? 'bg-sand-lt/60' : ''}`}>
          <input type="radio" name="vendor-plan" checked={value === p.id} onChange={() => onChange(p.id)} className="h-4 w-4 accent-forest" />
          <span className="min-w-0 flex-1"><b className="block text-[16px]">{p.name}</b><small className="text-[13.5px] text-mute">{saving(p, plans)}</small></span>
          <b className="whitespace-nowrap text-[16px] tabular-nums">{rs(p.price)} / {per(p)}</b>
        </label>
      ))}
    </fieldset>
  );
}
