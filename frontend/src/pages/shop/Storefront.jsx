/**
 * C11 Vendor storefront (/vendors/:slug): shop header, Trust Score breakdown and the shop's
 * products (GET vendors/:slug/ and GET search/?vendor=:slug for the grid).
 */
import { useEffect, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import ProductCard from '../../components/ProductCard.jsx';
import SiteFooter from '../../components/SiteFooter.jsx';
import SiteHeader from '../../components/SiteHeader.jsx';
import { RatingLine } from '../../components/Stars.jsx';
import { TrustCard } from '../../components/Trust.jsx';
import { api } from '../../lib/api.js';

const SORTS = [['new', 'Newest'], ['price_asc', 'Price: low to high'], ['price_desc', 'Price: high to low']];

export default function Storefront() {
  const { slug } = useParams();
  const [params, setParams] = useSearchParams();
  const [shop, setShop] = useState(null);
  const [missing, setMissing] = useState(false);
  const [page, setPage] = useState(null);
  const [items, setItems] = useState([]);
  const sort = params.get('sort') || 'new';

  useEffect(() => {
    api(`/vendors/${slug}/`, { auth: false }).then(setShop).catch(() => setMissing(true));
  }, [slug]);

  useEffect(() => {
    api(`/search/?vendor=${encodeURIComponent(slug)}&sort=${sort}`, { auth: false }).then((d) => { setPage(d); setItems(d.results); });
  }, [slug, sort]);

  async function more() {
    const next = new URL(page.next);
    const d = await api(next.pathname.replace(/^\/api/, '') + next.search, { auth: false });
    setPage(d);
    setItems((x) => [...x, ...d.results]);
  }

  if (missing) {
    return (
      <>
        <SiteHeader />
        <main className="mx-auto max-w-6xl px-6 py-24 text-center">
          <h1 className="page-title">Shop not found</h1>
          <p className="mt-4 text-mute">This shop is not open on SBMVS right now. <Link to="/search" className="underline">Browse all products</Link></p>
        </main>
        <SiteFooter />
      </>
    );
  }

  const since = shop?.approved_at ? new Date(shop.approved_at).getFullYear() : null;
  return (
    <>
      <SiteHeader />
      <div className="border-b border-line bg-white">
        <div className="mx-auto grid max-w-6xl items-center gap-[clamp(20px,4vw,56px)] px-6 py-10 md:grid-cols-[auto_minmax(0,1.2fr)_minmax(0,1fr)]">
          {shop?.logo
            ? <img src={shop.logo} alt="" className="h-[120px] w-[120px] object-cover" />
            : <span className="grid h-[120px] w-[120px] place-items-center bg-forest font-serif text-[50px] italic text-ivory" aria-hidden="true">{shop?.shop_name.slice(0, 2)}</span>}
          <div>
            <p className="eyebrow">{shop?.category}</p>
            <h1 className="page-title mt-3">{shop?.shop_name || ' '}</h1>
            {shop?.about && <p className="mt-4 max-w-[46ch] text-[15px] text-[#3b4239]">{shop.about}</p>}
            <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[13.5px] text-mute">
              {since && <span>Approved seller since {since}</span>}
              {shop?.rating.count > 0 && <RatingLine average={shop.rating.average} count={shop.rating.count} />}
            </p>
          </div>
          {shop && <TrustCard trust={shop.trust} />}
        </div>
      </div>
      <main className="mx-auto max-w-6xl px-6 pb-20 pt-10">
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4 border-b border-line pb-4">
          <h2 className="font-serif text-[28px] leading-none">All products <small className="ml-2 font-sans text-[14px] font-semibold text-mute">{page ? `${page.count} item${page.count === 1 ? '' : 's'}` : ''}</small></h2>
          <label className="flex items-center gap-2 text-[14px] font-semibold">
            Sort
            <select className="inp h-[40px] w-auto" value={sort} onChange={(e) => setParams(e.target.value === 'new' ? {} : { sort: e.target.value })}>
              {SORTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
        </div>
        {page && items.length === 0 ? <p className="py-16 text-center text-mute">This shop has no products on sale right now.</p> : (
          <div className="grid grid-cols-2 gap-x-5 gap-y-10 md:grid-cols-3 lg:grid-cols-4">
            {items.map((p) => <ProductCard key={p.id} product={p} />)}
          </div>
        )}
        {page?.next && <div className="mt-12 text-center"><button type="button" className="btn btn-ghost" onClick={more}>Show more</button></div>}
      </main>
      <SiteFooter />
    </>
  );
}
