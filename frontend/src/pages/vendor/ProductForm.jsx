/**
 * V4 Add / edit product (/vendor/products/new, /vendor/products/:id/edit).
 * Spec fields come from the category's spec template. Saving: 1) save details
 * (always as draft for new products), 2) upload new photos, 3) set the status.
 * MatchPrompt (algorithm 4) and CategorySuggestion + PriceCheck (algorithm 5, Naive Bayes and log-price z) help
 * while typing. Publishing can hold a product as 'flagged' until an admin checks it.
 */
import { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import DashShell from '../../components/DashShell.jsx';
import Field from '../../components/Field.jsx';
import Note from '../../components/Note.jsx';
import { api } from '../../lib/api.js';
import { fieldLabel, rs } from '../../lib/format.js';
import useCategories from '../../lib/useCategories.js';

const MAX_PHOTOS = 6;
const EMPTY = { title: '', category: '', price: '', mrp: '', stock: '0', description: '' };

export default function ProductForm() {
  const { id } = useParams();
  const navigate = useNavigate();
  const categories = useCategories();
  const [f, setF] = useState(EMPTY);
  const [specs, setSpecs] = useState({});
  const [variants, setVariants] = useState({}); // key -> "Graphite, Silver"
  const [template, setTemplate] = useState([]);
  const [images, setImages] = useState([]); // saved photos
  const [files, setFiles] = useState([]); // new photos
  const [status, setStatus] = useState('draft');
  const [flags, setFlags] = useState([]); // why it is held (flagged) or was sent back (draft)
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState('');
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  useEffect(() => {
    if (!id) return;
    api(`/vendor/products/${id}/`).then((p) => {
      setF({ title: p.title, category: String(p.category), price: p.price, mrp: p.mrp || '', stock: String(p.stock), description: p.description });
      setSpecs(Object.fromEntries(Object.entries(p.specs).map(([k, v]) => [k, String(v)])));
      const grouped = {};
      p.variants.forEach((v) => { grouped[v.key] = grouped[v.key] ? `${grouped[v.key]}, ${v.value}` : v.value; });
      setVariants(grouped);
      setImages(p.images);
      setStatus(p.status);
      setFlags(p.flags || []);
    }).catch((e) => setErr(e));
  }, [id]);

  useEffect(() => {
    if (!f.category) return setTemplate([]);
    api(`/categories/${f.category}/spec-template/`, { auth: false }).then((t) => setTemplate(t.fields)).catch(() => setTemplate([]));
  }, [f.category]);

  // V4 MatchPrompt (algorithm 4): is another shop already selling this item?
  const [match, setMatch] = useState(null);
  useEffect(() => {
    const hasKey = ['brand', 'model'].some((k) => String(specs[k] || '').trim());
    if (!f.category || f.title.trim().length < 3 || !hasKey) return setMatch(null);
    const t = setTimeout(() => {
      const q = new URLSearchParams({ category: f.category, title: f.title, specs: JSON.stringify(specs) });
      if (id) q.set('exclude', id);
      api(`/vendor/products/match/?${q}`).then((d) => setMatch(d.match)).catch(() => setMatch(null));
    }, 600);
    return () => clearTimeout(t);
  }, [f.category, f.title, specs, id]);

  // V4 CategorySuggestion and PriceCheck (algorithm 5)
  const [nb, setNb] = useState(null);
  const [hideSuggestion, setHideSuggestion] = useState(false);
  useEffect(() => {
    if (f.title.trim().length < 3) return setNb(null);
    const t = setTimeout(() => {
      const body = { title: f.title, description: f.description, category: f.category || null, price: f.price || null, product: id || null };
      api('/vendor/classify/', { method: 'POST', body }).then(setNb).catch(() => setNb(null));
    }, 600);
    return () => clearTimeout(t);
  }, [f.title, f.description, f.category, f.price, id]);

  function copyMatchSpecs() {
    const keys = new Set(template.filter((x) => x.type !== 'variant').map((x) => x.key));
    const copied = Object.fromEntries(Object.entries(match.product.specs).filter(([k]) => keys.has(k)).map(([k, v]) => [k, String(v)]));
    setSpecs({ ...specs, ...copied });
  }

  const specFields = template.filter((x) => x.type !== 'variant');
  const variantFields = template.filter((x) => x.type === 'variant');
  const photoCount = images.length + files.length;

  const checks = useMemo(() => [
    ['Title and category', f.title.trim().length >= 3 && f.category],
    ['Price', Number(f.price) > 0],
    ['Required specifications', specFields.filter((x) => x.required).every((x) => String(specs[x.key] || '').trim())],
    ['At least one photo', photoCount > 0],
  ], [f, specs, specFields, photoCount]);

  function body() {
    return {
      ...f,
      mrp: f.mrp === '' ? null : f.mrp,
      stock: Number(f.stock) || 0,
      category: Number(f.category),
      specs,
      variants: variantFields.flatMap((v) => (variants[v.key] || '').split(',').map((value) => ({ key: v.key, value: value.trim() })).filter((x) => x.value)),
    };
  }

  async function save(nextStatus) {
    setBusy(nextStatus);
    setErr(null);
    let productId = id;
    try {
      const saved = id
        ? await api(`/vendor/products/${id}/`, { method: 'PATCH', body: body() })
        : await api('/vendor/products/', { method: 'POST', body: { ...body(), status: 'draft' } });
      productId = saved.id;
      if (files.length) {
        const form = new FormData();
        files.forEach((file) => form.append('images', file));
        await api(`/vendor/products/${productId}/images/`, { method: 'POST', form });
      }
      let final = saved;
      if (nextStatus !== saved.status) {
        final = await api(`/vendor/products/${productId}/`, { method: 'PATCH', body: { status: nextStatus } });
      }
      if (final.status === 'flagged') { // held by algorithm 5: stay and say why
        setStatus('flagged');
        setFlags(final.flags || []);
        setBusy('');
        if (!id) navigate(`/vendor/products/${productId}/edit`, { replace: true });
        window.scrollTo(0, 0);
        return;
      }
      navigate('/vendor/products');
    } catch (e) {
      setErr(e);
      setBusy('');
      if (!id && productId) navigate(`/vendor/products/${productId}/edit`, { replace: true }); // saved as draft; keep editing
    }
  }

  async function removeImage(imageId) {
    try {
      await api(`/vendor/products/${id}/images/${imageId}/`, { method: 'DELETE' });
      setImages(images.filter((i) => i.id !== imageId));
    } catch (e) {
      setErr(e);
    }
  }

  async function remove() {
    if (!window.confirm('Delete this product? This cannot be undone.')) return;
    await api(`/vendor/products/${id}/`, { method: 'DELETE' });
    navigate('/vendor/products');
  }

  function addFiles(list) {
    const room = MAX_PHOTOS - photoCount;
    setFiles([...files, ...Array.from(list).slice(0, Math.max(room, 0))]);
  }

  const specErr = (key) => err?.data?.specs?.[key];
  const general = err && !err.data?.specs && (err.field('status') || err.field('images') || err.field('variants') || err.data?.detail || (Object.keys(err.data || {}).length ? '' : err.message));

  return (
    <DashShell role="vendor">
      <form onSubmit={(e) => { e.preventDefault(); save('active'); }} noValidate>
        <div className="mb-[22px] flex flex-wrap items-end justify-between gap-4">
          <h1 className="dash-title">{id ? 'Edit product' : 'Add a product'}</h1>
          <div className="flex gap-2.5">
            <button type="button" className="btn btn-ghost btn-sm" disabled={!!busy} onClick={() => save('draft')}>{busy === 'draft' ? 'Saving…' : 'Save draft'}</button>
            <button type="submit" className="btn btn-solid btn-sm" disabled={!!busy}>{busy === 'active' ? 'Publishing…' : status === 'active' ? 'Save and keep live' : 'Publish'}</button>
          </div>
        </div>

        <div className="grid items-start gap-[clamp(24px,4vw,48px)] xl:grid-cols-[minmax(0,1fr)_300px]">
          <div className="min-w-0">
            {status === 'flagged' && (
              <Note title="Held" tone="bad">
                An admin checks this product before it goes live. {flags.map((x) => x.text).join('. ')}.
                <span className="mt-1 block text-[13px] text-mute">If it is right, wait for the admin. If not, fix it and publish again.</span>
              </Note>
            )}
            {status === 'draft' && flags.length > 0 && (
              <Note title="Sent back" tone="bad">An admin asked you to fix this before it goes live. {flags.map((x) => x.text).join('. ')}.</Note>
            )}
            {general && <Note title="Check">{general}</Note>}
            <Field label="Product title" value={f.title} onChange={set('title')} error={err?.field('title')} maxLength={160} required />
            <CategorySuggestion nb={nb} chosen={f.category} hidden={hideSuggestion} onAccept={(cid) => setF({ ...f, category: String(cid) })} onHide={() => setHideSuggestion(true)} />
            <div className="grid gap-x-3.5 sm:grid-cols-2">
              <Field label="Category" as="select" value={f.category} onChange={set('category')} error={err?.field('category')} required>
                <option value="" disabled>Choose a category</option>
                {categories.map((c) => (
                  <optgroup key={c.id} label={c.name}>
                    <option value={c.id}>{c.name} (general)</option>
                    {c.children.map((s) => <option key={s.id} value={s.id}>{c.name} / {s.name}</option>)}
                  </optgroup>
                ))}
              </Field>
              <div className="grid grid-cols-2 gap-x-3.5">
                <Field label="Price (Rs.)" inputMode="decimal" value={f.price} onChange={set('price')} error={err?.field('price')} required />
                <Field label="MRP (optional)" inputMode="decimal" value={f.mrp} onChange={set('mrp')} error={err?.field('mrp')} />
              </div>
            </div>

            <PriceCheck nb={nb} chosen={f.category} />

            {specFields.length > 0 && (
              <>
                <h2 className="section-title mt-4">Specifications <small className="font-sans text-[12.5px] tracking-normal text-mute">required ones are used to compare sellers</small></h2>
                <div className="grid gap-x-3.5 sm:grid-cols-2 lg:grid-cols-3">
                  {specFields.map((x) => (
                    <Field key={x.key} label={`${fieldLabel(x)}${x.required ? ' *' : ''}`} inputMode={x.type === 'number' ? 'decimal' : undefined} value={specs[x.key] || ''} onChange={(e) => setSpecs({ ...specs, [x.key]: e.target.value })} error={specErr(x.key)} />
                  ))}
                </div>
              </>
            )}

            <Field label="Description" as="textarea" value={f.description} onChange={set('description')} error={err?.field('description')} maxLength={4000} className="[&_textarea]:h-[130px]" />

            <div className="grid gap-x-3.5 sm:grid-cols-[1.3fr_1fr]">
              <div className="mb-4">
                <p className="field-label mb-1.5">Photos ({photoCount}/{MAX_PHOTOS})</p>
                {(images.length > 0 || files.length > 0) && (
                  <ul className="mb-2.5 grid grid-cols-4 gap-2">
                    {images.map((img) => (
                      <li key={img.id} className="relative">
                        <img src={img.url} alt="" className="aspect-[4/5] w-full object-cover" />
                        <button type="button" onClick={() => removeImage(img.id)} className="absolute right-1 top-1 bg-white px-1.5 text-[12px] font-bold" aria-label="Remove photo">✕</button>
                      </li>
                    ))}
                    {files.map((file, i) => (
                      <li key={`${file.name}-${i}`} className="relative">
                        <img src={URL.createObjectURL(file)} alt="" className="aspect-[4/5] w-full object-cover opacity-80" />
                        <button type="button" onClick={() => setFiles(files.filter((_, j) => j !== i))} className="absolute right-1 top-1 bg-white px-1.5 text-[12px] font-bold" aria-label="Remove new photo">✕</button>
                      </li>
                    ))}
                  </ul>
                )}
                {photoCount < MAX_PHOTOS && (
                  <label className="grid min-h-[80px] cursor-pointer place-items-center border border-dashed border-sand px-4 py-5 text-center text-[14.5px] text-mute hover:border-forest">
                    <span>Add product photos<small className="mt-1 block text-[12px]">Up to {MAX_PHOTOS} images, 4:5 works best</small></span>
                    <input type="file" accept=".png,.jpg,.jpeg,.webp" multiple className="sr-only" onChange={(e) => { addFiles(e.target.files); e.target.value = ''; }} />
                  </label>
                )}
              </div>
              <div>
                <Field label="Stock" inputMode="numeric" value={f.stock} onChange={set('stock')} error={err?.field('stock')} />
                {variantFields.map((v) => (
                  <Field key={v.key} label={`${v.label} options`} placeholder="e.g. Black, Silver" value={variants[v.key] || ''} onChange={(e) => setVariants({ ...variants, [v.key]: e.target.value })} />
                ))}
              </div>
            </div>
            {id && <button type="button" onClick={remove} className="mt-6 text-[14px] font-bold text-bad underline underline-offset-4">Delete product</button>}
          </div>

          <aside className="grid content-start gap-5">
          {match && (
            <section className="box" aria-live="polite" aria-labelledby="match-title">
              <h2 id="match-title" className="box-title">{match.decision === 'auto' ? 'Looks like an existing product' : 'Might be an existing product'}</h2>
              <p className="mb-3 text-[14.5px]">
                <b>{match.product.title}</b> is already sold by {match.shops} other shop{match.shops === 1 ? '' : 's'}. Match: <b>{Math.round(match.score * 100)}%</b>
              </p>
              <ul>
                {match.parts.filter((x) => x.key !== 'title').map((x) => (
                  <li key={x.key} className="flex justify-between gap-2.5 border-b border-line py-[7px] text-[14px]">
                    {x.label}
                    <span className={`font-bold ${x.similarity === 1 ? 'text-good' : 'text-warn'}`}>{x.similarity === 1 ? 'same' : x.a == null || x.b == null || x.a === '' ? 'missing' : 'differs'}</span>
                  </li>
                ))}
              </ul>
              <p className="mt-3 text-[13px] text-mute">
                {match.decision === 'auto'
                  ? 'When you publish, your listing joins it, so customers can compare your offer with the others.'
                  : 'After you publish, an admin checks whether it is the same product. Using the same details helps.'}
              </p>
              <button type="button" className="btn btn-solid btn-sm mt-3 w-full" onClick={copyMatchSpecs}>Use its specifications</button>
            </section>
          )}
          <div className="box">
            <h2 className="box-title">Before you publish</h2>
            <ul>
              {checks.map(([label, ok]) => (
                <li key={label} className="flex justify-between gap-2.5 border-b border-line py-[9px] text-[14.5px]">
                  {label}<span className={`font-bold ${ok ? 'text-good' : 'text-mute'}`}>{ok ? 'Done' : 'To do'}</span>
                </li>
              ))}
            </ul>
            <p className="mt-4 text-[13px] text-mute">Drafts are only visible to you. Published products appear in search and on your shop.</p>
          </div>
          </aside>
        </div>
      </form>
    </DashShell>
  );
}


/** "Suggested · Category: Mobile phones (91%) · Accept · Choose another" (Naive Bayes, top category). */
function CategorySuggestion({ nb, chosen, hidden, onAccept, onHide }) {
  const top = nb?.suggestions?.[0];
  if (!top || hidden) return null;
  const pct = Math.floor(top.confidence * 100); // 99.9% shows as 99%, never a certain-looking 100%
  if (String(top.id) === String(chosen)) {
    return <p className="-mt-2 mb-4 text-[13px] text-mute">Category check: fits <b className="text-forest">{top.path}</b> ({pct}%).</p>;
  }
  return (
    <Note title={nb.category_flag ? 'Check' : 'Suggested'} tone={nb.category_flag ? 'bad' : ''}>
      Category: <b className="text-[14.5px] text-forest">{top.path} ({pct}%)</b>
      {' · '}<button type="button" className="font-semibold underline underline-offset-4" onClick={() => onAccept(top.id)}>Accept</button>
      {' · '}<button type="button" className="font-semibold underline underline-offset-4" onClick={onHide}>Choose another</button>
      {nb.category_flag && <span className="mt-1 block text-[13px]">Published in the category you chose, an admin checks it first.</span>}
    </Note>
  );
}

/** "Products in this category usually cost Rs. X to Rs. Y" (mean -/+ 2 std of log price). */
function PriceCheck({ nb, chosen }) {
  const p = nb?.price;
  if (!p || !chosen) return null;
  const range = `usually cost ${rs(p.low)} to ${rs(p.high)}`;
  if (p.position === 'inside') return <Note title="Price">Products in this category {range}. Your price is inside that range.</Note>;
  const side = p.position === 'below' ? 'below' : 'above';
  return (
    <Note title="Check" tone={p.ok ? '' : 'bad'}>
      Products in this category {range}. Your price is {p.ok ? `a little ${side}` : `far ${side}`} that range.
      {!p.ok && <span className="mt-1 block text-[13px]">Check for a missing or extra zero. At this price an admin checks it before it goes live.</span>}
    </Note>
  );
}
