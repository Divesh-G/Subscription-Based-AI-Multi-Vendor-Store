/**
 * Admin refunds (/admin/refunds): money paid online for shop orders that were then cancelled
 * (backend orders/refunds.py). Khalti and eSewa run in sandbox, so the admin sends the money back
 * by hand in the gateway's merchant panel, then marks it done here.
 * GET admin/refunds/?status=due|done · POST admin/refunds/:number/done/
 */
import { useCallback, useEffect, useState } from 'react';
import DashShell from '../../components/DashShell.jsx';
import Note from '../../components/Note.jsx';
import StatusChip from '../../components/StatusChip.jsx';
import Tabs from '../../components/Tabs.jsx';
import { api } from '../../lib/api.js';
import { rs } from '../../lib/format.js';

const TABS = [['due', 'To send'], ['done', 'Sent']];
const day = (d) => new Date(d).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });

export default function Refunds() {
  const [status, setStatus] = useState('due');
  const [list, setList] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState('');

  const load = useCallback(() => {
    setList(null);
    api(`/admin/refunds/?status=${status}`).then(setList).catch((e) => setError(e.message));
  }, [status]);
  useEffect(load, [load]);

  async function done(r) {
    if (!window.confirm(`Mark ${rs(r.refund_due)} for ${r.number} as sent back? Do this only after you have refunded it in ${r.payment_method}.`)) return;
    setBusy(r.number);
    setError('');
    try {
      await api(`/admin/refunds/${r.number}/done/`, { method: 'POST' });
      load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy('');
    }
  }

  return (
    <DashShell role="admin">
      <div className="mb-[22px] flex flex-wrap items-end justify-between gap-4">
        <h1 className="dash-title">Refunds</h1>
        {status === 'due' && list?.length > 0 && <StatusChip tone="a">{list.length} to send</StatusChip>}
      </div>
      <Note title="Why">
        When a shop order that was paid with Khalti or eSewa is cancelled, its total is owed back to the customer. Send it back in the
        gateway&apos;s merchant panel, then mark it sent here. The customer sees &quot;Refund due&quot; on their order until then.
      </Note>
      <Tabs label="Refund status" value={status} onChange={setStatus} items={TABS.map(([v, l]) => ({ value: v, label: l }))} />
      {error && <p role="alert" className="mb-4 font-semibold text-bad">{error}</p>}
      {list && list.length === 0 && <p className="border-t border-line py-10 text-mute">Nothing here.</p>}
      {list?.length > 0 && (
        <div className="overflow-x-auto border border-line">
          <table className="tbl min-w-[820px]">
            <thead>
              <tr><th>Order</th><th>Customer</th><th>Paid with</th><th>Cancelled</th><th className="text-right">{status === 'due' ? 'To send back' : 'Sent back'}</th><th><span className="sr-only">Action</span></th></tr>
            </thead>
            <tbody>
              {list.map((r) => (
                <tr key={r.number}>
                  <td className="whitespace-nowrap"><b>{r.number}</b><span className="block text-[12.5px] text-mute">{day(r.created_at)}</span></td>
                  <td>{r.customer}<span className="block text-[12.5px] text-mute">{r.email}</span></td>
                  <td className="whitespace-nowrap">{r.payment_method}{r.gateway_txn && <span className="block text-[12.5px] text-mute">Ref. {r.gateway_txn}</span>}</td>
                  <td className="text-[13.5px]">{r.cancelled.map((o) => `${o.shop} (${rs(o.total)})`).join(', ')}</td>
                  <td className="whitespace-nowrap text-right font-bold tabular-nums">
                    {rs(status === 'due' ? r.refund_due : r.refunded_amount)}
                    {status === 'done' && r.refunded_at && <span className="block text-[12.5px] font-normal text-mute">{day(r.refunded_at)}</span>}
                  </td>
                  <td className="text-right">
                    {status === 'due' && (
                      <button type="button" className="btn btn-solid btn-sm" disabled={!!busy} onClick={() => done(r)}>
                        {busy === r.number ? 'Saving…' : 'Mark sent'}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </DashShell>
  );
}
