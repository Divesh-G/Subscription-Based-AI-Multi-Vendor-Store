/**
 * C3 Product detail: gallery, price, variants, specs, description, reviews (Step 6).
 * Trust Score of the shop (badge + "Why this shop is trusted"), "You may also like" (recommender);
 * the compare band (when other shops sell the same item, Step 11). Logged-in customers send their token so the view is recorded.
 */
import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { useAuth } from '../../auth/AuthContext.jsx';
import { useCart } from '../../cart/CartContext.jsx';
import QtyStepper from '../../components/QtyStepper.jsx';
import { ProductRail } from '../../components/ProductCard.jsx';
import Reviews from '../../components/Reviews.jsx';
import { RatingLine } from '../../components/Stars.jsx';
import Photo from '../../components/Photo.jsx';
import SiteFooter from '../../components/SiteFooter.jsx';
import SiteHeader from '../../components/SiteHeader.jsx';
import { api } from '../../lib/api.js';
import { rs } from '../../lib/format.js';
import { TrustBadge, TrustCard } from '../../components/Trust.jsx';

export default function Product() {
  const { slug } = useParams();
  const [similar, setSimilar] = useState([]);
  const [p, setP] = useState(null);
  const [error, setError] = useState('');
  const [active, setActive] = useState(0);
  const [choice, setChoice] = useState({});
  const [qty, setQty] = useState(1);
  const [bagMsg, setBagMsg] = useState(null);
  const [adding, setAdding] = useState(false);
  const { user } = useAuth();
  const { add } = useCart();
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    setP(null);
    setActive(0);
    setChoice({});
    setQty(1);
    setBagMsg(null);
    api(`/products/${slug}/`).then(setP).catch((e) => setError(e.status === 404 ? 'This product is not available.' : e.message));
    setSimilar([]);
    api(`/recommendations/?for=product&product=${encodeURIComponent(slug)}`).then((d) => setSimilar(d.results)).catch(() => setSimilar([]));
  }, [slug]);

  /** After a review is posted, edited or deleted, fetch the new average for the rating line. */
  function refreshRating() {
    api(`/products/${slug}/`, { auth: false }).then((fresh) => setP((old) => ({ ...old, rating_avg: fresh.rating_avg, rating_count: fresh.rating_count })));
  }

  if (error) return (<><SiteHeader /><main className="mx-auto max-w-6xl px-6 py-20"><h1 className="page-title">{error}</h1><Link to="/search" className="btn btn-ghost mt-8">Browse products</Link></main></>);
  if (!p) return (<><SiteHeader /><p className="mx-auto max-w-6xl px-6 py-20 text-mute">Loading…</p></>);

  const images = p.images.length ? p.images : [{ id: 0, url: null }];
  async function addToBag() {
    if (!user) return navigate(`/login?next=${encodeURIComponent(location.pathname)}`);
    const missing = p.variants.find((v) => !choice[v.key]);
    if (missing) return setBagMsg({ ok: false, text: `Choose a ${missing.label.toLowerCase()} first.` });
    setAdding(true);
    try {
      await add(p.id, qty, choice);
      setBagMsg({ ok: true, text: 'Added to your bag.' });
    } catch (e) {
      setBagMsg({ ok: false, text: e.field('qty') || e.field('options') || e.field('product') || e.message });
    } finally {
      setAdding(false);
    }
  }

  const canBuy = !user || user.role === 'customer';
  const off = p.mrp && Number(p.mrp) > Number(p.price) ? Math.round((1 - p.price / p.mrp) * 100) : 0;

  return (
    <>
      <SiteHeader />
      <main className="mx-auto max-w-6xl px-6 pb-20 pt-6">
        <nav aria-label="Breadcrumb" className="mb-6 text-[13px] text-mute">
          {p.category.parent && <><Link to={`/search?category=${p.category.parent.slug}`} className="hover:underline">{p.category.parent.name}</Link> / </>}
          <Link to={`/search?category=${p.category.slug}`} className="hover:underline">{p.category.name}</Link> / <b className="font-bold text-forest">{p.title}</b>
        </nav>
        <div className="grid items-start gap-[clamp(28px,5vw,64px)] lg:grid-cols-[1.1fr_1fr]">
          <div className={`grid gap-3 ${images.length > 1 ? 'grid-cols-[64px_1fr]' : ''}`}>
            {images.length > 1 && (
            <div className="grid content-start gap-2.5">
              {images.map((img, i) => (
                <button key={img.id} type="button" onClick={() => setActive(i)} aria-label={`Photo ${i + 1}`} aria-pressed={i === active} className={`border-[1.5px] ${i === active ? 'border-forest' : 'border-transparent'}`}>
                  <Photo src={img.url} alt="" ratio="aspect-square" />
                </button>
              ))}
            </div>
            )}
            <Photo src={images[active].url} alt={p.title} caption={p.title} />
          </div>

          <div>
            <p className="flex flex-wrap items-center gap-x-4 gap-y-2 text-[14px]">
              <span>Sold by <Link to={`/vendors/${p.vendor.slug}`} className="font-bold underline underline-offset-4">{p.vendor.shop_name}</Link></span>
              <TrustBadge trust={p.vendor.trust} />
            </p>
            <h1 className="mt-3 font-serif text-[clamp(34px,3.6vw,48px)] leading-[1.02] tracking-[-.015em]">{p.title}</h1>
            {p.rating_count > 0 && <p className="mt-3"><RatingLine average={p.rating_avg} count={p.rating_count} href="#reviews" /></p>}
            <p className="mt-5 font-serif text-[44px] leading-none tracking-[-.02em]">
              {rs(p.price)}
              {off > 0 && <><s className="ml-3 font-sans text-[17px] text-mute">{rs(p.mrp)}</s><span className="ml-2 font-sans text-[14px] font-bold text-terra">{off}% off</span></>}
            </p>
            <p className={`mt-3 text-[14px] font-semibold ${p.stock > 0 ? 'text-good' : 'text-bad'}`}>{p.stock > 0 ? (p.stock <= 5 ? `Only ${p.stock} left` : 'In stock') : 'Out of stock'}</p>

            {p.variants.map((v) => (
              <fieldset key={v.key} className="mt-6">
                <legend className="field-label mb-2">{v.label}{choice[v.key] && <span className="ml-2 normal-case tracking-normal text-forest">{choice[v.key]}</span>}</legend>
                <div className="flex flex-wrap gap-2">
                  {v.values.map((val) => (
                    <button key={val} type="button" className="chip" aria-pressed={choice[v.key] === val} onClick={() => setChoice({ ...choice, [v.key]: val })}>{val}</button>
                  ))}
                </div>
              </fieldset>
            ))}

            {canBuy && p.stock > 0 && (
              <div className="mt-7 flex flex-wrap items-center gap-3">
                <QtyStepper value={qty} max={Math.min(p.stock, 10)} onChange={setQty} />
                <button type="button" className="btn btn-solid min-w-[200px] flex-1" onClick={addToBag} disabled={adding}>{adding ? 'Adding…' : 'Add to bag'}</button>
              </div>
            )}
            {bagMsg && (
              <p role="status" className={`mt-3 text-[14px] font-semibold ${bagMsg.ok ? 'text-good' : 'text-bad'}`}>
                {bagMsg.text} {bagMsg.ok && <Link to="/cart" className="underline underline-offset-4">View bag</Link>}
              </p>
            )}

            {p.specs.length > 0 && (
              <section className="mt-10" aria-labelledby="specs">
                <h2 id="specs" className="section-title">Specifications</h2>
                <dl className="border-t-[1.5px] border-forest text-[14.5px]">
                  {p.specs.map((s) => (
                    <div key={s.key} className="grid grid-cols-[150px_1fr] border-b border-line py-2.5">
                      <dt className="text-mute">{s.label}</dt><dd className="font-semibold">{s.value}{s.unit && ` ${s.unit}`}</dd>
                    </div>
                  ))}
                </dl>
              </section>
            )}
            {p.description && (
              <section className="mt-10" aria-labelledby="about">
                <h2 id="about" className="section-title">About this product</h2>
                <p className="whitespace-pre-line text-[15.5px] leading-relaxed text-[#3b4239]">{p.description}</p>
              </section>
            )}
            {p.vendor_trust && (
              <div className="mt-10">
                <TrustCard trust={p.vendor_trust} title="Why this shop is trusted" />
                <p className="mt-3 text-[14px]"><Link to={`/vendors/${p.vendor.slug}`} className="font-bold underline underline-offset-4">Visit {p.vendor.shop_name}</Link></p>
              </div>
            )}
          </div>
        </div>
        {p.offers?.count > 1 && (
          <div className="mt-12 flex flex-wrap items-center justify-between gap-4 border border-forest bg-forest p-5 text-ivory">
            <p className="text-[14.5px]">
              <b className="mr-3 text-[11px] font-extrabold uppercase tracking-[.1em] text-terra-lt">Compare</b>
              <b className="text-[16px]">{p.offers.count} shops sell this, from {rs(p.offers.min_price)}.</b> See which offer is best for you, and why.
            </p>
            <Link to={`/products/${p.slug}/compare`} className="btn btn-solid btn-sm">Compare sellers</Link>
          </div>
        )}
        <Reviews slug={p.slug} onChange={refreshRating} />
        {similar.length > 0 && (
          <section className="mt-16 border-t border-line pt-10" aria-labelledby="similar">
            <h2 id="similar" className="mb-8 font-serif text-[clamp(30px,3.4vw,44px)] leading-none tracking-[-.02em]">You may also <em className="italic text-terra">like</em></h2>
            <ProductRail products={similar} />
          </section>
        )}
      </main>
      <SiteFooter />
    </>
  );
}
