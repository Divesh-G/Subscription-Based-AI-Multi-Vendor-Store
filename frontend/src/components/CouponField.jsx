/** Coupon code on C5: apply, show what it gives (or why it no longer applies), remove. */
import { useState } from 'react';
import { api } from '../lib/api.js';

export default function CouponField({ coupon, onChange }) {
  const [code, setCode] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function send(method, body) {
    setBusy(true);
    setError('');
    try {
      await api('/cart/coupon/', { method, body });
      setCode('');
      await onChange();
    } catch (e) {
      setError(e.field('code') || e.message);
    } finally {
      setBusy(false);
    }
  }

  if (coupon) {
    return (
      <div className="mt-4 border-t border-line pt-4 text-[13.5px]">
        <p className="flex items-center justify-between gap-3">
          <span><b className="tracking-[.04em]">{coupon.code}</b>{coupon.description && <span className="text-mute"> · {coupon.description}</span>}</span>
          <button type="button" className="font-semibold underline underline-offset-4" onClick={() => send('DELETE')} disabled={busy}>Remove</button>
        </p>
        {coupon.error && <p role="alert" className="mt-1 font-semibold text-bad">{coupon.error}</p>}
      </div>
    );
  }
  return (
    <form className="mt-4 border-t border-line pt-4" onSubmit={(e) => { e.preventDefault(); if (code.trim()) send('POST', { code }); }}>
      <label htmlFor="coupon" className="field-label mb-2 block">Coupon code</label>
      <div className="flex gap-2">
        <input id="coupon" className="inp h-[42px] uppercase" value={code} onChange={(e) => setCode(e.target.value)} placeholder="e.g. PLUS10"
          maxLength={20} autoComplete="off" aria-invalid={!!error} aria-describedby={error ? 'coupon-err' : undefined} />
        <button type="submit" className="btn btn-ghost btn-sm h-[42px]" disabled={busy}>Apply</button>
      </div>
      {error && <p id="coupon-err" role="alert" className="mt-1.5 text-[13px] font-semibold text-bad">{error}</p>}
    </form>
  );
}
