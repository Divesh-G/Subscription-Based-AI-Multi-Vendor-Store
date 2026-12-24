/** C10 Account (/account): orders with status tabs, saved addresses. Wishlist and Plus card come later. */
import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useAuth } from '../../auth/AuthContext.jsx';
import Note from '../../components/Note.jsx';
import { OrderChip } from '../../components/OrderStatus.jsx';
import SiteFooter from '../../components/SiteFooter.jsx';
import SiteHeader from '../../components/SiteHeader.jsx';
import Tabs from '../../components/Tabs.jsx';
import { api } from '../../lib/api.js';
import { rs } from '../../lib/format.js';

const TABS = [['', 'All'], ['active', 'Active'], ['delivered', 'Delivered'], ['cancelled', 'Cancelled']];

export default function Account() {
  const { user } = useAuth();
  const [params] = useSearchParams();
  const [section, setSection] = useState('orders');
  const [tab, setTab] = useState('');
  const [orders, setOrders] = useState(null);
  const [addresses, setAddresses] = useState([]);

  useEffect(() => {
    api(`/orders/${tab ? `?status=${tab}` : ''}`).then(setOrders);
  }, [tab]);
  useEffect(() => {
    api('/me/addresses/').then(setAddresses);
  }, []);

  const first = (user.name || '').split(' ')[0] || 'there';
  const nav = [['orders', 'Orders', tab ? '' : orders?.count], ['addresses', 'Addresses', addresses.length]];

  return (
    <>
      <SiteHeader />
      <main className="mx-auto max-w-6xl px-6 pb-20 pt-6">
        <p className="mb-[18px] text-[13px] text-mute"><Link to="/" className="hover:underline">Home</Link> / <b className="font-bold text-forest">Account</b></p>
        <h1 className="page-title mb-8">Hello, <em>{first}</em></h1>
        {params.get('payment') === 'failed' && (
          <Note title="Not paid">We could not confirm that payment, so no order was marked paid. Open the order below to try again.</Note>
        )}
        <div className="grid items-start gap-[clamp(24px,4vw,44px)] lg:grid-cols-[230px_minmax(0,1fr)]">
          <nav aria-label="Account" className="box py-3">
            {nav.map(([key, label, n]) => (
              <button
                key={key}
                type="button"
                onClick={() => setSection(key)}
                aria-current={section === key ? 'page' : undefined}
                className={`flex min-h-[44px] w-full items-center justify-between border-b border-line text-left text-[14.5px] ${section === key ? 'font-extrabold' : ''}`}
              >
                {label}<span className="text-mute">{n ?? ''}</span>
              </button>
            ))}
          </nav>

          {section === 'orders' ? (
            <section aria-label="Orders">
              <Tabs label="Order status" value={tab} onChange={setTab} items={TABS.map(([value, label]) => ({ value, label }))} />
              {orders && orders.results.length === 0 ? (
                <div className="py-10">
                  <p className="text-mute">No orders here yet.</p>
                  <Link to="/search" className="btn btn-ghost btn-sm mt-5">Start shopping</Link>
                </div>
              ) : (
                <div className="overflow-x-auto border border-line">
                  <table className="tbl min-w-[640px]">
                    <thead>
                      <tr><th>Order</th><th>Date</th><th>Shops</th><th className="text-right">Total</th><th>Status</th><th><span className="sr-only">Open</span></th></tr>
                    </thead>
                    <tbody>
                      {orders?.results.map((o) => (
                        <tr key={o.number}>
                          <td className="font-bold">{o.number}</td>
                          <td className="whitespace-nowrap">{new Date(o.created_at).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })}</td>
                          <td>{o.shops.join(', ')}</td>
                          <td className="whitespace-nowrap text-right tabular-nums">{rs(o.total)}</td>
                          <td><OrderChip status={o.status} /></td>
                          <td className="text-right">
                            {o.to_review > 0 && (
                              <Link to={`/orders/${o.number}`} className="mr-4 font-bold underline underline-offset-4">Review</Link>
                            )}
                            <Link to={`/orders/${o.number}`} className="underline underline-offset-4">{['cancelled', 'delivered'].includes(o.status) ? 'View' : 'Track'}</Link>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          ) : (
            <section aria-label="Addresses">
              {addresses.length === 0 ? (
                <p className="text-mute">No saved addresses. You can save one at checkout.</p>
              ) : (
                <ul className="border-t border-forest">
                  {addresses.map((x) => (
                    <li key={x.id} className="border-b border-line py-4 text-[14.5px]">
                      <b>{x.label}</b>
                      {x.is_default && <span className="ml-2 text-[11px] font-extrabold uppercase tracking-[.1em] text-good">Default</span>}
                      <br />{x.recipient_name && `${x.recipient_name} · `}{x.phone}
                      <br />Ward {x.ward}, {x.municipality}, {x.district}, {x.province}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          )}
        </div>
      </main>
      <SiteFooter />
    </>
  );
}
