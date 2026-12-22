/**
 * V4 Add / edit product (/vendor/products/new, /vendor/products/:id/edit).
 * Spec fields come from the category's spec template. Saving: 1) save details
 * (always as draft for new products), 2) upload new photos, 3) set the status.
 * Category suggestion, price check (Step 12) and match prompt (Step 11) come later.
 */
import { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import DashShell from '../../components/DashShell.jsx';
import Field from '../../components/Field.jsx';
import Note from '../../components/Note.jsx';
import { api } from '../../lib/api.js';
import { fieldLabel } from '../../lib/format.js';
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
    }).catch((e) => setErr(e));
  }, [id]);

  useEffect(() => {
    if (!f.category) return setTemplate([]);
    api(`/categories/${f.category}/spec-template/`, { auth: false }).then((t) => setTemplate(t.fields)).catch(() => setTemplate([]));
  }, [f.category]);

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
      if (nextStatus !== saved.status) {
        await api(`/vendor/products/${productId}/`, { method: 'PATCH', body: { status: nextStatus } });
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
            {status === 'flagged' && <Note title="Flagged">An admin is reviewing this product. You can still edit it.</Note>}
            {general && <Note title="Check">{general}</Note>}
            <Field label="Product title" value={f.title} onChange={set('title')} error={err?.field('title')} maxLength={160} required />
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

          <aside className="box">
            <h2 className="box-title">Before you publish</h2>
            <ul>
              {checks.map(([label, ok]) => (
                <li key={label} className="flex justify-between gap-2.5 border-b border-line py-[9px] text-[14.5px]">
                  {label}<span className={`font-bold ${ok ? 'text-good' : 'text-mute'}`}>{ok ? 'Done' : 'To do'}</span>
                </li>
              ))}
            </ul>
            <p className="mt-4 text-[13px] text-mute">Drafts are only visible to you. Published products appear in search and on your shop.</p>
          </aside>
        </div>
      </form>
    </DashShell>
  );
}
