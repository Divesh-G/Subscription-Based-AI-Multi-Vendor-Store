/** C5 Your bag (/cart): grouped by shop, quantity steppers, coupon, Plus free delivery, order summary. */
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useCart } from '../../cart/CartContext.jsx';
import CouponField from '../../components/CouponField.jsx';
import Photo from '../../components/Photo.jsx';
import QtyStepper from '../../components/QtyStepper.jsx';
import SiteFooter from '../../components/SiteFooter.jsx';
import SiteHeader from '../../components/SiteHeader.jsx';
import { optionText, rs } from '../../lib/format.js';
import { TrustBadge } from '../../components/Trust.jsx';

export default function Cart() {
  const { cart, setQty, remove, reload } = useCart();
  const navigate = useNavigate();
  const [error, setError] = useState('');

  async function run(fn) {
    setError('');
    try {
      await fn();
    } catch (e) {
      setError(e.field('qty') || e.message);
    }
  }

  const shops = cart?.shops || [];
  return (
    <>
      <SiteHeader />
      <main className="mx-auto max-w-6xl px-6 pb-20 pt-6">
        <p className="mb-[18px] text-[13px] text-mute"><Link to="/" className="hover:underline">Home</Link> / <b className="font-bold text-forest">Your bag</b></p>
        <h1 className="page-title mb-8">Your bag {cart && <em>({cart.count})</em>}</h1>
        {!cart ? (
          <p className="text-mute">Loading…</p>
        ) : shops.length === 0 ? (
          <div className="border-t border-line py-14">
            <p className="text-mute">Your bag is empty.</p>
            <Link to="/search" className="btn btn-ghost btn-sm mt-5">Browse products</Link>
          </div>
        ) : (
          <div className="grid items-start gap-[clamp(24px,4vw,56px)] lg:grid-cols-[minmax(0,1fr)_330px]">
            <div className="grid gap-4">
              {error && <p role="alert" className="font-semibold text-bad">{error}</p>}
              {shops.map((shop) => (
                <section key={shop.vendor.slug} className="border border-line bg-white" aria-label={shop.vendor.shop_name}>
                  <header className="flex items-center justify-between gap-3 border-b border-line bg-sand-lt/60 px-4 py-3">
                    <span className="flex items-center gap-3"><Link to={`/vendors/${shop.vendor.slug}`} className="text-[14.5px] font-bold">{shop.vendor.shop_name}</Link><TrustBadge trust={shop.vendor.trust} label={false} size="sm" /></span>
                    <span className="border border-line bg-white px-2 py-1 text-[11px] font-extrabold uppercase tracking-[.07em] text-mute">
                      {cart.is_plus ? 'Free delivery with Plus' : `Delivery ${rs(shop.delivery_fee)}`}
                    </span>
                  </header>
                  <ul>
                    {shop.items.map((item) => (
                      <li key={item.id} className="grid grid-cols-[70px_1fr] items-center gap-4 border-b border-line p-4 last:border-b-0 sm:grid-cols-[70px_1fr_auto_auto]">
                        <Link to={`/products/${item.product.slug}`}><Photo src={item.product.image} alt="" caption="" /></Link>
                        <div>
                          <Link to={`/products/${item.product.slug}`} className="font-bold hover:underline">{item.product.title}</Link>
                          <p className="text-[13.5px] text-mute">{optionText(item.options) || `${rs(item.unit_price)} each`}</p>
                          <button type="button" className="mt-1 text-[13px] font-semibold underline underline-offset-4" onClick={() => run(() => remove(item.id))}>Remove</button>
                        </div>
                        <QtyStepper value={item.qty} max={Math.min(item.stock, 10)} onChange={(q) => run(() => setQty(item.id, q))} label={`Quantity of ${item.product.title}`} />
                        <b className="min-w-[90px] text-right tabular-nums">{rs(item.line_total)}</b>
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
            </div>
            <aside className="box" aria-labelledby="summary">
              <h2 id="summary" className="box-title">Order summary</h2>
              <dl className="grid grid-cols-[1fr_auto] gap-y-2.5 text-[14.5px]">
                <dt>Subtotal</dt><dd className="text-right font-bold tabular-nums">{rs(cart.subtotal)}</dd>
                <dt>Delivery ({shops.length} shop{shops.length > 1 ? 's' : ''})</dt>
                <dd className="text-right font-bold tabular-nums">{rs(Number(cart.delivery_fee) + Number(cart.delivery_saved))}</dd>
                {cart.is_plus && <><dt className="text-good">Plus member saving</dt><dd className="text-right font-bold tabular-nums text-good">− {rs(cart.delivery_saved)}</dd></>}
                {Number(cart.discount) > 0 && <><dt className="text-good">Coupon {cart.coupon.code}</dt><dd className="text-right font-bold tabular-nums text-good">− {rs(cart.discount)}</dd></>}
              </dl>
              <CouponField coupon={cart.coupon} onChange={reload} />
              <div className="mt-4 flex justify-between border-t-[1.5px] border-forest pt-4 text-[18px] font-extrabold">
                <span>Total</span><span className="tabular-nums">{rs(cart.total)}</span>
              </div>
              <button type="button" className="btn btn-solid btn-full mt-5" onClick={() => navigate('/checkout')}>Go to checkout</button>
              <p className="mt-3 text-[13px] text-mute">Orders from different shops are packed and sent separately. You pay once.</p>
              {!cart.is_plus && (
                <p className="mt-4 border-t border-line pt-4 text-[13.5px]">
                  Plus members pay no delivery: <b>{rs(cart.delivery_fee)}</b> less on this bag. <Link to="/plus" className="font-bold underline underline-offset-4">Try Plus free</Link>
                </p>
              )}
            </aside>
          </div>
        )}
      </main>
      <SiteFooter />
    </>
  );
}
