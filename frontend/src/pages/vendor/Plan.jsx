/**
 * Seller plan (/vendor/plan), optional module behind VENDOR_PLANS_ENABLED.
 * Shows the plan, days left and listings used, and pays a period with Khalti or eSewa
 * (the same flow as Plus). While the setting is off the API answers 404 and this page sends you to /vendor.
 */
import { useEffect, useState } from 'react';
import { Navigate, useSearchParams } from 'react-router-dom';
import DashShell from '../../components/DashShell.jsx';
import Note from '../../components/Note.jsx';
import PlanPicker from '../../components/PlanPicker.jsx';
import StatusChip from '../../components/StatusChip.jsx';
import { api } from '../../lib/api.js';
import { rs } from '../../lib/format.js';
import { followStep } from '../../lib/pay.js';

const RESULT = {
  paid: ['Paid', 'Thank you. Your plan is active and your live products are back in the store.'],
  failed: ['Not paid', 'The payment did not go through and no money was taken. You can try again below.'],
  pending: ['Checking', 'We could not confirm the payment yet. Refresh this page in a minute.'],
};
const day = (d) => new Date(d).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });

export default function Plan() {
  const [params] = useSearchParams();
  const [me, setMe] = useState(null);
  const [off, setOff] = useState(false);
  const [methods, setMethods] = useState([]);
  const [plan, setPlan] = useState(null);
  const [provider, setProvider] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    api('/vendor/plan/').then((d) => {
      setMe(d);
      // the shop's own plan if it is still on offer, else the first plan (an admin may have switched it off)
      setPlan(d.plans.find((p) => p.id === d.plan?.id)?.id ?? d.plans[0]?.id ?? null);
    }).catch((e) => (e.status === 404 ? setOff(true) : setError(e.message)));
    api('/payments/methods/', { auth: false }).then(({ methods: m }) => {
      const online = m.filter((x) => x.code !== 'cod');
      setMethods(online);
      setProvider(online.find((x) => x.available)?.code || '');
    });
  }, []);

  if (off) return <Navigate to="/vendor" replace />;

  async function pay() {
    setBusy(true);
    setError('');
    try {
      followStep(await api('/vendor/plan/pay/', { method: 'POST', body: { plan, provider } })); // leaves the site
    } catch (e) {
      setError([].concat(e.data?.detail || e.data?.plan || e.data?.provider || e.message).join(' '));
      setBusy(false);
    }
  }

  const chosen = me?.plans.find((p) => p.id === plan);
  const result = RESULT[params.get('payment')];
  const active = me?.status === 'active';

  return (
    <DashShell role="vendor">
      <div className="mb-[22px] flex flex-wrap items-end justify-between gap-4">
        <h1 className="dash-title">Seller <em>plan</em></h1>
        {me && <StatusChip tone={active ? 'g' : 'a'}>{active ? `${me.plan?.name} · ${me.days_left} day${me.days_left === 1 ? '' : 's'} left` : me.status === 'expired' ? 'Plan ended' : 'Not paid yet'}</StatusChip>}
      </div>
      {result && <Note title={result[0]}>{result[1]}</Note>}
      {error && <p role="alert" className="mb-4 font-semibold text-bad">{error}</p>}
      {!me ? (
        !error && <p className="text-mute">Loading…</p>
      ) : (
        <div className="grid items-start gap-[clamp(24px,4vw,56px)] lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <section aria-labelledby="pay-title">
            {!active && (
              <Note title={me.status === 'expired' ? 'Plan ended' : 'Pay to start selling'}>
                Your products stay saved, but customers cannot see them until a plan period is paid.
              </Note>
            )}
            <h2 id="pay-title" className="section-title">{active ? 'Add more time' : 'Choose your plan'}</h2>
            <PlanPicker plans={me.plans} value={plan} onChange={setPlan} />
            {chosen && (
              <div className="mt-6">
                <fieldset className="mb-4 flex flex-wrap gap-2">
                  <legend className="field-label mb-2">Pay with</legend>
                  {methods.map((m) => (
                    <button key={m.code} type="button" className="chip disabled:cursor-not-allowed disabled:opacity-40" aria-pressed={provider === m.code} disabled={!m.available}
                      title={m.available ? '' : 'Not available right now'} onClick={() => setProvider(m.code)}>{m.label}</button>
                  ))}
                </fieldset>
                <button type="button" className="btn btn-solid" onClick={pay} disabled={busy || !provider}>
                  {busy ? 'Opening payment…' : `Pay ${rs(chosen.price)} for ${chosen.name.toLowerCase()}`}
                </button>
                <p className="mt-2 text-[13px] text-mute">
                  {active ? 'The new time is added after the time you already have. ' : ''}Nothing renews by itself: you pay again only when you want more time.
                </p>
              </div>
            )}
          </section>
          <aside className="box" aria-labelledby="plan-now">
            <h2 id="plan-now" className="box-title">Your plan now</h2>
            <dl className="text-[14.5px]">
              {[
                ['Plan', me.plan?.name || 'None chosen'],
                ['Runs until', active ? day(me.period_end) : '-'],
                ['Live products', me.plan ? `${me.listings_used} of ${me.plan.listing_limit}` : me.listings_used],
              ].map(([k, v]) => (
                <div key={k} className="flex justify-between gap-4 border-b border-line py-[9px]">
                  <dt className="text-mute">{k}</dt>
                  <dd className="text-right font-semibold tabular-nums">{v}</dd>
                </div>
              ))}
            </dl>
            {me.purchases.length > 0 && (
              <>
                <h3 className="mb-1 mt-6 text-[14px] font-bold">Paid periods</h3>
                <ul className="text-[13.5px]">
                  {me.purchases.map((p) => (
                    <li key={p.number} className="flex justify-between gap-3 border-b border-line py-2">
                      <span>{p.number} · {p.plan}</span><span className="tabular-nums text-mute">{rs(p.amount)} · {day(p.paid_at)}</span>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </aside>
        </div>
      )}
    </DashShell>
  );
}
