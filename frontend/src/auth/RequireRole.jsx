import { Navigate, useLocation } from 'react-router-dom';
import { homeFor, useAuth } from './AuthContext.jsx';

/**
 * Route guard. Sends anonymous users to /login (then back), and users of the
 * wrong role to their own home. `activeShop` also requires an approved shop.
 */
export default function RequireRole({ role, activeShop = false, children }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) return <p className="p-10 text-mute">Loading…</p>;
  if (!user) {
    const next = encodeURIComponent(location.pathname + location.search);
    return <Navigate to={`/login?next=${next}`} replace />;
  }
  if (user.role !== role) return <Navigate to={homeFor(user)} replace />;
  if (activeShop && user.shop?.status !== 'active') return <Navigate to="/vendor/apply" replace />;
  return children;
}
