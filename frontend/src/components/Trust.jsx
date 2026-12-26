/**
 * Trust Score pieces (algorithm 2, apps/trust): the badge next to a shop name and the bars
 * that show what the score is made of. Data comes from the API; nothing is calculated here.
 */

const TONE = { good: 'text-good border-good', warn: 'text-warn border-warn', bad: 'text-bad border-bad' };
const TEXT = { good: 'text-good', warn: 'text-warn', bad: 'text-bad' };

export const PARTS = {
  rating: { label: 'Rating', long: 'Rating (Bayesian)', shown: (v) => `${Number(v).toFixed(1)} / 5` },
  ontime: { label: 'On time', long: 'Delivered on time', shown: (v) => `${v}%` },
  noncancel: { label: 'Cancels', long: 'Orders cancelled by the shop', shown: (v) => `${v}%` },
  response: { label: 'Reply', long: 'Reply speed (pack or answer)', shown: (v) => `${v} min` },
};

export function bandText(band) {
  return { good: 'Trusted', warn: 'Fair', bad: 'Low' }[band] || '';
}

/** [91] Trust Score, or "New shop" for shops with fewer than 5 orders. */
export function TrustBadge({ trust, label = true, size = 'md' }) {
  if (!trust) return null;
  const box = size === 'sm' ? 'h-[24px] min-w-[32px] text-[12px]' : 'h-[28px] min-w-[38px] text-[13px]';
  return (
    <span className="inline-flex items-center gap-2 text-[13px] font-extrabold" title={`Trust Score ${trust.score} of 100${trust.is_new ? ', new shop' : ''}`}>
      <i className={`inline-grid place-items-center border-[1.5px] px-1.5 not-italic tabular-nums ${box} ${TONE[trust.band]}`}>{trust.score}</i>
      {label && <span>{trust.is_new ? 'New shop' : 'Trust Score'}</span>}
      {!label && trust.is_new && <span className="text-[11px] font-bold uppercase tracking-[.08em] text-mute">New</span>}
    </span>
  );
}

/** Big score number in its band colour. */
export function BigScore({ trust, className = '' }) {
  return <span className={`font-serif text-[clamp(56px,6vw,84px)] leading-none tracking-[-.03em] tabular-nums ${TEXT[trust.band]} ${className}`}>{trust.score}</span>;
}

/** One row per part: label, a bar of how much of that part the shop earns, and the readable value.
 *  For cancellations the bar is the cancelled share (short is good), like the prototype. */
export function TrustBars({ components, long = false }) {
  return (
    <dl className={`grid items-center gap-x-3 gap-y-2.5 text-[13.5px] ${long ? 'grid-cols-[minmax(0,170px)_1fr_70px]' : 'grid-cols-[84px_1fr_56px]'}`}>
      {Object.entries(PARTS).map(([key, part]) => {
        const c = components[key];
        if (!c) return null;
        const width = key === 'noncancel' ? (c.shown ?? 0) : Math.round(c.value * 100);
        return (
          <div key={key} className="contents">
            <dt className="text-[#3b4239]">
              {long ? part.long : part.label}
              {long && <small className="block text-[12px] text-mute">weight {Math.round(c.weight * 100)}%</small>}
            </dt>
            <dd className="h-[6px] bg-sand-lt" aria-hidden="true"><i className="block h-full bg-forest" style={{ width: `${Math.min(100, width)}%` }} /></dd>
            <dd className="text-right font-semibold tabular-nums">
              {c.from_market ? <span className="font-normal text-mute" title="No data yet: the marketplace average is used">avg.</span> : part.shown(c.shown)}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}

/** "Why this shop is trusted" box used on the product page and the storefront. */
export function TrustCard({ trust, title = 'Trust Score', note = true }) {
  if (!trust) return null;
  return (
    <section className="border border-line bg-white p-5" aria-label={title}>
      <h2 className="eyebrow mb-4">{title}</h2>
      <div className="flex items-center gap-5">
        <BigScore trust={trust} />
        <div className="min-w-0 flex-1"><TrustBars components={trust.components} /></div>
      </div>
      {note && (
        <p className="mt-4 text-[12.5px] text-mute">
          {trust.is_new
            ? 'New shop: fewer than 5 orders so far, so parts without data use the marketplace average.'
            : `From ${trust.orders} order${trust.orders === 1 ? '' : 's'} and ${trust.reviews} review${trust.reviews === 1 ? '' : 's'}. Few reviews count less than many.`}
        </p>
      )}
    </section>
  );
}
