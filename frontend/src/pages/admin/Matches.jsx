/**
 * A3 Match review (/admin/matches): listings scoring 60% to 85% wait here for a person to say
 * whether they are the same product. Automatic groupings can be undone from the "Grouped" tab.
 * GET admin/matches/?status= · POST admin/matches/:id/confirm|split/ (algorithm 4).
 */
import { useCallback, useEffect, useState } from 'react';
import DashShell from '../../components/DashShell.jsx';
import Note from '../../components/Note.jsx';
import Photo from '../../components/Photo.jsx';
import StatusChip from '../../components/StatusChip.jsx';
import Tabs from '../../components/Tabs.jsx';
import { api } from '../../lib/api.js';
import { rs } from '../../lib/format.js';

const TABS = [['borderline', 'Waiting'], ['auto', 'Grouped automatically'], ['confirmed', 'Confirmed'], ['rejected', 'Different']];
const pct = (x) => `${Math.round(Number(x) * 100)}%`;

function shown(part, side) {
  const v = part[side];
  if (v == null || v === '') return <span className="text-mute">—</span>;
  return `${v}${part.unit ? ` ${part.unit}` : ''}`;
}

function Pair({ m, onDecide, busy }) {
  const title = m.breakdown.find((p) => p.key === 'title');
  return (
    <article className="border-t-[1.5px] border-forest pt-5">
      <div className="grid gap-4 md:grid-cols-2">
        {[['A', m.a], ['B', m.b]].map(([k, x]) => (
          <section key={k} className="border border-line bg-white p-4">
            <h3 className="eyebrow mb-3">Listing {k} · {x.vendor.shop_name}</h3>
            <div className="grid grid-cols-[96px_1fr] gap-4">
              <Photo src={x.image} alt="" caption="" ratio="aspect-square" />
              <div>
                <p className="font-bold">{x.title}</p>
                <p className="mt-1 text-[14px] tabular-nums">{rs(x.price)}</p>
              </div>
            </div>
          </section>
        ))}
      </div>
      <div className="mt-4 overflow-x-auto border border-line bg-white">
        <table className="tbl min-w-[560px]">
          <thead><tr><th>Attribute</th><th>A</th><th>B</th><th className="text-right">Weight</th><th className="text-right">Score</th></tr></thead>
          <tbody>
            {m.breakdown.filter((p) => p.key !== 'title').map((p) => (
              <tr key={p.key}>
                <td>{p.label}</td><td>{shown(p, 'a')}</td><td>{shown(p, 'b')}</td>
                <td className="text-right tabular-nums">{pct(p.weight)}</td>
                <td className={`text-right tabular-nums ${p.similarity < 1 ? 'font-bold text-warn' : ''}`}>{Number(p.similarity).toFixed(2)}</td>
              </tr>
            ))}
            {title && <tr><td>{title.label}</td><td colSpan="2">cosine {Number(title.similarity).toFixed(2)}</td><td className="text-right tabular-nums">{pct(title.weight)}</td><td className="text-right tabular-nums">{Number(title.similarity).toFixed(2)}</td></tr>}
            <tr className="bg-sand-lt/50"><td><b>Match score</b></td><td colSpan="3" /><td className="text-right tabular-nums"><b>{pct(m.score)}</b></td></tr>
          </tbody>
        </table>
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        {m.status !== 'confirmed' && m.status !== 'auto' && (
          <button type="button" className="btn btn-solid btn-sm" disabled={busy} onClick={() => onDecide(m, 'confirm')}>Same product, group them</button>
        )}
        {m.status !== 'rejected' && (
          <button type="button" className="btn btn-ghost btn-sm" disabled={busy} onClick={() => onDecide(m, 'split')}>{m.status === 'borderline' ? 'Different products' : 'Not the same, ungroup'}</button>
        )}
        {m.decided_by && <span className="text-[13px] text-mute">Decided by {m.decided_by}</span>}
      </div>
    </article>
  );
}

export default function Matches() {
  const [status, setStatus] = useState('borderline');
  const [list, setList] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api(`/admin/matches/?status=${status}`).then(setList).catch((e) => setError(e.message));
  }, [status]);
  useEffect(load, [load]);

  async function decide(m, action) {
    setBusy(true);
    setError('');
    try {
      await api(`/admin/matches/${m.id}/${action}/`, { method: 'POST' });
      load();
    } catch (e) {
      setError(e.field('status') || e.message);
    } finally {
      setBusy(false);
    }
  }

  const counts = list?.counts || {};
  return (
    <DashShell role="admin">
      <div className="mb-[22px] flex flex-wrap items-end justify-between gap-4">
        <h1 className="dash-title">Match review</h1>
        {counts.borderline > 0 && <StatusChip tone="a">{counts.borderline} waiting</StatusChip>}
      </div>
      <Note title="Why">Listings scoring between 60% and 85% are not grouped automatically. Confirm whether they are the same product. Grouped listings share one compare page.</Note>
      <Tabs label="Match status" value={status} onChange={setStatus} items={TABS.map(([v, l]) => ({ value: v, label: `${l} ${counts[v] ?? ''}` }))} />
      {error && <p role="alert" className="mb-4 font-semibold text-bad">{error}</p>}
      {list && list.results.length === 0 && <p className="border-t border-line py-10 text-mute">Nothing here.</p>}
      <div className="grid gap-10">
        {list?.results.map((m) => <Pair key={m.id} m={m} onDecide={decide} busy={busy} />)}
      </div>
    </DashShell>
  );
}
