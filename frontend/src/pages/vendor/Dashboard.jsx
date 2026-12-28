/**
 * V2 Vendor dashboard (/vendor): stat strip, orders to pack (Plus first), Trust Score summary, low stock.
 */
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../auth/AuthContext.jsx';
import DashShell from '../../components/DashShell.jsx';
import Note from '../../components/Note.jsx';
import StatusChip from '../../components/StatusChip.jsx';
import { api } from '../../lib/api.js';
import { rs } from '../../lib/format.js';
import { BigScore, TrustBars } from '../../components/Trust.jsx';

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening';
}

export default function Dashboard() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [queue, setQueue] = useState([]);
  const [error, setError] = useState('');

  useEffect(() => {
    api('/vendor/summary/').then(setData).catch((e) => setError(e.message));
    api('/vendor/orders/?status=placed').then((d) => setQueue(d.results.slice(0, 5))).catch(() => {});
  }, []);

  const firstName = (user.name || '').split(' ')[0] || 'there';
  const s = data?.stats;

  return (
    <DashShell role="vendor">
      <div className="mb-[22px] flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="eyebrow">{data?.shop.shop_name || user.shop?.shop_name}</span>
          <h1 className="dash-title mt-2">{greeting()}, <em>{firstName}</em></h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <StatusChip tone="g">Shop active</StatusChip>
          {data?.plan?.can_sell && (
            <Link to="/vendor/plan" aria-label="Seller plan"><StatusChip tone="n">{data.plan.plan ? `${data.plan.plan.name} plan · ` : 'Plan · '}{data.plan.days_left} day{data.plan.days_left === 1 ? '' : 's'} left</StatusChip></Link>
          )}
        </div>
      </div>
      {error && <p role="alert" className="font-semibold text-bad">{error}</p>}
      {data?.plan && !data.plan.can_sell && (
        <Note title={data.plan.status === 'expired' ? 'Plan ended' : 'Pay to start selling'}>
          Customers cannot see your products until a plan period is paid. <Link to="/vendor/plan" className="font-bold underline underline-offset-4">Pay for your plan</Link>
        </Note>
      )}
      {s && (
        <dl className="mb-6 grid border border-line bg-white sm:grid-cols-3">
          {[
            ['Sales this month', rs(s.sales_this_month)],
            ['Orders to pack', s.orders_to_pack, s.plus_to_pack ? `${s.plus_to_pack} Plus` : ''],
            ['Live products', s.active_products],
          ].map(([label, value, note], i) => (
            <div key={label} className={`px-5 py-[18px] ${i ? 'border-t border-line sm:border-l sm:border-t-0' : ''}`}>
              <dt className="mb-2 text-[11px] font-extrabold uppercase tracking-[.1em] text-mute">{label}</dt>
              <dd className="font-serif text-[38px] leading-none tracking-[-.02em]">
                {value}{note && <i className="ml-1.5 font-sans text-[13px] font-semibold not-italic text-mute">{note}</i>}
              </dd>
            </div>
          ))}
        </dl>
      )}
      <div className="grid items-start gap-[clamp(24px,4vw,48px)] xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <section aria-labelledby="to-pack">
          <div className="mb-4 flex items-end justify-between">
            <h2 id="to-pack" className="font-serif text-[26px] leading-none">Orders to pack</h2>
            <Link to="/vendor/orders" className="text-[14px] font-bold underline underline-offset-4">All orders</Link>
          </div>
          {queue.length === 0 ? (
            <p className="border-t border-line py-8 text-mute">Nothing to pack right now.</p>
          ) : (
            <div className="overflow-x-auto border border-line">
              <table className="tbl min-w-[480px]">
                <thead><tr><th>Order</th><th>Items</th><th className="text-right">Total</th></tr></thead>
                <tbody>
                  {queue.map((o) => (
                    <tr key={o.id}>
                      <td className="whitespace-nowrap font-bold">{o.number} {o.is_plus && <StatusChip tone="t">Plus</StatusChip>}</td>
                      <td className="text-[13.5px]">{o.items.map((i) => `${i.title} × ${i.qty}`).join(', ')}</td>
                      <td className="whitespace-nowrap text-right tabular-nums">{rs(o.total)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="mt-3 text-[13px] text-mute">Plus orders are listed first and should be packed first.</p>
        </section>
        <section aria-label="Trust Score and stock" className="grid gap-5">
          {data?.trust && (
            <div className="border border-line bg-white p-5">
              <div className="mb-4 flex items-end justify-between">
                <h2 className="eyebrow">Trust Score{data.trust.is_new && ' · New shop'}</h2>
                <Link to="/vendor/trust-score" className="text-[14px] font-bold underline underline-offset-4">Details</Link>
              </div>
              <div className="flex items-center gap-5">
                <BigScore trust={data.trust} />
                <div className="min-w-0 flex-1"><TrustBars components={data.trust.components} /></div>
              </div>
            </div>
          )}
          {data?.low_stock.length > 0 ? (
            <Note title="Low stock">
              {data.low_stock.map((p) => (
                <span key={p.id} className="block">
                  <Link to={`/vendor/products/${p.id}/edit`} className="underline underline-offset-4">{p.title}</Link>: {p.stock} left
                </span>
              ))}
            </Note>
          ) : data && (
            <p className="text-[14px] text-mute">{s?.active_products ? 'All live products have more than 5 in stock.' : 'No live products yet.'}</p>
          )}
        </section>
      </div>
    </DashShell>
  );
}
