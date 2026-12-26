/**
 * Admin flagged products (/admin/flags): listings the Naive Bayes category check or the price check
 * held back when they were published (algorithm 5). "Looks fine, publish" or "Send back to vendor".
 * GET admin/flags/?status= · POST admin/flags/:product_id/approve|send-back/
 */
import { useCallback, useEffect, useState } from 'react';
import DashShell from '../../components/DashShell.jsx';
import Note from '../../components/Note.jsx';
import Photo from '../../components/Photo.jsx';
import StatusChip from '../../components/StatusChip.jsx';
import Tabs from '../../components/Tabs.jsx';
import { api } from '../../lib/api.js';
import { rs } from '../../lib/format.js';

const TABS = [['open', 'Waiting'], ['dismissed', 'Published anyway'], ['actioned', 'Sent back']];

function Evidence({ flag }) {
  const d = flag.detail;
  if (flag.reason === 'category') {
    return (
      <dl className="grid grid-cols-[150px_1fr] gap-y-1.5 text-[14px]">
        <dt className="text-mute">Vendor chose</dt><dd>{d.chosen}</dd>
        <dt className="text-mute">Naive Bayes says</dt><dd><b>{d.suggested}</b> ({Math.round(d.confidence * 100)}% sure)</dd>
      </dl>
    );
  }
  return (
    <dl className="grid grid-cols-[150px_1fr] gap-y-1.5 text-[14px]">
      <dt className="text-mute">Price</dt><dd><b>{rs(d.value)}</b></dd>
      <dt className="text-mute">Usual range</dt><dd>{rs(d.low)} to {rs(d.high)} ({d.n} live products)</dd>
      <dt className="text-mute">z of log price</dt><dd className="tabular-nums">{d.z} (limit ±3)</dd>
    </dl>
  );
}

function Item({ p, onDecide, busy }) {
  return (
    <article className="grid gap-5 border-t-[1.5px] border-forest pt-5 md:grid-cols-[110px_minmax(0,1fr)_auto]">
      <Photo src={p.image} alt="" caption="" />
      <div className="min-w-0">
        <p className="eyebrow mb-1.5">{p.shop} · {p.category_path}</p>
        <h3 className="font-bold">{p.title}</h3>
        <p className="mt-0.5 text-[14px] tabular-nums">{rs(p.price)}</p>
        {p.description && <p className="mt-2 line-clamp-2 text-[13.5px] text-mute">{p.description}</p>}
        <div className="mt-4 grid gap-4">
          {p.flags.map((f) => (
            <div key={f.id}>
              <p className="mb-2"><StatusChip tone="r">{f.reason === 'category' ? 'Category check' : 'Price check'}</StatusChip></p>
              <Evidence flag={f} />
              {f.decided_by && <p className="mt-1.5 text-[12.5px] text-mute">Decided by {f.decided_by}</p>}
            </div>
          ))}
        </div>
      </div>
      {p.status === 'flagged' && (
        <div className="flex flex-wrap items-start gap-2.5 md:flex-col">
          <button type="button" className="btn btn-solid btn-sm" disabled={busy} onClick={() => onDecide(p, 'approve')}>Looks fine, publish</button>
          <button type="button" className="btn btn-ghost btn-sm" disabled={busy} onClick={() => onDecide(p, 'send-back')}>Send back to vendor</button>
        </div>
      )}
    </article>
  );
}

export default function Flags() {
  const [status, setStatus] = useState('open');
  const [list, setList] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api(`/admin/flags/?status=${status}`).then(setList).catch((e) => setError(e.message));
  }, [status]);
  useEffect(load, [load]);

  async function decide(p, action) {
    setBusy(true);
    setError('');
    try {
      await api(`/admin/flags/${p.id}/${action}/`, { method: 'POST' });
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
        <h1 className="dash-title">Flagged products</h1>
        {counts.open > 0 && <StatusChip tone="a">{counts.open} waiting</StatusChip>}
      </div>
      <Note title="Why">When a product is published, a Naive Bayes model reads its title and description, and its price is compared with live products in the same category. If the category looks wrong or the price is far outside the usual range, the product waits here instead of going live.</Note>
      <Tabs label="Flag status" value={status} onChange={setStatus} items={TABS.map(([v, l]) => ({ value: v, label: `${l} ${counts[v] ?? ''}` }))} />
      {error && <p role="alert" className="mb-4 font-semibold text-bad">{error}</p>}
      {list && list.results.length === 0 && <p className="border-t border-line py-10 text-mute">Nothing here.</p>}
      <div className="grid gap-10">
        {list?.results.map((p) => <Item key={p.id} p={p} onDecide={decide} busy={busy} />)}
      </div>
    </DashShell>
  );
}
