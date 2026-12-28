/**
 * V1 Apply to sell (/vendor/apply). Vendor fills shop details and uploads the
 * registration document; the application waits for admin approval (A2).
 * The seller plan choice shows only when the optional VENDOR_PLANS_ENABLED is on (plans_enabled from the API).
 */
import { useEffect, useState } from 'react';
import { Navigate } from 'react-router-dom';
import { useAuth } from '../../auth/AuthContext.jsx';
import DropZone from '../../components/DropZone.jsx';
import Field from '../../components/Field.jsx';
import Note from '../../components/Note.jsx';
import PlanPicker from '../../components/PlanPicker.jsx';
import SiteHeader from '../../components/SiteHeader.jsx';
import StepBar from '../../components/StepBar.jsx';
import { api } from '../../lib/api.js';

const STEPS = ['Shop details', 'Review by our team', 'Start selling'];
const EMPTY = { shop_name: '', main_category: '', about: '', pan_no: '', contact_mobile: '' };

export default function Apply() {
  const { reloadUser } = useAuth();
  const [info, setInfo] = useState(null); // { application, can_apply, categories, plans_enabled, plans }
  const [loadError, setLoadError] = useState('');

  useEffect(() => {
    api('/vendors/apply/').then(setInfo).catch((e) => setLoadError(e.message));
  }, []);

  async function submitted(application) {
    setInfo({ ...info, application, can_apply: false });
    await reloadUser();
  }

  const app = info?.application;
  if (app?.status === 'active') return <Navigate to="/vendor" replace />;
  const step = app?.status === 'pending' ? 1 : 0;

  return (
    <>
      <SiteHeader />
      <main className="mx-auto max-w-6xl px-6 pb-20 pt-6">
        <p className="mb-[18px] text-[13px] text-mute">Sell on SBMVS / <b className="font-bold text-forest">Apply</b></p>
        <h1 className="page-title mb-6 mt-1.5">Open your <em>store</em></h1>
        <StepBar steps={STEPS} current={step} />
        {loadError && <Note title="Error">{loadError}</Note>}
        {!info ? (
          !loadError && <p className="text-mute">Loading…</p>
        ) : app?.status === 'pending' ? (
          <Waiting app={app} plansOn={info.plans_enabled} />
        ) : (
          <ApplyForm categories={info.categories} plans={info.plans_enabled ? info.plans : []} previous={app} onDone={submitted} />
        )}
      </main>
    </>
  );
}

function Waiting({ app, plansOn }) {
  return (
    <div className="grid items-start gap-[clamp(24px,4vw,56px)] lg:grid-cols-[minmax(0,1fr)_370px]">
      <div>
        <Note title="Waiting">
          <b>{app.shop_name}</b> has been sent for review. Our team usually replies in 1 to 2 days. Log in again later to see the result.
        </Note>
        <dl className="grid grid-cols-[160px_1fr] gap-x-4 gap-y-2.5 text-[14.5px]">
          <dt className="text-mute">Category</dt><dd className="font-semibold">{app.main_category_label}</dd>
          <dt className="text-mute">PAN</dt><dd className="font-semibold">{app.pan_no}</dd>
          <dt className="text-mute">Mobile</dt><dd className="font-semibold">{app.contact_mobile}</dd>
          <dt className="text-mute">About</dt><dd className="font-semibold">{app.about}</dd>
        </dl>
      </div>
      <NextSteps plansOn={plansOn} />
    </div>
  );
}

function NextSteps({ plansOn, children }) {
  const steps = [['Our team reviews your shop', '1 to 2 days'], ...(plansOn ? [['You pay the plan fee', 'after approval']] : []), ['You list products', 'after approval']];
  return (
    <aside className="box">
      <h2 className="box-title">What happens next</h2>
      <ul>
        {steps.map(([a, b]) => (
          <li key={a} className="flex justify-between gap-2.5 border-b border-line py-[9px] text-[14.5px]">
            {a}<span className="font-semibold text-mute">{b}</span>
          </li>
        ))}
      </ul>
      {children}
    </aside>
  );
}

function ApplyForm({ categories, plans, previous, onDone }) {
  const [f, setF] = useState(() => (previous ? pick(previous) : EMPTY));
  const [plan, setPlan] = useState(plans[0]?.id ?? null);
  const [logo, setLogo] = useState(null);
  const [doc, setDoc] = useState(null);
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    const form = new FormData();
    Object.entries(f).forEach(([k, v]) => form.append(k, v));
    if (logo) form.append('logo', logo);
    if (doc) form.append('registration_doc', doc);
    if (plans.length && plan) form.append('plan', plan);
    try {
      onDone(await api('/vendors/apply/', { method: 'POST', form }));
    } catch (error) {
      setErr(error);
      setBusy(false);
    }
  }

  return (
    <form id="apply" onSubmit={submit} noValidate className="grid items-start gap-[clamp(24px,4vw,56px)] lg:grid-cols-[minmax(0,1fr)_370px]">
      <div>
        {previous?.status === 'rejected' && (
          <Note title="Not approved">
            {previous.reject_reason} Fix the details below and send the application again. Please upload the document again.
          </Note>
        )}
        {err?.data?.detail && <Note title="Error">{err.data.detail}</Note>}
        <h2 className="section-title">Shop details</h2>
        <div className="grid gap-x-3.5 sm:grid-cols-2">
          <Field label="Shop name" value={f.shop_name} onChange={set('shop_name')} error={err?.field('shop_name')} required maxLength={80} />
          <Field label="Main category" as="select" value={f.main_category} onChange={set('main_category')} error={err?.field('main_category')} required>
            <option value="" disabled>Choose a category</option>
            {categories.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
          </Field>
        </div>
        <Field label="About your shop" as="textarea" value={f.about} onChange={set('about')} error={err?.field('about')} required maxLength={600} />
        <div className="grid gap-x-3.5 sm:grid-cols-2">
          <Field label="Business PAN" inputMode="numeric" placeholder="9-digit PAN" value={f.pan_no} onChange={set('pan_no')} error={err?.field('pan_no')} required maxLength={9} />
          <Field label="Contact mobile" type="tel" placeholder="98XXXXXXXX" value={f.contact_mobile} onChange={set('contact_mobile')} error={err?.field('contact_mobile')} required maxLength={10} />
        </div>
        <div className="grid gap-x-3.5 sm:grid-cols-2">
          <DropZone label="Upload logo" hint="PNG or JPG, square" accept=".png,.jpg,.jpeg" file={logo} onChange={setLogo} error={err?.field('logo')} />
          <DropZone label="Upload registration document" hint="PDF or photo, up to 5 MB" accept=".pdf,.png,.jpg,.jpeg" file={doc} onChange={setDoc} error={err?.field('registration_doc')} required />
        </div>
        {plans.length > 0 && (
          <section aria-labelledby="plan-title" className="mt-8">
            <h2 id="plan-title" className="section-title">Choose a plan</h2>
            <PlanPicker plans={plans} value={plan} onChange={setPlan} legend="Seller plan" />
            {err?.field('plan') && <p role="alert" className="mt-2 text-[13.5px] font-semibold text-bad">{err.field('plan')}</p>}
            <p className="mt-2 text-[13px] text-mute">You pay the plan fee after approval. Nothing is charged now.</p>
          </section>
        )}
      </div>
      <NextSteps plansOn={plans.length > 0}>
        <button type="submit" form="apply" className="btn btn-solid btn-full mt-[18px]" disabled={busy}>
          {busy ? 'Sending…' : 'Submit for approval'}
        </button>
      </NextSteps>
    </form>
  );
}

function pick(app) {
  return Object.fromEntries(Object.keys(EMPTY).map((k) => [k, app[k] || '']));
}
