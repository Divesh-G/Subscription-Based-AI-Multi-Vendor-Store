/**
 * C9 Log in / Sign up (/login, /signup). JWT login, role choice on sign-up,
 * then a redirect by role (admin -> /admin/vendors, vendor -> /vendor or /vendor/apply).
 */
import { useState } from 'react';
import { Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { homeFor, useAuth } from '../auth/AuthContext.jsx';
import Field from '../components/Field.jsx';
import Logo from '../components/Logo.jsx';
import Tabs from '../components/Tabs.jsx';

export default function Login() {
  const { user, loading } = useAuth();
  const location = useLocation();
  const [params] = useSearchParams();
  const [mode, setMode] = useState(location.pathname === '/signup' ? 'signup' : 'login');

  if (!loading && user) return <Navigate to={params.get('next') || homeFor(user)} replace />;

  return (
    <main className="grid min-h-screen md:grid-cols-[1fr_1.1fr]">
      <section className="flex flex-col justify-between gap-16 bg-forest px-[clamp(24px,5vw,56px)] py-14 text-ivory">
        <Logo light />
        <h1 className="max-w-[12ch] font-serif text-[clamp(44px,5vw,64px)] leading-[1.02] tracking-[-.02em]">
          Every shop with a <em className="text-terra-lt">record</em> you can read.
        </h1>
        <p className="max-w-[38ch] text-[15px] text-[#cfcbbd]">
          Sign in to save products, compare sellers and track your orders from many shops in one place.
        </p>
      </section>

      <section className="px-[clamp(24px,5vw,56px)] py-14">
        <div className="max-w-[392px]">
          <Tabs
            label="Log in or sign up"
            value={mode}
            onChange={setMode}
            items={[{ value: 'login', label: 'Log in' }, { value: 'signup', label: 'Sign up' }]}
          />
          {mode === 'login' ? <LoginForm /> : <SignupForm initialRole={params.get('role') === 'vendor' ? 'vendor' : 'customer'} />}
        </div>
      </section>
    </main>
  );
}

function useFinish() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  return (user) => navigate(params.get('next') || homeFor(user), { replace: true });
}

function LoginForm() {
  const { login } = useAuth();
  const finish = useFinish();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [remember, setRemember] = useState(true);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      finish(await login(email, password, remember));
    } catch (err) {
      setError(err.status === 401 ? 'Email or password is incorrect.' : err.message);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate>
      <h2 className="mb-6 mt-2 font-serif text-[40px] leading-none">Welcome back</h2>
      {error && <p role="alert" className="mb-4 text-[14px] font-semibold text-bad">{error}</p>}
      <Field label="Email" type="email" autoComplete="email" placeholder="you@example.com" value={email} onChange={(e) => setEmail(e.target.value)} required />
      <Field label="Password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
      <label className="mb-[22px] flex min-h-[44px] items-center gap-2 text-[14px]">
        <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} className="h-4 w-4 accent-forest" />
        Keep me signed in
      </label>
      <button type="submit" className="btn btn-solid btn-full" disabled={busy}>{busy ? 'Logging in…' : 'Log in'}</button>
    </form>
  );
}

function SignupForm({ initialRole }) {
  const { register } = useAuth();
  const finish = useFinish();
  const [f, setF] = useState({ name: '', email: '', phone: '', password: '', role: initialRole });
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      finish(await register(f));
    } catch (error) {
      setErr(error);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate>
      <h2 className="mb-6 mt-2 font-serif text-[40px] leading-none">Create your account</h2>
      <p className="mb-3 text-[11.5px] font-extrabold uppercase tracking-[.1em] text-mute" id="role-label">Choose your role</p>
      <div role="group" aria-labelledby="role-label" className="mb-5 flex flex-wrap gap-2">
        <button type="button" className="chip" aria-pressed={f.role === 'customer'} onClick={() => setF({ ...f, role: 'customer' })}>I want to shop</button>
        <button type="button" className="chip" aria-pressed={f.role === 'vendor'} onClick={() => setF({ ...f, role: 'vendor' })}>I want to sell</button>
      </div>
      {err && !err.field('email') && !err.field('password') && <p role="alert" className="mb-4 text-[14px] font-semibold text-bad">{err.field('role') || err.message}</p>}
      <Field label="Full name" autoComplete="name" value={f.name} onChange={set('name')} error={err?.field('name')} />
      <Field label="Email" type="email" autoComplete="email" value={f.email} onChange={set('email')} error={err?.field('email')} required />
      <Field label="Mobile" type="tel" autoComplete="tel" placeholder="98XXXXXXXX" value={f.phone} onChange={set('phone')} error={err?.field('phone')} />
      <Field label="Password" type="password" autoComplete="new-password" value={f.password} onChange={set('password')} error={err?.field('password') || err?.field('non_field_errors')} required />
      <button type="submit" className="btn btn-solid btn-full" disabled={busy}>
        {busy ? 'Creating account…' : f.role === 'vendor' ? 'Continue to shop details' : 'Create account'}
      </button>
    </form>
  );
}
