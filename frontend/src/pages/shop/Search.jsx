/**
 * Product listing for /search?q=&category=&vendor=&sort=. Step 3 uses a plain
 * text match; C2 with filters, "Did you mean" and typo tolerance replaces it in Step 8.
 */
import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import ProductCard from '../../components/ProductCard.jsx';
import SiteFooter from '../../components/SiteFooter.jsx';
import SiteHeader from '../../components/SiteHeader.jsx';
import { api } from '../../lib/api.js';
import useCategories from '../../lib/useCategories.js';

const SORTS = [['new', 'Newest'], ['price_asc', 'Price: low to high'], ['price_desc', 'Price: high to low']];

function findCategory(tree, slug) {
  for (const c of tree) {
    if (c.slug === slug) return c;
    const child = c.children.find((x) => x.slug === slug);
    if (child) return child;
  }
  return null;
}

export default function Search() {
  const [params, setParams] = useSearchParams();
  const categories = useCategories();
  const [page, setPage] = useState(null);
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api(`/products/?${params.toString()}`, { auth: false })
      .then((d) => { setPage(d); setItems(d.results); })
      .finally(() => setLoading(false));
  }, [params]);

  async function more() {
    const next = new URL(page.next);
    const d = await api(next.pathname.replace(/^\/api/, '') + next.search, { auth: false });
    setPage(d);
    setItems((x) => [...x, ...d.results]);
  }

  const q = params.get('q');
  const category = findCategory(categories, params.get('category'));
  const title = q ? <>Results for <em>“{q}”</em></> : category ? category.name : params.get('vendor') ? 'Shop products' : <>All <em>products</em></>;

  function setParam(key, value) {
    const next = new URLSearchParams(params);
    value ? next.set(key, value) : next.delete(key);
    setParams(next);
  }

  return (
    <>
      <SiteHeader />
      <main className="mx-auto max-w-6xl px-6 pb-20 pt-8">
        <h1 className="page-title">{title}</h1>
        {category?.children?.length > 0 && (
          <div className="mt-5 flex flex-wrap gap-2">
            {category.children.map((c) => <button key={c.id} type="button" className="chip" onClick={() => setParam('category', c.slug)}>{c.name}</button>)}
          </div>
        )}
        <div className="mb-8 mt-6 flex flex-wrap items-center justify-between gap-4 border-b border-line pb-4">
          <p className="text-[14px] text-mute">{page ? `${page.count} product${page.count === 1 ? '' : 's'}` : ' '}</p>
          <label className="flex items-center gap-2 text-[14px] font-semibold">
            Sort
            <select className="inp h-[40px] w-auto" value={params.get('sort') || 'new'} onChange={(e) => setParam('sort', e.target.value === 'new' ? '' : e.target.value)}>
              {SORTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
        </div>
        {!loading && items.length === 0 ? (
          <p className="py-16 text-center text-mute">Nothing found. Try another word or browse a category.</p>
        ) : (
          <div className={`grid grid-cols-2 gap-x-5 gap-y-10 md:grid-cols-3 lg:grid-cols-4 ${loading ? 'opacity-60' : ''}`}>
            {items.map((p) => <ProductCard key={p.id} product={p} />)}
          </div>
        )}
        {page?.next && <div className="mt-12 text-center"><button type="button" className="btn btn-ghost" onClick={more}>Show more</button></div>}
      </main>
      <SiteFooter />
    </>
  );
}
