import { useState } from 'react';
import { Link, NavLink, useNavigate, useSearchParams } from 'react-router-dom';
import { homeFor, useAuth } from '../auth/AuthContext.jsx';
import { useCart } from '../cart/CartContext.jsx';
import useCategories from '../lib/useCategories.js';
import Logo from './Logo.jsx';

/** C1 header: logo, search, account, Sell on SBMVS, category nav. Bag count shows only when the bag has items. */
export default function SiteHeader() {
  const { user, logout } = useAuth();
  const categories = useCategories();
  const { count } = useCart();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [q, setQ] = useState(params.get('q') || '');

  function search(e) {
    e.preventDefault();
    navigate(q.trim() ? `/search?q=${encodeURIComponent(q.trim())}` : '/search');
  }

  return (
    <header className="border-b border-line">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-3 px-6 py-4">
        <Logo tagline />
        <form role="search" onSubmit={search} className="order-3 flex w-full md:order-none md:w-auto md:flex-1">
          <label htmlFor="site-search" className="sr-only">Search products, shops and categories</label>
          <input id="site-search" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search products, shops and categories" className="inp rounded-r-none border-forest" />
          <button type="submit" className="btn btn-dark btn-sm rounded-l-none px-5">Search</button>
        </form>
        <nav aria-label="Account" className="ml-auto flex items-center gap-3 text-[14.5px] font-semibold md:ml-0">
          {user ? (
            <>
              <Link to={user.role === 'customer' ? '/account' : homeFor(user)} className="hidden px-1 py-3 lg:inline">{user.name || user.email}</Link>
              <button type="button" onClick={logout} className="px-1 py-3 underline-offset-4 hover:underline">Log out</button>
            </>
          ) : (
            <Link to="/login" className="px-1 py-3">Log in</Link>
          )}
          {(!user || user.role === 'customer') && (
            <Link to="/cart" className="px-1 py-3" aria-label={`Bag, ${count} item${count === 1 ? '' : 's'}`}>
              Bag {count > 0 && <span className="ml-0.5 inline-grid min-w-[20px] place-items-center rounded-full bg-terra px-1 text-[11px] font-bold leading-[20px] text-white">{count}</span>}
            </Link>
          )}
          {user?.role !== 'customer' && user?.role !== 'admin' && (
            <Link to={user ? homeFor(user) : '/signup?role=vendor'} className="btn btn-ghost btn-sm">Sell on SBMVS ↗</Link>
          )}
        </nav>
      </div>
      <nav aria-label="Categories" className="border-t border-line">
        <ul className="mx-auto flex max-w-6xl gap-6 overflow-x-auto px-6 text-[14px] font-semibold">
          <li><NavLink to="/search" end className={({ isActive }) => `block whitespace-nowrap border-b-2 py-3 ${isActive && !params.get('category') ? 'border-forest' : 'border-transparent text-[#3b4239]'}`}>All categories</NavLink></li>
          {categories.map((c) => (
            <li key={c.id}>
              <Link to={`/search?category=${c.slug}`} className={`block whitespace-nowrap border-b-2 py-3 ${params.get('category') === c.slug ? 'border-forest' : 'border-transparent text-[#3b4239] hover:text-forest'}`}>
                {c.name}
              </Link>
            </li>
          ))}
          <li className="ml-auto">
            <NavLink to="/plus" className={({ isActive }) => `block whitespace-nowrap border-b-2 py-3 font-bold text-terra ${isActive ? 'border-terra' : 'border-transparent'}`}>Plus</NavLink>
          </li>
        </ul>
      </nav>
    </header>
  );
}
