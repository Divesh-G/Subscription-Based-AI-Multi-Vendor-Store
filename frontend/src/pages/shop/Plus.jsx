/**
 * C8 Plus membership (/plus): hero with the trial, plan choice and payment, benefits, FAQ.
 * Plan prices come from the API (admin-editable). Paying uses the same Khalti/eSewa flow as orders.
 */
import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useAuth } from '../../auth/AuthContext.jsx';
import { useCart } from '../../cart/CartContext.jsx';
import Note from '../../components/Note.jsx';
import Photo from '../../components/Photo.jsx';
import SiteFooter from '../../components/SiteFooter.jsx';
import SiteHeader from '../../components/SiteHeader.jsx';
import { api } from '../../lib/api.js';
import { rs } from '../../lib/format.js';
import { followStep } from '../../lib/pay.js';

const RESULT = {
  paid: ['Paid', 'Thank you. Your Plus time has been added.'],
  failed: ['Not paid', 'The payment did not go through and no money was taken. You can try again below.'],
  pending: ['Checking', 'We could not confirm the payment yet. Refresh this page in a minute.'],
};

function day(iso) {
  return new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
}

/**
 * "Save Rs. 500 compared with monthly": the longer plan against paying the shorter plan for as many
 * periods as fit (365 / 30 rounds to 12 months): saving = 12 * monthly price - yearly price.
 */
function saving(plan, plans) {
  const shorter = plans.filter((p) => p.period_days < plan.period_days).sort((a, b) => b.period_days - a.period_days)[0];
  if (!shorter) return 'Cancel any time';
  const periods = Math.round(plan.period_days / shorter.period_days);
  const saved = Math.round(periods * Number(shorter.price) - Number(plan.price));
  return saved > 0 ? `Save ${rs(saved)} compared with ${shorter.name.toLowerCase()}` : 'One payment';
}

function per(plan) {
  return plan.period_days >= 360 ? 'year' : plan.period_days >= 28 ? 'month' : `${plan.period_days} days`;
}

export default function Plus() {
  const { user } = useAuth();
  const { reload } = useCart();
  const [params] = useSearchParams();
  const [plans, setPlans] = useState([]);
  const [me, setMe] = useState(null);
  const [methods, setMethods] = useState([]);
  const [plan, setPlan] = useState(null);
  const [provider, setProvider] = useState('');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const isCustomer = user?.role === 'customer';

  useEffect(() => {
    api('/plus/plans/', { auth: false }).then((list) => {
      setPlans(list);
      setPlan(list[0]?.id ?? null);
    });
    api('/payments/methods/', { auth: false }).then(({ methods: m }) => {
      const online = m.filter((x) => x.code !== 'cod');
      setMethods(online);
      setProvider(online.find((x) => x.available)?.code || '');
    });
  }, []);
  useEffect(() => {
    if (isCustomer) api('/plus/me/').then(setMe);
  }, [isCustomer]);

  async function act(name, fn) {
    setBusy(name);
    setError('');
    try {
      await fn();
    } catch (e) {
      setError([].concat(e.data?.detail || e.data?.plan || e.data?.provider || e.message).join(' '));
    } finally {
      setBusy('');
    }
  }
  const startTrial = () => act('trial', async () => {
    setMe(await api('/plus/start-trial/', { method: 'POST', body: { plan } }));
    await reload(); // delivery in the bag is now free
  });
  const subscribe = () => act('pay', async () => {
    followStep(await api('/plus/subscribe/', { method: 'POST', body: { plan, provider } })); // leaves the site
  });
  const cancel = () => {
    if (!window.confirm('Cancel Plus? You keep the benefits until the end of the time you have.')) return;
    act('cancel', async () => setMe(await api('/plus/cancel/', { method: 'POST' })));
  };

  const chosen = plans.find((p) => p.id === plan);
  const trialDays = plans[0]?.trial_days || 0;
  const result = RESULT[params.get('payment')];

  return (
    <>
      <SiteHeader />
      <main>
        <section className="bg-forest text-ivory" aria-labelledby="plus-title">
          <div className="mx-auto grid max-w-6xl items-end gap-[clamp(24px,5vw,80px)] px-6 py-16 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
            <div>
              <p className="text-[11.5px] font-extrabold uppercase tracking-[.14em] text-sand"><b className="mr-2 text-terra-lt">Plus</b>Membership</p>
              <h1 id="plus-title" className="mb-5 mt-4 font-serif text-[clamp(52px,7.4vw,104px)] leading-[.95] tracking-[-.02em]">
                Free delivery, <em className="text-terra-lt">every</em> order.
              </h1>
              <p className="mb-7 max-w-[44ch] text-[18px] text-[#d9d6c9]">
                {trialDays > 0 ? `Try Plus for ${trialDays} days. ` : ''}Then pay monthly or yearly. Cancel any time, and your account goes back to Free on its own.
              </p>
              {!user && <Link to="/login?next=/plus" className="btn btn-solid">Log in to start{trialDays > 0 ? ` your ${trialDays}-day free trial` : ''}</Link>}
              {isCustomer && me?.can_start_trial && trialDays > 0 && (
                <button type="button" className="btn btn-solid" onClick={startTrial} disabled={!!busy}>{busy === 'trial' ? 'Starting…' : `Start ${trialDays}-day free trial`}</button>
              )}
              {isCustomer && me?.is_member && (
                <p className="text-[17px] font-semibold">
                  {me.status === 'trial' ? 'Your free trial' : me.status === 'cancelled' ? 'Your Plus (cancelled)' : `Your Plus ${me.plan?.name || ''}`} runs until {day(me.period_end)}
                  <span className="text-sand"> · {me.days_left} day{me.days_left === 1 ? '' : 's'} left</span>
                </p>
              )}
              {user && !isCustomer && <p className="text-[15px] text-sand">Plus is for customer accounts.</p>}
            </div>
            <div className="hidden lg:block"><Photo src={null} alt="" caption="" ratio="aspect-[5/4]" /></div>
          </div>
        </section>

        <div className="mx-auto max-w-6xl px-6 pb-20 pt-12">
          {result && <Note title={result[0]}>{result[1]}</Note>}
          {error && <p role="alert" className="mb-4 font-semibold text-bad">{error}</p>}
          <div className="grid gap-[clamp(28px,5vw,64px)] lg:grid-cols-2">
            <section aria-labelledby="choose">
              <h2 id="choose" className="section-title">{me?.is_member ? 'Add more Plus time' : 'Choose your plan'}</h2>
              <fieldset className="border-t-[1.5px] border-forest">
                <legend className="sr-only">Plan</legend>
                {plans.map((p) => (
                  <label key={p.id} className={`flex min-h-[72px] cursor-pointer items-center gap-4 border-b border-line px-1 py-4 ${plan === p.id ? 'bg-sand-lt/60' : ''}`}>
                    <input type="radio" name="plan" checked={plan === p.id} onChange={() => setPlan(p.id)} className="h-4 w-4 accent-forest" />
                    <span className="flex-1"><b className="block text-[16px]">{p.name}</b><small className="text-[13.5px] text-mute">{saving(p, plans)}</small></span>
                    <b className="text-[16px] tabular-nums">{rs(p.price)} / {per(p)}</b>
                  </label>
                ))}
              </fieldset>
              {isCustomer && chosen && (
                <div className="mt-6">
                  <fieldset className="mb-4 flex flex-wrap gap-2">
                    <legend className="field-label mb-2">Pay with</legend>
                    {methods.map((m) => (
                      <button key={m.code} type="button" className="chip disabled:cursor-not-allowed disabled:opacity-40" aria-pressed={provider === m.code} disabled={!m.available}
                        title={m.available ? '' : 'Not available right now'} onClick={() => setProvider(m.code)}>{m.label}</button>
                    ))}
                  </fieldset>
                  <button type="button" className={`btn ${me?.can_start_trial ? 'btn-ghost' : 'btn-solid'}`} onClick={subscribe} disabled={!!busy || !provider}>
                    {busy === 'pay' ? 'Opening payment…' : `Pay ${rs(chosen.price)} for ${chosen.name.toLowerCase()} Plus`}
                  </button>
                  <p className="mt-2 text-[13px] text-mute">
                    {me?.is_member ? 'The new time is added after the time you already have. ' : ''}Nothing renews by itself: you pay again only if you want more time.
                  </p>
                </div>
              )}
            </section>

            <section aria-labelledby="get">
              <h2 id="get" className="section-title">What you get</h2>
              <ul className="border-t-[1.5px] border-forest text-[15.5px]">
                {[
                  ['Free delivery on every order', 'All shops'],
                  ['Member coupons, such as PLUS10', 'At checkout'],
                  ['Priority order processing', 'Packed first'],
                  ...(trialDays > 0 ? [['Trial, then your choice', `${trialDays} days free`]] : []),
                ].map(([what, note]) => (
                  <li key={what} className="flex items-center justify-between gap-4 border-b border-line py-4">
                    <b className="font-semibold">{what}</b><span className="text-[13.5px] text-mute">{note}</span>
                  </li>
                ))}
              </ul>
              {isCustomer && me?.is_member && me.status !== 'cancelled' && (
                <button type="button" className="mt-6 text-[14px] font-semibold underline underline-offset-4" onClick={cancel} disabled={!!busy}>Cancel Plus</button>
              )}
            </section>
          </div>

          <section className="mt-14" aria-labelledby="faq">
            <h2 id="faq" className="section-title">Questions</h2>
            <div className="border-t-[1.5px] border-forest">
              {[
                ['What happens when my trial ends?', 'Your account goes back to Free on its own. Nothing is charged unless you choose a plan and pay.'],
                ['Can I cancel before I am charged?', 'Yes. Plus never renews by itself, so there is nothing to stop. If you cancel a paid plan you keep the benefits until its end date.'],
                ['What does priority processing mean?', 'Shops see Plus orders at the top of their list and pack them first.'],
                ['How do I use member coupons?', 'Type the code, such as PLUS10, in your bag. It only works while you are a Plus member.'],
              ].map(([q, a]) => (
                <details key={q} className="group border-b border-line">
                  <summary className="flex cursor-pointer list-none items-center justify-between py-4 font-bold">
                    {q}<span aria-hidden="true" className="text-[18px] group-open:rotate-45">+</span>
                  </summary>
                  <p className="max-w-[70ch] pb-5 text-[15px] leading-relaxed text-[#3b4239]">{a}</p>
                </details>
              ))}
            </div>
          </section>
        </div>
      </main>
      <SiteFooter />
    </>
  );
}
