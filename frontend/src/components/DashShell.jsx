import { NavLink } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext.jsx';

/**
 * Dashboard layout for vendor and admin: dark left nav + ivory main area.
 * Links without `to` are screens from later build steps; shown but disabled.
 */
const NAV = {
  vendor: [
    { label: 'Overview', to: '/vendor', end: true },
    { label: 'Products', to: '/vendor/products' },
    { label: 'Orders', to: '/vendor/orders' },
    { label: 'Trust Score', to: '/vendor/trust-score' },
  ],
  admin: [
    { label: 'Overview', to: '/admin', end: true },
    { label: 'Vendors', to: '/admin/vendors' },
    { label: 'Match review', to: '/admin/matches' },
    { label: 'Flagged products', to: '/admin/flags' },
    { label: 'Refunds', to: '/admin/refunds' },
    { label: 'Plans and coupons', to: '/admin/plans' },
    { label: 'Category specs', to: '/admin/categories' },
  ],
};

export default function DashShell({ role, children }) {
  const { user, logout } = useAuth();
  return (
    <div className="grid min-h-screen grid-cols-[minmax(0,1fr)] grid-rows-[auto_1fr] lg:grid-cols-[228px_minmax(0,1fr)] lg:grid-rows-1">
      <aside className="flex flex-col bg-forest py-[22px] text-ivory">
        <div className="px-[22px] pb-[22px]">
          <span className="block font-serif text-[28px] leading-none">SBMVS</span>
          <small className="mt-1 block text-[10.5px] font-bold uppercase tracking-[.14em] text-sand">{role}</small>
        </div>
        <nav aria-label={`${role} navigation`} className="flex flex-row flex-wrap lg:flex-col">
          {NAV[role].map((item) =>
            item.to ? (
              <NavLink
                key={item.label}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `flex min-h-[44px] items-center gap-2.5 px-[22px] py-[11px] text-[14.5px] font-semibold ${
                    isActive
                      ? "bg-moss text-white after:ml-auto after:h-[7px] after:w-[7px] after:bg-terra-lt after:content-['']"
                      : 'text-[#d6d3c6] hover:text-white'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ) : (
              <span key={item.label} aria-disabled="true" title="Coming in a later step" className="flex min-h-[44px] items-center px-[22px] py-[11px] text-[14.5px] font-semibold text-[#8f9388]">
                {item.label}
              </span>
            ),
          )}
        </nav>
        <div className="mt-auto flex items-center justify-between gap-3 border-t border-moss px-[22px] pt-3 text-[13px] text-[#b9b6a9] lg:block lg:pt-4">
          <p className="truncate">{user?.email}</p>
          <button type="button" onClick={logout} className="min-h-[44px] font-bold text-ivory underline underline-offset-4 lg:mt-2 lg:min-h-0">Log out</button>
        </div>
      </aside>
      <main className="min-w-0 bg-ivory px-[clamp(18px,3vw,40px)] pb-[50px] pt-7">{children}</main>
    </div>
  );
}
