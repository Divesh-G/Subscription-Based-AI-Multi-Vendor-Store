/**
 * C6 Checkout (/checkout): delivery address (saved or new) and payment.
 * Online methods: the order is placed first (unpaid), then the browser goes to Khalti or eSewa.
 * If the gateway cannot be reached the order page offers "Pay now" again.
 */
import { useEffect, useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { useAuth } from '../../auth/AuthContext.jsx';
import { useCart } from '../../cart/CartContext.jsx';
import Field from '../../components/Field.jsx';
import Note from '../../components/Note.jsx';
import SiteFooter from '../../components/SiteFooter.jsx';
import SiteHeader from '../../components/SiteHeader.jsx';
import StepBar from '../../components/StepBar.jsx';
import { api } from '../../lib/api.js';
import { rs } from '../../lib/format.js';
import { startPayment } from '../../lib/pay.js';

const NEW = 'new';

function itemCount(shop) {
  return shop.items.reduce((n, i) => n + i.qty, 0);
}

export default function Checkout() {
  const { user } = useAuth();
  const { cart, reload } = useCart();
  const navigate = useNavigate();
  const [locations, setLocations] = useState([]);
  const [saved, setSaved] = useState([]);
  const [choice, setChoice] = useState(NEW);
  const [a, setA] = useState({ full_name: user.name || '', phone: user.phone || '', province: '', district: '', municipality: '', ward: '', landmark: '' });
  const [saveAddress, setSaveAddress] = useState(true);
  const [methods, setMethods] = useState([]);
  const [method, setMethod] = useState('');
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api('/locations/', { auth: false }).then(setLocations);
    api('/payments/methods/', { auth: false }).then(({ methods: list }) => {
      setMethods(list);
      setMethod(list.find((m) => m.available)?.code || 'cod');
    });
    api('/me/addresses/').then((list) => {
      setSaved(list);
      const def = list.find((x) => x.is_default) || list[0];
      if (def) setChoice(String(def.id));
    });
  }, []);

  if (cart && cart.count === 0 && !busy) return <Navigate to="/cart" replace />;

  const set = (k) => (e) => setA({ ...a, [k]: e.target.value, ...(k === 'province' ? { district: '' } : {}) });
  const districts = locations.find((p) => p.province === a.province)?.districts || [];

  function addressToSend() {
    if (choice === NEW) return { ...a, ward: Number(a.ward) || 0 };
    const s = saved.find((x) => String(x.id) === choice);
    return {
      full_name: s.recipient_name || user.name, phone: s.phone || user.phone, province: s.province,
      district: s.district, municipality: s.municipality, ward: s.ward, landmark: s.landmark,
    };
  }

  async function place(e) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      const res = await api('/checkout/', {
        method: 'POST',
        body: { address: addressToSend(), payment_method: method, save_address: choice === NEW && saveAddress },
      });
      await reload();
      if (method === 'cod') {
        navigate(`/orders/${res.number}?placed=1`, { replace: true });
        return;
      }
      try {
        await startPayment(res.number, method); // leaves the site
      } catch {
        navigate(`/orders/${res.number}?payment=failed`, { replace: true });
      }
    } catch (error) {
      setErr(error);
      setBusy(false);
    }
  }

  const aerr = (k) => err?.data?.address?.[k]?.join?.(' ') || '';
  const savedIncomplete = err?.data?.address && choice !== NEW ? 'The saved address is incomplete (name or mobile missing). Use a new address.' : '';
  const general = err && ([].concat(err.data?.detail || []).join(' ') || err.field('payment_method') || err.field('coupon') || savedIncomplete);

  return (
    <>
      <SiteHeader />
      <main className="mx-auto max-w-6xl px-6 pb-20 pt-6">
        <p className="mb-[18px] text-[13px] text-mute">
          <Link to="/" className="hover:underline">Home</Link> / <Link to="/cart" className="hover:underline">Bag</Link> / <b className="font-bold text-forest">Checkout</b>
        </p>
        <StepBar steps={['Bag', 'Delivery and payment', 'Confirmation']} current={1} />
        <form onSubmit={place} noValidate className="grid items-start gap-[clamp(24px,4vw,56px)] lg:grid-cols-[minmax(0,1fr)_330px]">
          <div>
            {general && <Note title="Check">{general}</Note>}
            <h2 className="section-title">Delivery address</h2>
            {saved.length > 0 && (
              <fieldset className="mb-5">
                <legend className="sr-only">Choose an address</legend>
                {[...saved.map((s) => [String(s.id), `${s.label}: Ward ${s.ward}, ${s.municipality}, ${s.district}`]), [NEW, 'A new address']].map(([value, label]) => (
                  <label key={value} className={`mb-2 flex min-h-[48px] cursor-pointer items-center gap-3 border-[1.5px] bg-white px-4 text-[14.5px] ${choice === value ? 'border-forest bg-sand-lt/60' : 'border-line'}`}>
                    <input type="radio" name="addr" value={value} checked={choice === value} onChange={() => setChoice(value)} className="h-4 w-4 accent-forest" />
                    {label}
                  </label>
                ))}
              </fieldset>
            )}
            {choice === NEW && (
              <>
                <div className="grid gap-x-3.5 sm:grid-cols-2">
                  <Field label="Full name" value={a.full_name} onChange={set('full_name')} error={aerr('full_name')} autoComplete="name" />
                  <Field label="Mobile number" type="tel" placeholder="98XXXXXXXX" value={a.phone} onChange={set('phone')} error={aerr('phone')} autoComplete="tel" maxLength={10} />
                </div>
                <div className="grid gap-x-3.5 sm:grid-cols-3">
                  <Field label="Province" as="select" value={a.province} onChange={set('province')} error={aerr('province')}>
                    <option value="" disabled>Choose</option>
                    {locations.map((p) => <option key={p.province}>{p.province}</option>)}
                  </Field>
                  <Field label="District" as="select" value={a.district} onChange={set('district')} error={aerr('district')} disabled={!a.province}>
                    <option value="" disabled>Choose</option>
                    {districts.map((d) => <option key={d}>{d}</option>)}
                  </Field>
                  <Field label="Municipality" placeholder="e.g. Lalitpur Metropolitan City" value={a.municipality} onChange={set('municipality')} error={aerr('municipality')} />
                </div>
                <div className="grid gap-x-3.5 sm:grid-cols-[140px_1fr]">
                  <Field label="Ward" inputMode="numeric" value={a.ward} onChange={set('ward')} error={aerr('ward')} maxLength={2} />
                  <Field label="Tole or landmark (optional)" placeholder="Near the bus park" value={a.landmark} onChange={set('landmark')} error={aerr('landmark')} />
                </div>
                <label className="mb-2 flex min-h-[44px] items-center gap-2 text-[14px]">
                  <input type="checkbox" checked={saveAddress} onChange={(e) => setSaveAddress(e.target.checked)} className="h-4 w-4 accent-forest" /> Save this address for next time
                </label>
              </>
            )}

            <h2 className="section-title mt-8">Payment</h2>
            <fieldset>
              <legend className="sr-only">Choose how to pay</legend>
              {methods.map((m) => (
                <label key={m.code} className={`mb-2 flex min-h-[64px] items-center gap-3 border-[1.5px] p-4 ${
                  !m.available ? 'cursor-not-allowed border-line bg-white opacity-60' : method === m.code ? 'cursor-pointer border-forest bg-sand-lt/60' : 'cursor-pointer border-line bg-white'}`}>
                  <input type="radio" name="pay" value={m.code} checked={method === m.code} disabled={!m.available} onChange={() => setMethod(m.code)} className="h-4 w-4 accent-forest" />
                  <span>
                    <b className="block text-[15.5px]">{m.label}</b>
                    <small className="text-[13.5px] text-mute">{m.available ? m.note : 'Not available right now'}</small>
                  </span>
                </label>
              ))}
            </fieldset>
            {method && method !== 'cod' && (
              <p className="mt-1 text-[12.5px] text-mute">You will go to {methods.find((m) => m.code === method)?.label} to pay, then come back here. Sandbox: no real money moves.</p>
            )}
          </div>

          <aside className="box" aria-labelledby="your-order">
            <h2 id="your-order" className="box-title">Your order</h2>
            {cart && (
              <>
                <ul className="text-[14.5px]">
                  {cart.shops.map((s) => (
                    <li key={s.vendor.slug} className="flex justify-between gap-3 py-1.5">
                      <span>{s.vendor.shop_name} · {itemCount(s)} item{itemCount(s) > 1 ? 's' : ''}</span>
                      <b className="tabular-nums">{rs(s.subtotal)}</b>
                    </li>
                  ))}
                  <li className="flex justify-between gap-3 py-1.5"><span>Delivery</span><b className="tabular-nums">{cart.is_plus ? 'Free with Plus' : rs(cart.delivery_fee)}</b></li>
                  {Number(cart.discount) > 0 && (
                    <li className="flex justify-between gap-3 py-1.5 text-good"><span>Coupon {cart.coupon.code}</span><b className="tabular-nums">− {rs(cart.discount)}</b></li>
                  )}
                </ul>
                <div className="mt-3 flex justify-between border-t-[1.5px] border-forest pt-4 text-[18px] font-extrabold">
                  <span>Total</span><span className="tabular-nums">{rs(cart.total)}</span>
                </div>
                <button type="submit" className="btn btn-solid btn-full mt-5" disabled={busy || !method}>{busy ? 'Placing order…' : method && method !== 'cod' ? `Pay ${rs(cart.total)}` : `Place order · ${rs(cart.total)}`}</button>
              </>
            )}
          </aside>
        </form>
      </main>
      <SiteFooter />
    </>
  );
}
