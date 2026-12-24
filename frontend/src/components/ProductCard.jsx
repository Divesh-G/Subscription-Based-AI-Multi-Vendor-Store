import { Link } from 'react-router-dom';
import { rs } from '../lib/format.js';
import Photo from './Photo.jsx';
import { RatingLine } from './Stars.jsx';

/** Product in a rail or grid: 4:5 photo, shop eyebrow, title, price. */
export default function ProductCard({ product, className = '' }) {
  return (
    <article className={`group ${className}`}>
      <Link to={`/products/${product.slug}`} className="block">
        <Photo src={product.image} alt={product.title} caption={product.title} />
        <p className="mt-3 text-[10.5px] font-extrabold uppercase tracking-[.12em] text-mute">{product.vendor.shop_name}</p>
        <h3 className="mt-1 text-[15px] font-bold leading-snug group-hover:underline">{product.title}</h3>
        <p className="mt-1.5 text-[14.5px] font-bold">
          {rs(product.price)}
          {product.mrp && Number(product.mrp) > Number(product.price) && (
            <s className="ml-2 text-[13px] font-medium text-mute">{rs(product.mrp)}</s>
          )}
        </p>
        {product.rating_count > 0 && <p className="mt-1"><RatingLine average={product.rating_avg} count={product.rating_count} /></p>}
      </Link>
    </article>
  );
}

/** Four-column rail; every second card is offset down 56 px (DESIGN_SYSTEM.md). */
export function ProductRail({ products }) {
  return (
    <div className="grid grid-cols-2 gap-x-5 gap-y-10 lg:grid-cols-4">
      {products.map((p, i) => (
        <ProductCard key={p.id} product={p} className={i % 2 ? 'lg:mt-14' : ''} />
      ))}
    </div>
  );
}
