/**
 * V6 Trust Score detail (/vendor/trust-score): the score, what it is made of, the last 12 weeks
 * and what to improve first. GET vendor/trust-score/ (apps/trust).
 */
import { useEffect, useState } from 'react';
import DashShell from '../../components/DashShell.jsx';
import StatusChip from '../../components/StatusChip.jsx';
import { BigScore, TrustBars } from '../../components/Trust.jsx';
import { api } from '../../lib/api.js';

const BAND_CHIP = { good: 'g', warn: 'a', bad: 'r' };

/** Weekly scores as a line. The y-axis covers the scores shown (and the 60 / 80 band lines
 *  when they are near), so small changes are visible. Needs at least two weeks. */
function Trend({ points }) {
  if (points.length < 2) {
    return <p className="mt-6 border-t border-line pt-4 text-[13px] text-mute">The weekly trend appears after a second week.</p>;
  }
  const W = 400, H = 120, pad = 10;
  const scores = points.map((p) => p.score);
  const lo = Math.max(0, Math.floor((Math.min(...scores) - 8) / 10) * 10);
  const hi = Math.min(100, Math.ceil((Math.max(...scores) + 4) / 10) * 10);
  const x = (i) => pad + (i * (W - 2 * pad)) / (points.length - 1);
  const y = (v) => H - pad - ((v - lo) / (hi - lo || 1)) * (H - 2 * pad);
  const last = points.length - 1;
  return (
    <figure className="mt-6">
      <svg viewBox={`0 0 ${W} ${H}`} className="h-[120px] w-full" preserveAspectRatio="none" role="img"
        aria-label={`Trust Score by week: ${scores.join(', ')}`}>
        {[80, 60].filter((b) => b > lo && b < hi).map((b) => (
          <line key={b} x1="0" x2={W} y1={y(b)} y2={y(b)} stroke="#D8D1C0" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />
        ))}
        <polyline points={points.map((p, i) => `${x(i)},${y(p.score)}`).join(' ')} fill="none" stroke="#20251F" strokeWidth="2.5" vectorEffect="non-scaling-stroke" />
        <circle cx={x(last)} cy={y(scores[last])} r="4" fill="#AE563C" />
      </svg>
      <figcaption className="mt-1 flex justify-between text-[12.5px] text-mute">
        <span>Last {points.length} weeks, {scores[0]} to {scores[last]}</span><span>Scale {lo} to {hi}; dashed: 80 and 60</span>
      </figcaption>
    </figure>
  );
}

export default function TrustScore() {
  const [d, setD] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => { api('/vendor/trust-score/').then(setD).catch((e) => setError(e.message)); }, []);

  const [good, warn] = d?.settings.bands || [80, 60];
  const bandLabel = d && (d.band === 'good' ? `Band: ${good} and above` : d.band === 'warn' ? `Band: ${warn} to ${good - 1}` : `Band: below ${warn}`);

  return (
    <DashShell role="vendor">
      <div className="mb-[22px] flex flex-wrap items-end justify-between gap-4">
        <h1 className="dash-title">Your Trust <em>Score</em></h1>
        {d && <StatusChip tone={BAND_CHIP[d.band]}>{bandLabel}</StatusChip>}
      </div>
      {error && <p role="alert" className="font-semibold text-bad">{error}</p>}
      {d && (
        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
          <section className="border border-line bg-white p-7" aria-label="Score">
            <div className="flex flex-wrap items-end gap-6">
              <BigScore trust={d} className="text-[96px]" />
              <p className="mb-2 max-w-[32ch] text-[15px] text-[#3b4239]">
                {d.is_new
                  ? `New shop: after ${d.settings.new_shop_orders} orders the score is based on your own record. Until then, parts without data use the marketplace average.`
                  : 'Customers see this on your store, next to your products and in the bag.'}
              </p>
            </div>
            <Trend points={d.trend} />
          </section>
          <section className="border border-line bg-white p-7" aria-labelledby="parts">
            <h2 id="parts" className="eyebrow mb-5">What the score is made of</h2>
            <TrustBars components={d.components} long />
            <p className="mt-5 text-[13.5px] text-mute">
              Few reviews are pulled toward the marketplace average (as if you had {d.settings.prior_weight} extra average reviews),
              so one 5-star review cannot top the list. Reply speed counts from when an order can be packed;
              {` ${d.settings.response_target_minutes} minutes or slower scores 0.`} Cancellations by the customer do not count against you.
            </p>
          </section>
          <section className="xl:col-span-2" aria-labelledby="tips">
            <h2 id="tips" className="mb-3 font-serif text-[26px] leading-none">Where to gain points</h2>
            {d.tips.length === 0 ? (
              <p className="border-t border-line py-5 text-mute">{d.is_new ? 'Tips appear once you have orders and reviews.' : 'Nothing to fix. Keep it up.'}</p>
            ) : (
              <ol className="border-t border-forest">
                {d.tips.map((t) => (
                  <li key={t.part} className="grid gap-2 border-b border-line py-4 sm:grid-cols-[200px_1fr_auto] sm:items-baseline">
                    <b>{{ rating: 'Rating', ontime: 'On-time delivery', noncancel: 'Cancellations', response: 'Reply speed' }[t.part]}</b>
                    <span className="text-[14.5px] text-[#3b4239]">{t.text}</span>
                    <span className="text-[13px] font-semibold text-mute">up to {t.points} point{t.points === 1 ? '' : 's'}</span>
                  </li>
                ))}
              </ol>
            )}
          </section>
        </div>
      )}
    </DashShell>
  );
}
