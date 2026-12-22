import { Link } from 'react-router-dom';
import { homeFor, useAuth } from '../auth/AuthContext.jsx';
import Logo from './Logo.jsx';

/** Slim site header for Step 2. The full C1 header (search, bag, category nav) comes in Step 3. */
export default function SiteHeader() {
  const { user, logout } = useAuth();
  return (
    <header className="border-b border-line">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-6 py-4">
        <Logo tagline />
        <nav className="flex items-center gap-3 text-[14.5px] font-semibold">
          {user ? (
            <>
              <Link to={homeFor(user)} className="hidden sm:inline">{user.name || user.email}</Link>
              <button type="button" onClick={logout} className="btn btn-ghost btn-sm">Log out</button>
            </>
          ) : (
            <>
              <Link to="/login" className="px-2 py-3">Log in</Link>
              <Link to="/signup?role=vendor" className="btn btn-ghost btn-sm">Sell on SBMVS ↗</Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
