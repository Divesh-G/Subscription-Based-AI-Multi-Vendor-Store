/**
 * C4 Compare sellers (/products/:slug/compare): the customer's needs, the best pick with a reason,
 * every offer scored, and similar products. GET products/:slug/compare/ (algorithm 4).
 */
import { useEffect, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import SiteFooter from '../../components/SiteFooter.jsx';
import SiteHeader from '../../components/SiteHeader.jsx';
import StatusChip from '../../components/StatusChip.jsx';
import { TrustBadge } from '../../components/Trust.jsx';
import { api } from '../../lib/api.js';
import { rs } from '../../lib/format.js';

const RANKS = [['cheapest', 'Cheapest'], ['balanced', 'Balanced'], ['trusted', 'Most trusted']];
const LABELS = { best: ['Best overall', 'f'], cheapest: ['Cheapest', 'a'], trusted: ['Most trusted', 'g'] };
const RAMS = [4, 6, 8, 12];

function budgets(offers) {
  const prices = offers.map((o) => Number(o.price));
  if (!prices.length) return [];
  const step = (n) => Math.ceil(n / 5000) * 5000;
  return [...new Set([step(Math.min(...prices) + 1), step(Math.max(...prices) + 1)])];
}

function Chip({ on, children, onClick }) {
  return <button type="button" className="chip" aria-pressed={on} onClick={onClick}>{children}</button>;
}

function Delivery({ o }) {
  return <>{o.days} days · {o.fee === 0 ? 'free with Plus' : rs(o.fee)}</>;
}

export default function Compare() {
  const { slug } = useParams();
  const [params, setParams] = useSearchParams();
  const [d, setD] = useState(null);
  const [error, setError] = useState('');
  const [opts, setOpts] = useState([]);

  useEffect(() => {
    api(`/products/${slug}/compare/?${params.toString()}`)
      .then((x) => { setD(x); setOpts((old) => (old.length ? old : budgets(x.offers))); })
      .catch((e) => setError(e.status === 404 ? 'This product is not available.' : e.message));
  }, [slug, params]);

  function set(key, value) {
    const next = new URLSearchParams(params);
    value === '' || value == null ? next.delete(key) : next.set(key, value);
    setParams(next, { replace: true });
  }

  if (error) {
    return (<><SiteHeader /><main className="mx-auto max-w-6xl px-6 py-24 text-center"><h1 className="page-title">{error}</h1></main><SiteFooter /></>);
  }

  const budget = params.get('budget') || '';
  const minRam = params.get('min_ram') || '';
  const rank = params.get('rank') || 'balanced';
  const best = d?.best_pick;
  const product = d?.product;
  const s = d?.specs || {};
  const summary = [s.ram && `${s.ram} GB RAM`, s.storage && `${s.storage} GB`, d && `${d.offers.length} seller${d.offers.length === 1 ? '' : 's'}`].filter(Boolean).join(' · ');

  return (
    <>
      <SiteHeader />
      <main className="mx-auto max-w-6xl px-6 pb-20 pt-8">
        <p className="eyebrow mb-3">{product ? <Link to={`/products/${product.slug}`} className="hover:underline">{product.category}</Link> : ' '} / Compare sellers</p>
        <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
          <h1 className="page-title">{product?.title || ' '} <em>offers</em></h1>
          <span className="font-semibold text-mute">{summary}</span>
        </div>

        {d && (
          <section className="flex flex-wrap items-end gap-x-10 gap-y-5 border border-line bg-white p-5" aria-label="Your needs">
            <fieldset>
              <legend className="field-label mb-2">Budget</legend>
              <div className="flex flex-wrap gap-2">
                {opts.map((b) => <Chip key={b} on={budget === String(b)} onClick={() => set('budget', budget === String(b) ? '' : b)}>Under {rs(b)}</Chip>)}
                <Chip on={!budget} onClick={() => set('budget', '')}>Any</Chip>
              </div>
            </fieldset>
            {d.needs_available.min_ram && (
              <fieldset>
                <legend className="field-label mb-2">Minimum RAM</legend>
                <div className="flex flex-wrap gap-2">
                  {RAMS.map((r) => <Chip key={r} on={minRam === String(r)} onClick={() => set('min_ram', minRam === String(r) ? '' : r)}>{r} GB</Chip>)}
                </div>
              </fieldset>
            )}
            <fieldset>
              <legend className="field-label mb-2">Rank by</legend>
              <div className="flex" role="radiogroup">
                {RANKS.map(([v, l], i) => (
                  <button key={v} type="button" role="radio" aria-checked={rank === v} onClick={() => set('rank', v === 'balanced' ? '' : v)}
                    className={`min-h-[36px] border-[1.5px] px-3 text-[13.5px] font-semibold ${i ? '-ml-[1.5px]' : ''} ${rank === v ? 'z-10 border-forest bg-forest text-ivory' : 'border-line bg-white'}`}>{l}</button>
                ))}
              </div>
            </fieldset>
          </section>
        )}

        {d && (
          <div className="mt-4 grid gap-3 border border-forest bg-forest p-5 text-ivory sm:grid-cols-[auto_1fr] sm:items-baseline">
            <b className="text-[11px] font-extrabold uppercase tracking-[.1em] text-terra-lt">{best ? 'Best overall' : 'No best pick'}</b>
            <p className="text-[14.5px]">
              {best && <b className="mr-1 text-[17px]">{best.vendor.shop_name}, {rs(best.price)}.</b>} {d.reason}
            </p>
          </div>
        )}

        {d && (
          <div className="mt-6 overflow-x-auto border border-line bg-white">
            <table className="tbl min-w-[860px]">
              <thead>
                <tr><th>Seller</th><th className="text-right">Price</th><th>Trust</th><th className="text-right">Rating</th><th>Delivery</th><th className="text-right">Feature fit</th><th className="text-right">Score</th><th /></tr>
              </thead>
              <tbody>
                {d.offers.map((o) => {
                  const isBest = o.labels.includes('best');
                  return (
                    <tr key={o.product.id} className={isBest ? 'bg-sand-lt/50' : o.eligible ? '' : 'text-mute'}>
                      <td>
                        <Link to={`/vendors/${o.vendor.slug}`} className="font-bold hover:underline">{o.vendor.shop_name}</Link>
                        <div className="mt-1 flex flex-wrap gap-1.5">
                          {o.labels.map((l) => <StatusChip key={l} tone={LABELS[l][1]}>{LABELS[l][0]}</StatusChip>)}
                          {!o.eligible && <StatusChip tone="r">Not eligible for best pick</StatusChip>}
                        </div>
                      </td>
                      <td className="whitespace-nowrap text-right tabular-nums">{isBest ? <b>{rs(o.price)}</b> : rs(o.price)}</td>
                      <td><TrustBadge trust={o.vendor.trust} label={false} size="sm" /></td>
                      <td className="text-right tabular-nums">{o.rating != null ? Number(o.rating).toFixed(1) : <span className="text-mute">none yet</span>}</td>
                      <td className="whitespace-nowrap"><Delivery o={o} /></td>
                      <td className="text-right tabular-nums">{Math.round(o.values.fit * 100)}%</td>
                      <td className="text-right tabular-nums">{isBest ? <b>{Math.round(o.score)}</b> : Math.round(o.score)}</td>
                      <td className="text-right"><Link to={`/products/${o.product.slug}`} className={`btn btn-sm ${isBest ? 'btn-solid' : 'btn-ghost'}`}>Choose</Link></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
        <p className="mt-2 text-[13px] text-mute">
          Score = price, Trust Score, rating, delivery and how well each offer meets your needs, weighted by “Rank by”.
          Shops with a Trust Score below 60 are shown but are never the best pick.
        </p>

        {d?.alternatives.items.length > 0 && (
          <section className="mt-12" aria-labelledby="alts">
            <h2 id="alts" className="section-title">Similar products to consider</h2>
            <div className="overflow-x-auto border border-line bg-white">
              <table className="tbl min-w-[640px]">
                <thead>
                  <tr>
                    <th>Specification</th>
                    <th>{product.title}</th>
                    {d.alternatives.items.map((a) => (
                      <th key={a.product.id}>
                        <Link to={`/products/${a.product.slug}`} className="normal-case tracking-normal text-forest underline underline-offset-2">{a.product.title}</Link>
                        <span className={`mt-1 block normal-case tracking-normal ${a.price_diff > 0 ? 'text-warn' : 'text-good'}`}>
                          {a.price_diff === 0 ? 'Same price' : `${rs(Math.abs(a.price_diff))} ${a.price_diff > 0 ? 'more' : 'cheaper'}`}{a.notes.length ? `, ${a.notes.join(', ').toLowerCase()}` : ''}
                        </span>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  <tr><td><b>Price</b></td><td>{rs(product.price)}</td>{d.alternatives.items.map((a) => <td key={a.product.id}>{rs(a.product.price)}</td>)}</tr>
                  {d.alternatives.fields.map((f) => (
                    <tr key={f.key}>
                      <td><b>{f.label}</b></td>
                      <td>{s[f.key] != null ? `${s[f.key]} ${f.unit}` : '—'}</td>
                      {d.alternatives.items.map((a) => {
                        const v = a.specs?.[f.key];
                        const diff = v != null && s[f.key] != null && Number(v) !== Number(s[f.key]);
                        const better = diff && Number(v) > Number(s[f.key]);
                        return <td key={a.product.id} className={diff ? (better ? 'bg-[#DCEBDD] font-bold' : 'bg-[#F6EAC8] font-bold') : ''}>{v != null ? `${v} ${f.unit}` : '—'}</td>;
                      })}
                    </tr>
                  ))}
                  <tr><td><b>Feature similarity</b></td><td>Reference</td>{d.alternatives.items.map((a) => <td key={a.product.id}><b>{Math.round(a.similarity * 100)}%</b></td>)}</tr>
                </tbody>
              </table>
            </div>
          </section>
        )}
      </main>
      <SiteFooter />
    </>
  );
}
