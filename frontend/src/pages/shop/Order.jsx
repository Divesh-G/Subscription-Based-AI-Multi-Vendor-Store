/** C7 Order tracking (/orders/:number): each shop's status, items, payment, address, cancel. */
import { useEffect, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { OrderChip, Timeline } from '../../components/OrderStatus.jsx';
import Note from '../../components/Note.jsx';
import Photo from '../../components/Photo.jsx';
import SiteFooter from '../../components/SiteFooter.jsx';
import SiteHeader from '../../components/SiteHeader.jsx';
import { api } from '../../lib/api.js';
import { optionText, rs } from '../../lib/format.js';
import { startPayment } from '../../lib/pay.js';

const RESULT = {
  paid: ['Paid', 'Your payment was received. The shops will now pack your order.'],
  failed: ['Not paid', 'The payment did not go through and no money was taken. Try again below.'],
  pending: ['Checking', 'We could not confirm the payment yet. Refresh this page in a minute.'],
};

export default function Order() {
  const { number } = useParams();
  const [params] = useSearchParams();
  const [c, setC] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api(`/orders/${number}/`).then(setC).catch((e) => setError(e.status === 404 ? 'Order not found.' : e.message));
  }, [number]);

  async function pay() {
    setBusy(true);
    setError('');
    try {
      await startPayment(number, c.payment_method); // leaves the site
    } catch (e) {
      setError([].concat(e.data?.detail || e.data?.provider || e.message).join(' '));
      setBusy(false);
    }
  }

  async function cancel() {
    if (!window.confirm('Cancel every shop order that has not been packed yet?')) return;
    setBusy(true);
    setError('');
    try {
      setC(await api(`/orders/${number}/cancel/`, { method: 'POST', body: {} }));
    } catch (e) {
      setError([].concat(e.data?.detail || e.message).join(' '));
    } finally {
      setBusy(false);
    }
  }

  const cancellable = c?.orders.filter((o) => o.can_cancel).length || 0;
  const addr = c?.address;
  // The redirect only says what the customer saw; the order data says what the server verified.
  const result = c && (c.payment_status === 'paid' ? (params.get('payment') ? 'paid' : null) : params.get('payment'));

  return (
    <>
      <SiteHeader />
      <main className="mx-auto max-w-6xl px-6 pb-20 pt-6">
        <p className="mb-[18px] text-[13px] text-mute">
          <Link to="/account" className="hover:underline">Account</Link> / <Link to="/account" className="hover:underline">Orders</Link> / <b className="font-bold text-forest">{number}</b>
        </p>
        {error && !c && <h1 className="page-title">{error}</h1>}
        {c && (
          <>
            <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
              <h1 className="page-title">{params.get('placed') ? <>Order placed. <em>Thank you.</em></> : <>Order <em>{c.number}</em></>}</h1>
              <OrderChip status={c.status} />
            </div>
            {RESULT[result] && <Note title={RESULT[result][0]}>{RESULT[result][1]}</Note>}
            {Number(c.refund_due) > 0 && <Note title="Refund due">{rs(c.refund_due)} for the cancelled part of this order will be sent back to your {c.payment_method_label} account. This page shows when it has been sent.</Note>}
            <div className="grid items-start gap-[clamp(24px,4vw,56px)] lg:grid-cols-[minmax(0,1fr)_330px]">
              <div className="grid gap-4">
                {c.orders.map((o) => (
                  <section key={o.id} className="border border-line bg-white" aria-label={o.vendor.shop_name}>
                    <header className="flex items-center justify-between gap-3 border-b border-line bg-sand-lt/60 px-4 py-3">
                      <b className="text-[14.5px]">{o.vendor.shop_name}</b>
                      <OrderChip status={o.status} />
                    </header>
                    <div className="border-b border-line px-4 py-5"><Timeline order={o} /></div>
                    <ul>
                      {o.items.map((item, i) => (
                        <li key={i} className="grid grid-cols-[60px_1fr_auto] items-center gap-4 border-b border-line p-4 last:border-b-0">
                          <Photo src={item.image || null} alt="" caption="" />
                          <div>
                            {item.product_slug ? <Link to={`/products/${item.product_slug}`} className="font-bold hover:underline">{item.title}</Link> : <b>{item.title}</b>}
                            <p className="text-[13.5px] text-mute">Qty {item.qty}{optionText(item.options) && ` · ${optionText(item.options)}`}</p>
                            {item.review === 'can' && item.product_slug && (
                              <Link to={`/products/${item.product_slug}#reviews`} className="mt-1 inline-block text-[13.5px] font-bold underline underline-offset-4">Write a review</Link>
                            )}
                            {item.review === 'reviewed' && <p className="mt-1 text-[13px] text-good">Reviewed. Thank you.</p>}
                          </div>
                          <b className="tabular-nums">{rs(item.line_total)}</b>
                        </li>
                      ))}
                    </ul>
                  </section>
                ))}
              </div>
              <aside className="grid gap-4">
                <section className="box" aria-labelledby="pay">
                  <h2 id="pay" className="box-title">Payment</h2>
                  <dl className="grid grid-cols-[110px_1fr] gap-y-2 text-[14.5px] [&>dd]:font-bold [&>dt]:text-mute">
                    <dt>Method</dt><dd>{c.payment_method_label}</dd>
                    <dt>Status</dt><dd className={c.payment_status === 'paid' ? 'text-good' : ''}>{c.payment_status === 'paid' ? 'Paid' : 'Not paid yet'}</dd>
                    {Number(c.refund_due) > 0 && <><dt>Refund</dt><dd className="text-warn">{rs(c.refund_due)} due</dd></>}
                    {Number(c.refund_due) <= 0 && Number(c.refunded_amount) > 0 && <><dt>Refund</dt><dd className="text-good">{rs(c.refunded_amount)} sent back</dd></>}
                    <dt>Subtotal</dt><dd>{rs(c.subtotal)}</dd>
                    <dt>Delivery</dt><dd>{c.is_plus && Number(c.delivery_fee) === 0 ? 'Free with Plus' : rs(c.delivery_fee)}</dd>
                    {Number(c.discount) > 0 && <><dt>Coupon</dt><dd className="text-good">− {rs(c.discount)} <span className="font-semibold">({c.coupon_code})</span></dd></>}
                    <dt>Total</dt><dd>{rs(c.total)}</dd>
                  </dl>
                  {c.can_pay && (
                    <>
                      <button type="button" className="btn btn-solid btn-full mt-5" onClick={pay} disabled={busy}>
                        Pay {rs(c.total)} with {c.payment_method_label}
                      </button>
                      <p className="mt-2 text-[13px] text-mute">Shops start packing once the payment is confirmed.</p>
                    </>
                  )}
                </section>
                <section className="box" aria-labelledby="to">
                  <h2 id="to" className="box-title">Deliver to</h2>
                  <p className="text-[14.5px] leading-relaxed">
                    {addr.full_name} · {addr.phone}<br />Ward {addr.ward}, {addr.municipality}, {addr.district}
                    {addr.landmark && <><br />{addr.landmark}</>}
                  </p>
                </section>
                {cancellable > 0 && (
                  <div>
                    <button type="button" className="btn btn-ghost btn-full" onClick={cancel} disabled={busy}>
                      Cancel the unpacked order{cancellable > 1 ? 's' : ''}
                    </button>
                    <p className="mt-2 text-[13px] text-mute">You can cancel a shop's order until it is packed.</p>
                  </div>
                )}
                {error && <p role="alert" className="font-semibold text-bad">{error}</p>}
              </aside>
            </div>
          </>
        )}
      </main>
      <SiteFooter />
    </>
  );
}
