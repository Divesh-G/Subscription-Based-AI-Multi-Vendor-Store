import { Link } from 'react-router-dom';
import useCategories from '../lib/useCategories.js';

/** Footer with the big wordmark. */
export default function SiteFooter() {
  const categories = useCategories();
  return (
    <footer className="bg-forest text-ivory">
      <div className="mx-auto max-w-6xl px-6 pb-8 pt-14">
        <div className="flex flex-wrap items-end justify-between gap-6 border-b border-moss pb-8">
          <p className="font-serif text-[clamp(80px,17vw,200px)] leading-[.8] tracking-[-.04em]">SBMVS</p>
          <p className="font-np text-[20px] text-sand">सबै पसल, एउटै बजार</p>
        </div>
        <div className="grid gap-8 py-10 text-[14.5px] sm:grid-cols-3">
          <div>
            <h2 className="mb-4 text-[11.5px] font-extrabold uppercase tracking-[.14em] text-sand">Marketplace</h2>
            <ul className="space-y-2.5">
              <li><Link to="/search" className="hover:underline">Shop all</Link></li>
              {categories.slice(0, 4).map((c) => <li key={c.id}><Link to={`/search?category=${c.slug}`} className="hover:underline">{c.name}</Link></li>)}
            </ul>
          </div>
          <div>
            <h2 className="mb-4 text-[11.5px] font-extrabold uppercase tracking-[.14em] text-sand">Sell with us</h2>
            <ul className="space-y-2.5">
              <li><Link to="/signup?role=vendor" className="hover:underline">Become a vendor</Link></li>
              <li><Link to="/login" className="hover:underline">Seller login</Link></li>
            </ul>
          </div>
          <div>
            <h2 className="mb-4 text-[11.5px] font-extrabold uppercase tracking-[.14em] text-sand">Find us</h2>
            <p className="text-[#cfcbbd]">Kathmandu, Nepal</p>
          </div>
        </div>
        <p className="border-t border-moss pt-6 text-[12.5px] text-[#b9b6a9]">© {new Date().getFullYear()} SBMVS. A Project III build, Nepal Kasthamandap College.</p>
      </div>
    </footer>
  );
}
