/**
 * C3 Reviews: summary (average, star bars), the customer's own review or form, and the list.
 * Only customers whose order of this product was delivered see the form ("Verified buyers only").
 */
import { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext.jsx';
import { api } from '../lib/api.js';
import Stars, { StarInput } from './Stars.jsx';

function when(iso) {
  return new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
}

function ReviewForm({ slug, existing, onSaved, onCancel }) {
  const [rating, setRating] = useState(existing?.rating || 0);
  const [text, setText] = useState(existing?.text || '');
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);

  async function save(e) {
    e.preventDefault();
    if (!rating) return setErr({ rating: 'Choose from 1 to 5 stars.' });
    setBusy(true);
    setErr(null);
    try {
      await api(existing ? `/reviews/${existing.id}/` : `/products/${slug}/reviews/`, {
        method: existing ? 'PATCH' : 'POST', body: { rating, text },
      });
      onSaved();
    } catch (error) {
      setErr({ rating: error.field('rating'), text: error.field('text'), detail: error.field('detail') || (!error.data && error.message) });
      setBusy(false);
    }
  }

  return (
    <form onSubmit={save} noValidate className="border-y border-line py-6">
      <StarInput value={rating} onChange={setRating} error={err?.rating} />
      <label className="field-label mb-2 mt-5 block" htmlFor="review-text">What should other buyers know? (optional)</label>
      <textarea id="review-text" className="inp min-h-[110px]" maxLength={1000} value={text} onChange={(e) => setText(e.target.value)}
        placeholder="Quality, delivery, whether it matched the description" aria-invalid={!!err?.text} />
      <p className="mt-1 text-right text-[12px] text-mute">{text.length} / 1000</p>
      {(err?.text || err?.detail) && <p role="alert" className="text-[13px] font-semibold text-bad">{err.text || err.detail}</p>}
      <div className="mt-3 flex flex-wrap items-center gap-4">
        <button type="submit" className="btn btn-solid" disabled={busy}>{busy ? 'Saving…' : existing ? 'Save changes' : 'Post review'}</button>
        {onCancel && <button type="button" className="text-[14px] font-semibold underline underline-offset-4" onClick={onCancel}>Cancel</button>}
      </div>
    </form>
  );
}

export default function Reviews({ slug, onChange }) {
  const { user } = useAuth();
  const location = useLocation();
  const [data, setData] = useState(null);
  const [more, setMore] = useState([]);
  const [next, setNext] = useState(null);
  const [editing, setEditing] = useState(false);

  function load() {
    api(`/products/${slug}/reviews/`, { auth: !!user }).then((d) => {
      setData(d);
      setMore([]);
      setNext(d.next);
      setEditing(false);
    });
  }
  useEffect(load, [slug, user]);

  async function loadMore() {
    const d = await api(next.slice(next.indexOf('/api') + 4), { auth: !!user });
    setMore((m) => [...m, ...d.results]);
    setNext(d.next);
  }

  async function remove() {
    if (!window.confirm('Delete your review?')) return;
    await api(`/reviews/${data.me.review.id}/`, { method: 'DELETE' });
    load();
    onChange?.();
  }

  function saved() {
    load();
    onChange?.();
  }

  if (!data) return null;
  const { summary, me } = data;
  const list = [...data.results, ...more].filter((r) => !r.is_mine);
  const max = Math.max(1, ...Object.values(summary.stars));

  return (
    <section id="reviews" className="mt-16 scroll-mt-6 border-t-[1.5px] border-forest pt-8" aria-labelledby="reviews-title">
      <div className="grid gap-[clamp(28px,5vw,64px)] lg:grid-cols-[300px_minmax(0,1fr)]">
        <div>
          <h2 id="reviews-title" className="section-title">Reviews</h2>
          {summary.count > 0 ? (
            <>
              <p className="flex items-end gap-3">
                <span className="font-serif text-[56px] leading-none tracking-[-.02em]">{Number(summary.average).toFixed(1)}</span>
                <span className="pb-1.5"><Stars value={summary.average} /><span className="mt-1 block text-[13px] text-mute">{summary.count} review{summary.count > 1 ? 's' : ''}</span></span>
              </p>
              <dl className="mt-5 grid grid-cols-[28px_1fr_28px] items-center gap-x-2 gap-y-1.5 text-[13px]">
                {[5, 4, 3, 2, 1].map((s) => (
                  <div key={s} className="contents">
                    <dt className="text-mute">{s} ★</dt>
                    <dd className="h-[6px] bg-sand-lt"><span className="block h-full bg-forest" style={{ width: `${(summary.stars[s] / max) * 100}%` }} /></dd>
                    <dd className="text-right tabular-nums text-mute">{summary.stars[s]}</dd>
                  </div>
                ))}
              </dl>
            </>
          ) : (
            <p className="text-[14.5px] text-mute">No reviews yet.</p>
          )}
          <p className="mt-5 text-[12.5px] font-extrabold uppercase tracking-[.1em] text-mute">Verified buyers only</p>
        </div>

        <div>
          {me.state === 'can' && (
            <div className="mb-8">
              <h3 className="mb-1 text-[17px] font-bold">You bought this. How was it?</h3>
              <ReviewForm slug={slug} onSaved={saved} />
            </div>
          )}
          {me.review && (
            editing
              ? <div className="mb-8"><h3 className="mb-1 text-[17px] font-bold">Edit your review</h3><ReviewForm slug={slug} existing={me.review} onSaved={saved} onCancel={() => setEditing(false)} /></div>
              : (
                <article className="mb-8 border border-sand bg-sand-lt/60 p-5">
                  <p className="mb-2 text-[11px] font-extrabold uppercase tracking-[.1em] text-mute">Your review</p>
                  <Stars value={me.review.rating} />
                  {me.review.text && <p className="mt-2 text-[15px] leading-relaxed">{me.review.text}</p>}
                  <p className="mt-3 flex gap-4 text-[13.5px]">
                    <button type="button" className="font-semibold underline underline-offset-4" onClick={() => setEditing(true)}>Edit</button>
                    <button type="button" className="font-semibold underline underline-offset-4" onClick={remove}>Delete</button>
                  </p>
                </article>
              )
          )}
          {me.state === 'cannot' && !user && summary.count === 0 && (
            <p className="mb-6 text-[14.5px] text-mute">Bought this? <Link to={`/login?next=${encodeURIComponent(location.pathname)}`} className="font-semibold text-forest underline underline-offset-4">Log in</Link> to review it after delivery.</p>
          )}

          {list.length > 0 && (
            <ul>
              {list.map((r) => (
                <li key={r.id} className="border-b border-line py-5 first:pt-0">
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <Stars value={r.rating} size={14} />
                    <b className="text-[14px]">{r.author}</b>
                    <span className="text-[13px] text-mute">{when(r.created_at)}</span>
                  </div>
                  {r.text && <p className="mt-2 text-[15px] leading-relaxed text-[#3b4239]">{r.text}</p>}
                </li>
              ))}
            </ul>
          )}
          {next && <button type="button" className="btn btn-ghost mt-6" onClick={loadMore}>More reviews</button>}
        </div>
      </div>
    </section>
  );
}
