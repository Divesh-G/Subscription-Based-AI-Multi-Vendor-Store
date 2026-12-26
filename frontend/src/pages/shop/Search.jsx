/**
 * C2 search results: /search?q=&category=&min_price=&max_price=&vendor=&sort=&exact=&page=
 * Uses GET search/ (algorithm 3): typo correction with "Did you mean", Romanized Nepali
 * synonyms and best-match ranking (title > brand > category > description).
 */
import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import ProductCard from '../../components/ProductCard.jsx';
import SiteFooter from '../../components/SiteFooter.jsx';
import SiteHeader from '../../components/SiteHeader.jsx';
import { api } from '../../lib/api.js';
import useCategories from '../../lib/useCategories.js';

const SORTS = [['best', 'Best match'], ['trust', 'Trust Score'], ['price_asc', 'Price: low to high'], ['price_desc', 'Price: high to low'], ['new', 'Newest']];
const TRUST_STEPS = [60, 80, 90];
const PAGE_SIZE = 24;

function findCategory(tree, slug) {
  for (const c of tree) {
    if (c.slug === slug) return c;
    const child = c.children.find((x) => x.slug === slug);
    if (child) return child;
  }
  return null;
}

/** "You typed samsng. We searched for samsung instead. Search exactly “samsng”" */
function DidYouMean({ typed, used, onExact }) {
  return (
    <div className="mt-6 flex flex-wrap items-baseline gap-x-4 gap-y-1 border-y border-line bg-sand-lt px-4 py-3 text-[14.5px]">
      <span className="eyebrow">Did you mean</span>
      <span>
        You typed <b>{typed}</b>. We searched for <b>{used}</b> instead.{' '}
        <button type="button" className="font-semibold text-terra underline underline-offset-2" onClick={onExact}>Search exactly “{typed}”</button>
      </span>
    </div>
  );
}

function FilterPanel({ data, params, setParams }) {
  const [min, setMin] = useState(params.get('min_price') || '');
  const [max, setMax] = useState(params.get('max_price') || '');
  useEffect(() => { setMin(params.get('min_price') || ''); setMax(params.get('max_price') || ''); }, [params]);
  const current = params.get('category');
  const cats = data?.categories || [];
  const parents = cats.filter((c) => !c.parent);

  function update(changes) {
    const next = new URLSearchParams(params);
    Object.entries(changes).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
    next.delete('page');
    setParams(next);
  }

  function row(c, child) {
    const on = c.slug === current;
    return (
      <li key={c.slug}>
        <button type="button" aria-pressed={on} onClick={() => update({ category: on ? '' : c.slug })}
          className={`flex w-full justify-between py-1.5 text-left text-[14.5px] ${child ? 'pl-4' : ''} ${on ? 'font-bold text-forest' : 'text-[#3b4239] hover:text-forest'}`}>
          <span>{c.name}</span><span className="text-mute">{c.count}</span>
        </button>
      </li>
    );
  }

  return (
    <aside className="space-y-7">
      <section>
        <h2 className="eyebrow mb-2 border-b border-line pb-2">Category</h2>
        {parents.length === 0 ? <p className="text-[14px] text-mute">No matching categories.</p> : (
          <ul>
            {parents.map((p) => [row(p, false), ...cats.filter((c) => c.parent === p.slug).map((c) => row(c, true))])}
          </ul>
        )}
      </section>
      <section>
        <h2 className="eyebrow mb-3 border-b border-line pb-2">Minimum Trust Score</h2>
        <div className="flex flex-wrap gap-2">
          {TRUST_STEPS.map((n) => {
            const on = params.get('min_trust') === String(n);
            return <button key={n} type="button" className="chip" aria-pressed={on} onClick={() => update({ min_trust: on ? '' : String(n) })}>{n}+</button>;
          })}
        </div>
      </section>
      <section>
        <h2 className="eyebrow mb-3 border-b border-line pb-2">Price (Rs.)</h2>
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); update({ min_price: min, max_price: max }); }}>
          <input className="inp h-[40px]" inputMode="numeric" placeholder="Min" aria-label="Minimum price" value={min} onChange={(e) => setMin(e.target.value.replace(/[^0-9]/g, ''))} />
          <input className="inp h-[40px]" inputMode="numeric" placeholder="Max" aria-label="Maximum price" value={max} onChange={(e) => setMax(e.target.value.replace(/[^0-9]/g, ''))} />
          <button type="submit" className="btn btn-ghost btn-sm">Go</button>
        </form>
        {(params.get('min_price') || params.get('max_price')) && (
          <button type="button" className="mt-2 text-[13.5px] text-mute underline" onClick={() => update({ min_price: '', max_price: '' })}>Clear price</button>
        )}
      </section>
    </aside>
  );
}

function Pagination({ count, page, go }) {
  const pages = Math.ceil(count / PAGE_SIZE);
  if (pages <= 1) return null;
  const nums = [...new Set([1, page - 1, page, page + 1, pages])].filter((n) => n >= 1 && n <= pages).sort((a, b) => a - b);
  return (
    <nav aria-label="Pages" className="mt-12 flex flex-wrap justify-center gap-2">
      <button type="button" className="chip" disabled={page === 1} onClick={() => go(page - 1)}>Previous</button>
      {nums.map((n, i) => (
        <span key={n} className="contents">
          {i > 0 && n - nums[i - 1] > 1 && <span className="self-center px-1 text-mute">…</span>}
          <button type="button" className="chip" aria-pressed={n === page} aria-current={n === page ? 'page' : undefined} onClick={() => go(n)}>{n}</button>
        </span>
      ))}
      <button type="button" className="chip" disabled={page === pages} onClick={() => go(page + 1)}>Next</button>
    </nav>
  );
}

export default function Search() {
  const [params, setParams] = useSearchParams();
  const categories = useCategories();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    setLoading(true);
    setError('');
    api(`/search/?${params.toString()}`, { auth: false })
      .then(setData)
      .catch(() => setError('Search is not available right now. Please try again.'))
      .finally(() => setLoading(false));
  }, [params]);

  function setParam(key, value) {
    const next = new URLSearchParams(params);
    value ? next.set(key, value) : next.delete(key);
    if (key !== 'page') next.delete('page');
    setParams(next);
  }

  const q = params.get('q');
  const page = Number(params.get('page') || 1);
  const shown = data?.corrected_query || q;
  const category = findCategory(categories, params.get('category'));
  const title = q ? <>Results for <em>“{shown}”</em></> : category ? category.name : params.get('vendor') ? 'Shop products' : <>All <em>products</em></>;
  const sort = data?.sort || params.get('sort') || (q ? 'best' : 'new');
  const sorts = q ? SORTS : SORTS.filter(([v]) => v !== 'best');
  const items = data?.results || [];

  return (
    <>
      <SiteHeader />
      <main className="mx-auto max-w-6xl px-6 pb-20 pt-8">
        <p className="eyebrow mb-3">Home / Search</p>
        <h1 className="page-title">{title}</h1>
        {data?.corrected_query && (
          <DidYouMean typed={q} used={data.corrected_query} onExact={() => setParam('exact', '1')} />
        )}
        {data?.exact && q && (
          <p className="mt-4 text-[14px] text-mute">
            Showing results for exactly “{q}”.{' '}
            <button type="button" className="underline" onClick={() => setParam('exact', '')}>Let us fix spelling</button>
          </p>
        )}
        <div className="mt-8 grid gap-10 md:grid-cols-[220px_1fr]">
          <FilterPanel data={data} params={params} setParams={setParams} />
          <div>
            <div className="mb-8 flex flex-wrap items-center justify-between gap-4 border-b border-line pb-4">
              <p className="text-[14px] font-semibold text-mute" aria-live="polite">
                {data ? `${data.count} product${data.count === 1 ? '' : 's'}${data.count ? ` from ${data.shop_count} shop${data.shop_count === 1 ? '' : 's'}` : ''}` : ' '}
              </p>
              <label className="flex items-center gap-2 text-[14px] font-semibold">
                Sort
                <select className="inp h-[40px] w-auto" value={sort} onChange={(e) => setParam('sort', e.target.value)}>
                  {sorts.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
              </label>
            </div>
            {error ? <p className="py-16 text-center text-bad">{error}</p>
              : !loading && items.length === 0 ? (
                <div className="py-16 text-center">
                  <p className="text-mute">Nothing found{q ? <> for “{q}”</> : ''}. Check the spelling, use fewer words or browse a category.</p>
                </div>
              ) : (
                <div className={`grid grid-cols-2 gap-x-5 gap-y-10 lg:grid-cols-3 ${loading ? 'opacity-60' : ''}`}>
                  {items.map((p) => <ProductCard key={p.id} product={p} />)}
                </div>
              )}
            {data && <Pagination count={data.count} page={page} go={(n) => { setParam('page', String(n)); window.scrollTo(0, 0); }} />}
          </div>
        </div>
      </main>
      <SiteFooter />
    </>
  );
}
