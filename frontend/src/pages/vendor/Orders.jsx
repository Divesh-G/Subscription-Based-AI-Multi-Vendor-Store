/** V5 Vendor orders (/vendor/orders): tabs by status, Plus orders first, move status forward. */
import { useCallback, useEffect, useState } from 'react';
import DashShell from '../../components/DashShell.jsx';
import { ORDER_STATUS } from '../../components/OrderStatus.jsx';
import StatusChip from '../../components/StatusChip.jsx';
import Tabs from '../../components/Tabs.jsx';
import { api } from '../../lib/api.js';
import { optionText, rs } from '../../lib/format.js';

const TABS = ['placed', 'packed', 'shipped', 'delivered', 'cancelled'];
const ACTION = { packed: 'Mark packed', shipped: 'Mark shipped', delivered: 'Mark delivered' };

export default function Orders() {
  const [status, setStatus] = useState('placed');
  const [q, setQ] = useState('');
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(null);

  const load = useCallback(() => {
    const params = new URLSearchParams({ status });
    if (q.trim()) params.set('q', q.trim());
    return api(`/vendor/orders/?${params}`).then(setData).catch((e) => setError(e.message));
  }, [status, q]);

  useEffect(() => {
    load();
  }, [load]);

  async function move(order, next) {
    if (next === 'cancelled' && !window.confirm(`Cancel order ${order.number}? The stock goes back, and cancellations lower your Trust Score.`)) return;
    setBusy(order.id);
    setError('');
    try {
      await api(`/vendor/orders/${order.id}/status/`, { method: 'PATCH', body: { status: next } });
      await load();
    } catch (e) {
      setError(e.field('status') || e.message);
    } finally {
      setBusy(null);
    }
  }

  const counts = data?.counts || {};

  return (
    <DashShell role="vendor">
      <div className="mb-[22px] flex flex-wrap items-end justify-between gap-4">
        <h1 className="dash-title">Orders</h1>
        <label className="w-full max-w-[240px]">
          <span className="sr-only">Search order number</span>
          <input type="search" className="inp" placeholder="Search order number" value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
      </div>
      <Tabs label="Order status" value={status} onChange={setStatus} items={TABS.map((s) => ({ value: s, label: `${ORDER_STATUS[s][0]} ${counts[s] ?? ''}` }))} />
      {error && <p role="alert" className="mb-4 font-semibold text-bad">{error}</p>}
      {data && data.results.length === 0 ? (
        <p className="py-10 text-mute">No {ORDER_STATUS[status][0].toLowerCase()} orders.</p>
      ) : (
        <>
          <div className="overflow-x-auto border border-line">
            <table className="tbl min-w-[880px]">
              <thead>
                <tr><th>Order</th><th>Customer</th><th>Items</th><th>Payment</th><th className="text-right">Total</th><th>Priority</th><th><span className="sr-only">Actions</span></th></tr>
              </thead>
              <tbody>
                {data?.results.map((o) => {
                  const forward = o.next_actions.find((a) => a !== 'cancelled');
                  return (
                    <tr key={o.id}>
                      <td className="whitespace-nowrap font-bold">
                        {o.number}
                        <span className="block text-[12px] font-normal text-mute">{new Date(o.placed_at).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })}</span>
                      </td>
                      <td>{o.customer.name}<span className="block text-[12.5px] text-mute">{o.customer.phone} · {o.customer.address}</span></td>
                      <td className="text-[13.5px]">
                        {o.items.map((i, n) => (
                          <span key={n} className="block">{i.title} × {i.qty}{optionText(i.options) && <span className="text-mute"> ({optionText(i.options)})</span>}</span>
                        ))}
                      </td>
                      <td className="text-[13.5px]">{o.payment_method}<span className="block capitalize text-mute">{o.payment_status}</span></td>
                      <td className="whitespace-nowrap text-right tabular-nums">{rs(o.total)}</td>
                      <td>{o.is_plus ? <StatusChip tone="t">Plus</StatusChip> : <StatusChip tone="n">Standard</StatusChip>}</td>
                      <td className="whitespace-nowrap text-right">
                        {forward && (
                          <button type="button" className={`btn btn-sm ${o.is_plus ? 'btn-dark' : 'btn-ghost'}`} disabled={busy === o.id} onClick={() => move(o, forward)}>
                            {ACTION[forward]}
                          </button>
                        )}
                        {!forward && o.status === 'placed' && o.payment_status === 'unpaid' && (
                          <span className="text-[13px] text-mute">Awaiting payment</span>
                        )}
                        {o.next_actions.includes('cancelled') && (
                          <button type="button" className="ml-3 text-[13px] font-semibold underline underline-offset-4" disabled={busy === o.id} onClick={() => move(o, 'cancelled')}>
                            Cancel
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {status === 'placed' && <p className="mt-3 text-[13px] text-mute">Plus orders are listed first and should be packed first.</p>}
        </>
      )}
    </DashShell>
  );
}
