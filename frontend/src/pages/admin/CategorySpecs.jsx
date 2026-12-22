/**
 * A5 Category spec templates (/admin/categories). Pick a category, edit its
 * fields (type, required, match weight, used in compare), save. Weights feed
 * offer matching in Step 11. Also lets the admin add a category.
 */
import { useCallback, useEffect, useState } from 'react';
import DashShell from '../../components/DashShell.jsx';
import Note from '../../components/Note.jsx';
import { api } from '../../lib/api.js';

const TYPES = [['text', 'Text'], ['number', 'Number'], ['variant', 'Variant']];
const NEW_ROW = { key: '', label: '', type: 'text', required: false, match_weight: 0, use_in_compare: true, unit: '', isNew: true };

function keyFrom(label) {
  const k = label.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 30);
  return /^[a-z]/.test(k) ? k : k ? `f_${k}`.slice(0, 30) : '';
}

export default function CategorySpecs() {
  const [tree, setTree] = useState([]);
  const [selected, setSelected] = useState(null);

  const loadTree = useCallback(async (selectId) => {
    const data = await api('/admin/categories/');
    setTree(data);
    const flat = data.flatMap((c) => [c, ...c.children]);
    setSelected(flat.find((c) => c.id === selectId) || flat.find((c) => c.children.length === 0 && c.parent) || flat[0] || null);
  }, []);

  useEffect(() => { loadTree(null); }, [loadTree]);

  return (
    <DashShell role="admin">
      <h1 className="dash-title mb-6">Category specs</h1>
      <div className="grid items-start gap-[clamp(24px,3vw,36px)] xl:grid-cols-[210px_minmax(0,1fr)]">
        <div>
          <nav aria-label="Categories" className="box py-3">
            <ul>
              {tree.map((c) => (
                <li key={c.id}>
                  <CategoryButton c={c} selected={selected} onSelect={setSelected} />
                  {c.children.length > 0 && (
                    <ul className="pl-3">{c.children.map((s) => <li key={s.id}><CategoryButton c={s} selected={selected} onSelect={setSelected} /></li>)}</ul>
                  )}
                </li>
              ))}
            </ul>
          </nav>
          <AddCategory tree={tree} onAdded={(id) => loadTree(id)} />
        </div>
        {selected && <TemplateEditor key={selected.id} category={selected} onSaved={() => loadTree(selected.id)} />}
      </div>
    </DashShell>
  );
}

function CategoryButton({ c, selected, onSelect }) {
  const on = selected?.id === c.id;
  return (
    <button type="button" onClick={() => onSelect(c)} aria-current={on ? 'true' : undefined}
      className={`flex min-h-[40px] w-full items-center justify-between gap-2 border-b border-line text-left text-[14.5px] ${c.parent ? '' : 'font-semibold'} ${on ? 'font-extrabold text-forest' : 'text-[#3b4239]'} ${c.is_active ? '' : 'line-through opacity-60'}`}>
      {c.name}
      {c.has_template && <span className="text-[10px] font-extrabold uppercase tracking-[.1em] text-mute">specs</span>}
    </button>
  );
}

function AddCategory({ tree, onAdded }) {
  const [name, setName] = useState('');
  const [parent, setParent] = useState('');
  const [error, setError] = useState('');

  async function add(e) {
    e.preventDefault();
    setError('');
    try {
      const c = await api('/admin/categories/', { method: 'POST', body: { name, parent: parent ? Number(parent) : null } });
      setName('');
      onAdded(c.id);
    } catch (err) {
      setError(err.field('name') || err.field('parent') || err.message);
    }
  }

  return (
    <form onSubmit={add} className="mt-5">
      <p className="box-title">Add category</p>
      <label htmlFor="new-cat" className="sr-only">Category name</label>
      <input id="new-cat" className="inp mb-2" placeholder="Name, e.g. Tablets" value={name} onChange={(e) => setName(e.target.value)} />
      <label htmlFor="new-cat-parent" className="sr-only">Parent</label>
      <select id="new-cat-parent" className="inp mb-2" value={parent} onChange={(e) => setParent(e.target.value)}>
        <option value="">Top level</option>
        {tree.map((c) => <option key={c.id} value={c.id}>Inside {c.name}</option>)}
      </select>
      {error && <p className="mb-2 text-[13px] font-semibold text-bad">{error}</p>}
      <button type="submit" className="btn btn-ghost btn-sm" disabled={!name.trim()}>Add</button>
    </form>
  );
}

function TemplateEditor({ category, onSaved }) {
  const [rows, setRows] = useState(null);
  const [inherited, setInherited] = useState([]);
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api(`/admin/categories/${category.id}/spec-template/`).then((t) => {
      setRows(t.fields);
      setInherited(t.inherited);
    });
  }, [category.id]);

  function update(i, patch) {
    setRows(rows.map((r, j) => {
      if (j !== i) return r;
      const next = { ...r, ...patch };
      if (r.isNew && 'label' in patch) next.key = keyFrom(patch.label);
      if (next.type === 'variant') { next.match_weight = 0; next.use_in_compare = false; }
      return next;
    }));
    setMessage('');
  }

  async function save() {
    setBusy(true);
    setErrors({});
    try {
      const t = await api(`/admin/categories/${category.id}/spec-template/`, {
        method: 'PUT',
        body: { fields: rows.map(({ isNew, ...r }) => ({ ...r, match_weight: Number(r.match_weight) || 0 })) },
      });
      setRows(t.fields);
      setInherited([]);
      setMessage('Template saved.');
      onSaved();
    } catch (e) {
      setErrors(e.data?.fields || {});
      setMessage(typeof e.data?.fields === 'object' ? 'Fix the highlighted rows.' : e.message);
    } finally {
      setBusy(false);
    }
  }

  if (!rows) return <p className="text-mute">Loading…</p>;
  const total = rows.reduce((s, r) => s + (Number(r.match_weight) || 0), 0);

  return (
    <section aria-labelledby="tpl-title">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <h2 id="tpl-title" className="font-serif text-[30px] leading-none">{category.path}</h2>
        <button type="button" className="btn btn-solid btn-sm" onClick={save} disabled={busy}>{busy ? 'Saving…' : 'Save template'}</button>
      </div>
      <Note title="Tip">Brand and model decide whether two listings are the same product, so give them the highest weights. Numbers are compared by closeness. Variants (colour, size) never count.</Note>
      {rows.length === 0 && inherited.length > 0 && (
        <Note title="Inherited">
          This category uses the template of its parent ({inherited.map((x) => x.label).join(', ')}).{' '}
          <button type="button" className="font-bold underline" onClick={() => setRows(inherited.map((x) => ({ ...x })))}>Copy it here to change it</button>
        </Note>
      )}
      {message && <p role="status" className={`mb-3 text-[14px] font-semibold ${Object.keys(errors).length ? 'text-bad' : 'text-good'}`}>{message}</p>}
      <div className="overflow-x-auto border border-line">
        <table className="tbl min-w-[820px] [&_td]:px-2.5 [&_th]:px-2.5">
          <thead>
            <tr><th>Field</th><th>Type</th><th>Unit</th><th>Required</th><th className="text-right">Weight %</th><th>Compare</th><th><span className="sr-only">Remove</span></th></tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className={errors[i] ? '[&>td]:bg-[#f6e3df]' : ''}>
                <td>
                  <label className="sr-only" htmlFor={`l${i}`}>Label</label>
                  <input id={`l${i}`} className="inp h-[38px] min-w-[170px] font-bold" value={r.label} onChange={(e) => update(i, { label: e.target.value })} />
                  <span className="mt-1 block text-[11.5px] text-mute">key: {r.key || '—'}</span>
                  {errors[i] && <span className="mt-1 block text-[12.5px] font-semibold text-bad">{errors[i]}</span>}
                </td>
                <td>
                  <select aria-label="Type" className="inp h-[38px] w-[110px]" value={r.type} onChange={(e) => update(i, { type: e.target.value })}>
                    {TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                  </select>
                </td>
                <td><input aria-label="Unit" className="inp h-[38px] w-[80px]" value={r.unit} onChange={(e) => update(i, { unit: e.target.value })} placeholder="none" /></td>
                <td><input aria-label="Required" type="checkbox" className="h-5 w-5 accent-forest" checked={r.required} onChange={(e) => update(i, { required: e.target.checked })} /></td>
                <td className="text-right"><input aria-label="Match weight" inputMode="numeric" className="inp h-[38px] w-[72px] text-right" value={r.match_weight} disabled={r.type === 'variant'} onChange={(e) => update(i, { match_weight: e.target.value })} /></td>
                <td><input aria-label="Used in compare" type="checkbox" className="h-5 w-5 accent-forest" checked={r.use_in_compare} disabled={r.type === 'variant'} onChange={(e) => update(i, { use_in_compare: e.target.checked })} /></td>
                <td><button type="button" aria-label={`Remove ${r.label || "field"}`} title="Remove field" className="grid h-9 w-9 place-items-center text-[15px] font-bold text-mute hover:text-bad" onClick={() => setRows(rows.filter((_, j) => j !== i))}>✕</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-4 flex flex-wrap items-center justify-between gap-4">
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => setRows([...rows, { ...NEW_ROW }])}>Add field</button>
        <p className="text-[13.5px] text-mute">Total match weight: <b className="text-forest">{total}%</b> (scaled to 90% when matching)</p>
      </div>
    </section>
  );
}
