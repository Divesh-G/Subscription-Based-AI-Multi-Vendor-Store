/**
 * A4 Plans and coupons (/admin/plans): edit Plus plan prices and trial length, manage coupons.
 * Everything here is data: no price or coupon value lives in the code.
 * Vendor plans are an optional module (VENDOR_PLANS_ENABLED): their table shows only when the API offers it.
 */
import { useEffect, useState } from 'react';
import DashShell from '../../components/DashShell.jsx';
import StatusChip from '../../components/StatusChip.jsx';
import { api } from '../../lib/api.js';
import { rs } from '../../lib/format.js';

const AUDIENCE = { all: 'Everyone', plus: 'Plus members', new: 'New customers' };
const EMPTY = { code: '', description: '', kind: 'percent', value: '', audience: 'all', min_subtotal: '', max_discount: '', valid_from: '', valid_to: '', per_user_limit: 1 };

function firstError(e) {
  if (!e.data || typeof e.data !== 'object') return e.message;
  const [field, msgs] = Object.entries(e.data)[0];
  return `${field === 'detail' ? '' : `${field.replace('_', ' ')}: `}${[].concat(msgs).join(' ')}`;
}

function couponState(c) {
  const today = new Date().toISOString().slice(0, 10);
  if (!c.is_active) return ['Off', 'n'];
  if (c.valid_to && c.valid_to < today) return ['Expired', 'n'];
  if (c.valid_from && c.valid_from > today) return ['Scheduled', 'a'];
  return ['Active', 'g'];
}

function PlanRow({ plan, onSaved }) {
  const [p, setP] = useState(plan);
  const [msg, setMsg] = useState('');
  const changed = ['price', 'trial_days', 'period_days', 'is_active'].some((k) => String(p[k]) !== String(plan[k]));
  async function save() {
    setMsg('');
    try {
      onSaved(await api(`/admin/plus-plans/${plan.id}/`, { method: 'PATCH', body: { price: p.price, trial_days: p.trial_days, period_days: p.period_days, is_active: p.is_active } }));
      setMsg('Saved');
    } catch (e) {
      setMsg(firstError(e));
    }
  }
  const num = (k) => (e) => setP({ ...p, [k]: e.target.value });
  return (
    <tr>
      <td className="font-bold">{plan.name}</td>
      <td><input aria-label={`${plan.name} price in rupees`} className="inp h-[38px] w-[110px] text-right" inputMode="decimal" value={p.price} onChange={num('price')} /></td>
      <td><input aria-label={`${plan.name} trial days`} className="inp h-[38px] w-[70px] text-right" inputMode="numeric" value={p.trial_days} onChange={num('trial_days')} /></td>
      <td><input aria-label={`${plan.name} length in days`} className="inp h-[38px] w-[80px] text-right" inputMode="numeric" value={p.period_days} onChange={num('period_days')} /> <span className="text-[13px] text-mute">days</span></td>
      <td>
        <label className="flex items-center gap-2 text-[14px]"><input type="checkbox" className="h-4 w-4 accent-forest" checked={p.is_active} onChange={(e) => setP({ ...p, is_active: e.target.checked })} /> On sale</label>
      </td>
      <td className="whitespace-nowrap text-right">
        {msg && <span role="status" className={`mr-3 text-[13px] font-semibold ${msg === 'Saved' ? 'text-good' : 'text-bad'}`}>{msg}</span>}
        <button type="button" className="btn btn-ghost btn-sm" disabled={!changed} onClick={save}>Save</button>
      </td>
    </tr>
  );
}

function VendorPlanRow({ plan, onSaved }) {
  const [p, setP] = useState(plan);
  const [msg, setMsg] = useState('');
  const keys = ['price', 'period_days', 'listing_limit', 'is_active'];
  const changed = keys.some((k) => String(p[k]) !== String(plan[k]));
  async function save() {
    setMsg('');
    try {
      onSaved(await api(`/admin/vendor-plans/${plan.id}/`, { method: 'PATCH', body: Object.fromEntries(keys.map((k) => [k, p[k]])) }));
      setMsg('Saved');
    } catch (e) {
      setMsg(firstError(e));
    }
  }
  const num = (k) => (e) => setP({ ...p, [k]: e.target.value });
  return (
    <tr>
      <td className="font-bold">{plan.name}</td>
      <td><input aria-label={`${plan.name} seller plan price in rupees`} className="inp h-[38px] w-[110px] text-right" inputMode="decimal" value={p.price} onChange={num('price')} /></td>
      <td><input aria-label={`${plan.name} seller plan length in days`} className="inp h-[38px] w-[80px] text-right" inputMode="numeric" value={p.period_days} onChange={num('period_days')} /> <span className="text-[13px] text-mute">days</span></td>
      <td><input aria-label={`${plan.name} listing limit`} className="inp h-[38px] w-[90px] text-right" inputMode="numeric" value={p.listing_limit} onChange={num('listing_limit')} /></td>
      <td>
        <label className="flex items-center gap-2 text-[14px]"><input type="checkbox" className="h-4 w-4 accent-forest" checked={p.is_active} onChange={(e) => setP({ ...p, is_active: e.target.checked })} /> On sale</label>
      </td>
      <td className="whitespace-nowrap text-right">
        {msg && <span role="status" className={`mr-3 text-[13px] font-semibold ${msg === 'Saved' ? 'text-good' : 'text-bad'}`}>{msg}</span>}
        <button type="button" className="btn btn-ghost btn-sm" disabled={!changed} onClick={save}>Save</button>
      </td>
    </tr>
  );
}

function NewCoupon({ onAdded }) {
  const [c, setC] = useState(EMPTY);
  const [msg, setMsg] = useState('');
  const set = (k) => (e) => setC({ ...c, [k]: e.target.value });
  async function add(e) {
    e.preventDefault();
    setMsg('');
    const body = { ...c };
    for (const k of ['min_subtotal', 'max_discount', 'valid_from', 'valid_to']) if (body[k] === '') body[k] = k === 'min_subtotal' ? 0 : null;
    try {
      onAdded(await api('/admin/coupons/', { method: 'POST', body }));
      setC(EMPTY);
    } catch (error) {
      setMsg(firstError(error));
    }
  }
  const field = 'field-label mb-1.5 block';
  return (
    <form onSubmit={add} noValidate className="mt-6 grid gap-x-3 gap-y-4 border-t-[1.5px] border-forest pt-5 sm:grid-cols-2 xl:grid-cols-4">
      <h3 className="text-[16px] font-bold sm:col-span-2 xl:col-span-4">New coupon</h3>
      <label><span className={field}>Code</span><input className="inp h-[42px] uppercase" value={c.code} onChange={set('code')} placeholder="DASHAIN20" maxLength={20} /></label>
      <label className="xl:col-span-3"><span className={field}>Description (customers see it)</span><input className="inp h-[42px]" value={c.description} onChange={set('description')} placeholder="20% off for Dashain" maxLength={120} /></label>
      <label><span className={field}>Kind</span>
        <select className="inp h-[42px]" value={c.kind} onChange={set('kind')}><option value="percent">Percent off</option><option value="flat">Rupees off</option></select></label>
      <label><span className={field}>{c.kind === 'percent' ? 'Percent' : 'Rupees'}</span><input className="inp h-[42px]" inputMode="decimal" value={c.value} onChange={set('value')} /></label>
      <label><span className={field}>For</span>
        <select className="inp h-[42px]" value={c.audience} onChange={set('audience')}>{Object.entries(AUDIENCE).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      <label><span className={field}>Uses per customer</span><input className="inp h-[42px]" inputMode="numeric" value={c.per_user_limit} onChange={set('per_user_limit')} /></label>
      <label><span className={field}>Minimum spend (Rs., optional)</span><input className="inp h-[42px]" inputMode="decimal" value={c.min_subtotal} onChange={set('min_subtotal')} /></label>
      <label><span className={field}>Most off (Rs., optional)</span><input className="inp h-[42px]" inputMode="decimal" value={c.max_discount} onChange={set('max_discount')} disabled={c.kind === 'flat'} /></label>
      <label><span className={field}>Starts (optional)</span><input type="date" className="inp h-[42px]" value={c.valid_from} onChange={set('valid_from')} /></label>
      <label><span className={field}>Ends (optional)</span><input type="date" className="inp h-[42px]" value={c.valid_to} onChange={set('valid_to')} /></label>
      <div className="flex items-center gap-4 sm:col-span-2 xl:col-span-4">
        <button type="submit" className="btn btn-solid">Add coupon</button>
        {msg && <p role="alert" className="text-[13.5px] font-semibold text-bad">{msg}</p>}
      </div>
    </form>
  );
}

export default function Plans() {
  const [plans, setPlans] = useState([]);
  const [coupons, setCoupons] = useState([]);
  const [vendorPlans, setVendorPlans] = useState(null); // null while the optional module is off (404)

  useEffect(() => {
    api('/admin/plus-plans/').then(setPlans);
    api('/admin/vendor-plans/').then(setVendorPlans).catch(() => setVendorPlans(null));
    api('/admin/coupons/').then(setCoupons);
  }, []);

  async function toggle(c) {
    const updated = await api(`/admin/coupons/${c.id}/`, { method: 'PATCH', body: { is_active: !c.is_active } });
    setCoupons((list) => list.map((x) => (x.id === c.id ? updated : x)));
  }

  return (
    <DashShell role="admin">
      <h1 className="dash-title mb-8">Plans and coupons</h1>

      <section aria-labelledby="plus-plans" className="mb-12">
        <h2 id="plus-plans" className="section-title">Plus membership</h2>
        <div className="overflow-x-auto border border-line">
          <table className="tbl min-w-[760px]">
            <thead><tr><th>Plan</th><th>Price (Rs.)</th><th>Trial days</th><th>Length</th><th>Status</th><th><span className="sr-only">Save</span></th></tr></thead>
            <tbody>
              {plans.map((p) => <PlanRow key={p.id} plan={p} onSaved={(np) => setPlans((list) => list.map((x) => (x.id === np.id ? np : x)))} />)}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-[13px] text-mute">New prices apply to the next purchase. Members keep the time they already paid for.</p>
      </section>

      {vendorPlans && (
        <section aria-labelledby="vendor-plans" className="mb-12">
          <h2 id="vendor-plans" className="section-title">Seller plans</h2>
          <div className="overflow-x-auto border border-line">
            <table className="tbl min-w-[760px]">
              <thead><tr><th>Plan</th><th>Price (Rs.)</th><th>Length</th><th>Listing limit</th><th>Status</th><th><span className="sr-only">Save</span></th></tr></thead>
              <tbody>
                {vendorPlans.map((p) => <VendorPlanRow key={p.id} plan={p} onSaved={(np) => setVendorPlans((list) => list.map((x) => (x.id === np.id ? np : x)))} />)}
              </tbody>
            </table>
          </div>
          <p className="mt-2 text-[13px] text-mute">New prices apply to the next payment. Shops keep the time they already paid for.</p>
        </section>
      )}

      <section aria-labelledby="coupons">
        <h2 id="coupons" className="section-title">Coupons</h2>
        <div className="overflow-x-auto border border-line">
          <table className="tbl min-w-[860px]">
            <thead><tr><th>Code</th><th>For</th><th>Discount</th><th>Valid until</th><th className="text-right">Used</th><th>Status</th><th><span className="sr-only">Switch</span></th></tr></thead>
            <tbody>
              {coupons.map((c) => {
                const [label, tone] = couponState(c);
                return (
                  <tr key={c.id}>
                    <td><b className="tracking-[.04em]">{c.code}</b><span className="block text-[12.5px] text-mute">{c.description}</span></td>
                    <td>{AUDIENCE[c.audience]}</td>
                    <td className="whitespace-nowrap">
                      {c.kind === 'percent' ? `${Number(c.value)}%` : rs(c.value)}
                      {c.max_discount && <span className="block text-[12.5px] text-mute">up to {rs(c.max_discount)}</span>}
                      {Number(c.min_subtotal) > 0 && <span className="block text-[12.5px] text-mute">min. {rs(c.min_subtotal)}</span>}
                    </td>
                    <td className="whitespace-nowrap">{c.valid_to ? new Date(c.valid_to).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : 'No end'}</td>
                    <td className="text-right tabular-nums">{c.used}</td>
                    <td><StatusChip tone={tone}>{label}</StatusChip></td>
                    <td className="text-right"><button type="button" className="text-[13px] font-semibold underline underline-offset-4" onClick={() => toggle(c)}>{c.is_active ? 'Switch off' : 'Switch on'}</button></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <NewCoupon onAdded={(c) => setCoupons((list) => [c, ...list])} />
      </section>
    </DashShell>
  );
}
