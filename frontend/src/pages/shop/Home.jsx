/**
 * C1 Home: hero, category mosaic, "Picked for you" (recommender, GET recommendations/?for=home),
 * new products rail, shops with Trust badges, become a vendor.
 */
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import Photo, { TONES } from '../../components/Photo.jsx';
import { ProductRail } from '../../components/ProductCard.jsx';
import SiteFooter from '../../components/SiteFooter.jsx';
import SiteHeader from '../../components/SiteHeader.jsx';
import { api } from '../../lib/api.js';
import { TrustBadge } from '../../components/Trust.jsx';

// Mosaic layout by top-level slug (grid areas, prototype "Browse the aisles").
const AREAS = { fashion: 'fa', electronics: 'el', home: 'ho', beauty: 'be', groceries: 'gr', sports: 'sp', accessories: 'ac', other: 'ot' };
const SHOTS = {
  fashion: 'Folded textiles on a wooden bench', electronics: 'Earbuds and speaker on slate, top view',
  home: 'Brass bowl on a linen cloth', beauty: 'Soaps and oils, soft side light', groceries: 'Tea tin and honey jars',
  sports: 'Trail pack on a rock', accessories: 'Leather belts and wallets, flat lay', other: 'Stationery and paper goods',
};

function SectionHead({ n, eyebrow, children, link }) {
  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div>
        <p className="eyebrow"><span className="text-terra">{n}</span>&nbsp;&nbsp;{eyebrow}</p>
        <h2 className="mt-3 font-serif text-[clamp(34px,4.2vw,56px)] leading-none tracking-[-.02em] [&_em]:italic">{children}</h2>
      </div>
      {link}
    </div>
  );
}

function ArrowLink({ to, children }) {
  return <Link to={to} className="border-b-[1.5px] border-forest pb-1 text-[14px] font-bold">{children} ↗</Link>;
}

export default function Home() {
  const [data, setData] = useState(null);
  const [picked, setPicked] = useState(null);
  useEffect(() => {
    api('/home/', { auth: false }).then(setData).catch(() => setData({ categories: [], new_products: [], shops: [] }));
    api('/recommendations/?for=home').then(setPicked).catch(() => setPicked(null));
  }, []);
  const personal = picked && picked.strategy !== 'popular';
  const [lead, second] = data?.new_products || [];

  return (
    <>
      <SiteHeader />
      <main>
        {/* Hero */}
        <section className="mx-auto grid max-w-6xl items-center gap-12 px-6 py-16 lg:grid-cols-[1fr_1.05fr]">
          <div>
            <p className="eyebrow text-terra">सबै पसल, एउटै बजार</p>
            <h1 className="mt-5 font-serif text-[clamp(52px,7vw,96px)] leading-[.92] tracking-[-.03em]">
              Many shops.<br /><em className="text-terra">One trusted</em><br />doorstep.
            </h1>
            <p className="mt-6 max-w-[46ch] text-[16px] leading-relaxed text-[#3b4239]">
              Independent shops from across Nepal, each one checked by our team before it sells.
              One bag, many sellers, every order to your door.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-5">
              <a href="#new" className="btn btn-solid">Shop new arrivals ↗</a>
              <ArrowLink to="/signup?role=vendor">Open your own store</ArrowLink>
            </div>
          </div>
          <div className="relative pb-16">
            <div className="ml-auto w-[78%]"><Photo src={lead?.image} alt={lead?.title} caption={lead ? lead.title : 'Hero product, portrait'} /></div>
            <div className="absolute bottom-0 left-0 w-[44%] border-[10px] border-ivory">
              <Photo src={second?.image} alt={second?.title} caption={second ? second.title : 'Detail shot, macro'} ratio="aspect-square" />
            </div>
            {lead && (
              <Link to={`/products/${lead.slug}`} className="absolute bottom-0 right-0 w-[48%] text-[14px]">
                <span className="block font-serif text-[20px] leading-tight">{lead.title}</span>
                <span className="text-mute">{lead.vendor.shop_name}</span>
              </Link>
            )}
          </div>
        </section>

        {/* Category mosaic */}
        <section className="mx-auto max-w-6xl px-6 py-14" aria-labelledby="aisles">
          <SectionHead n="01" eyebrow="Shop by category" link={<ArrowLink to="/search">All categories</ArrowLink>}>
            <span id="aisles">Browse the <em>aisles</em></span>
          </SectionHead>
          <div className="grid gap-2.5 [grid-auto-rows:96px] [grid-template-areas:'fa_el_el_ho''fa_el_el_ho''fa_be_gr_ho''fa_be_gr_sp''ac_ac_ot_ot'] [grid-template-columns:1.25fr_1fr_1fr_1.1fr] max-md:[grid-template-areas:'fa_el''fa_el''ho_be''ho_be''gr_sp''gr_sp''ac_ot'] max-md:[grid-template-columns:1fr_1fr]">
            {(data?.categories || []).filter((c) => AREAS[c.slug]).map((c, i) => {
              const [top, bottom] = TONES[i % TONES.length];
              return (
                <Link key={c.id} to={`/search?category=${c.slug}`} style={{ gridArea: AREAS[c.slug] }} className="group relative flex flex-col overflow-hidden">
                  <div className="flex-[62]" style={{ background: top }} />
                  <div className="flex-[38]" style={{ background: bottom }} />
                  <span className="absolute left-3 top-3 text-[9.5px] font-bold uppercase tracking-[.08em] text-forest/55">Photo · {SHOTS[c.slug]}</span>
                  <span className="absolute bottom-3 left-4 right-4">
                    <span className="block font-serif text-[clamp(20px,2.2vw,30px)] leading-none group-hover:underline">{c.name}</span>
                    {c.name_np && <span className="font-np text-[12px] text-forest/70">{c.name_np}</span>}
                  </span>
                </Link>
              );
            })}
          </div>
        </section>

        {/* Picked for you (algorithm 1) */}
        {picked?.results.length > 0 && (
          <section className="mx-auto max-w-6xl px-6 py-14" aria-labelledby="picked-title">
            <SectionHead n="02" eyebrow={personal ? 'Picked for you' : 'Popular now'}>
              <span id="picked-title">{personal ? <>Chosen for <em>you</em></> : <>What people <em>buy</em> here</>}</span>
            </SectionHead>
            <ProductRail products={picked.results} />
            <p className="mt-4 text-[13px] text-mute">
              {personal ? 'Based on what you viewed, added and bought, and on what similar customers chose.' : 'The most bought and liked products. Log in and browse to get your own picks.'}
            </p>
          </section>
        )}

        {/* New products */}
        <section id="new" className="mx-auto max-w-6xl scroll-mt-6 px-6 py-14" aria-labelledby="new-title">
          <SectionHead n="03" eyebrow="New this week" link={<ArrowLink to="/search">View all</ArrowLink>}>
            <span id="new-title">Fresh from <em>our</em> shops</span>
          </SectionHead>
          {data && data.new_products.length === 0 ? (
            <p className="border-t border-line py-10 text-mute">No products yet. Approved shops can add products from their vendor portal.</p>
          ) : (
            <ProductRail products={data?.new_products.slice(0, 8) || []} />
          )}
        </section>

        {/* Shops */}
        {data?.shops.length > 0 && (
          <section className="border-y border-line bg-white/50" aria-labelledby="shops-title">
            <div className="mx-auto grid max-w-6xl gap-10 px-6 py-16 lg:grid-cols-[0.8fr_2fr]">
              <div>
                <p className="eyebrow"><span className="text-terra">04</span>&nbsp;&nbsp;Independent stores</p>
                <h2 id="shops-title" className="mt-3 font-serif text-[clamp(34px,4vw,52px)] leading-none tracking-[-.02em]">Shops with a <em>name</em> and a record</h2>
                <p className="mt-5 text-[14.5px] text-[#3b4239]">Every store is approved by our team before it can sell.</p>
              </div>
              <ul className="border-t border-forest">
                {data.shops.map((s) => (
                  <li key={s.slug} className="grid items-center gap-4 border-b border-line py-5 sm:grid-cols-[52px_1.1fr_1.4fr_auto]">
                    <span className="grid h-[52px] w-[52px] place-items-center bg-forest font-serif text-[22px] italic text-ivory">{s.shop_name.slice(0, 2)}</span>
                    <div>
                      <p className="flex items-center gap-3 font-serif text-[24px] leading-none">{s.shop_name} <TrustBadge trust={s.trust} label={false} size="sm" /></p>
                      <p className="mt-1.5 text-[10.5px] font-extrabold uppercase tracking-[.12em] text-mute">{s.category} · {s.product_count} product{s.product_count === 1 ? '' : 's'}</p>
                    </div>
                    <p className="line-clamp-3 text-[13.5px] text-[#3b4239]">{s.about}</p>
                    <ArrowLink to={`/vendors/${s.slug}`}>Visit store</ArrowLink>
                  </li>
                ))}
              </ul>
            </div>
          </section>
        )}

        {/* Become a vendor */}
        <section className="mx-auto grid max-w-6xl items-center gap-12 px-6 py-20 lg:grid-cols-[1.1fr_1fr]" aria-labelledby="bv-title">
          <div>
            <p className="eyebrow"><span className="text-terra">05</span>&nbsp;&nbsp;For makers and shop owners</p>
            <h2 id="bv-title" className="mt-3 font-serif text-[clamp(40px,5vw,68px)] leading-[.95] tracking-[-.02em]">Open a store.<br /><em>Keep your brand.</em></h2>
            <p className="mt-5 max-w-[46ch] text-[15.5px] text-[#3b4239]">Sell to customers across Nepal under your own shop name. We handle the marketplace so you can run the shop.</p>
            <ol className="mt-8 grid gap-x-8 gap-y-4 border-t border-line pt-6 text-[14.5px] font-semibold sm:grid-cols-2">
              {['Products, orders and sales in one dashboard', 'A Trust Score that lets good shops stand out', 'Khalti, eSewa and cash on delivery supported', 'Your products compared fairly with other sellers'].map((t, i) => (
                <li key={t} className="flex gap-3"><span className="font-serif text-[22px] italic leading-none text-terra">{i + 1}</span>{t}</li>
              ))}
            </ol>
            <Link to="/signup?role=vendor" className="btn btn-solid mt-9">Become a vendor ↗</Link>
          </div>
          <Photo caption="Shop owner packing an order at a workbench" />
        </section>

        {/* Trust strip */}
        <section aria-label="Why shop here" className="border-t border-line">
          <ul className="mx-auto grid max-w-6xl sm:grid-cols-2 lg:grid-cols-4">
            {[['Verified vendors', 'Each shop is approved by our team before it can sell.'], ['Reliable delivery', 'Follow every order from packed to delivered.'], ['Pay your way', 'Khalti, eSewa or cash on delivery.'], ['Real support', 'People, not bots, answer your questions.']].map(([t, d]) => (
              <li key={t} className="border-line px-6 py-8 lg:border-l lg:first:border-l-0">
                <p className="text-[14.5px] font-extrabold">{t}</p>
                <p className="mt-1.5 text-[13.5px] text-mute">{d}</p>
              </li>
            ))}
          </ul>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
