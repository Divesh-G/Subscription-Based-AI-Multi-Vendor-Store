/**
 * V2 Vendor dashboard (/vendor), Step 2 version: proves an approved vendor can
 * enter the vendor area. Stats, order queue and Trust Score come in Steps 4 and 9.
 */
import { useEffect, useState } from 'react';
import DashShell from '../../components/DashShell.jsx';
import StatusChip from '../../components/StatusChip.jsx';
import { useAuth } from '../../auth/AuthContext.jsx';
import { api } from '../../lib/api.js';

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening';
}

export default function Dashboard() {
  const { user } = useAuth();
  const [shop, setShop] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api('/vendor/summary/').then((d) => setShop(d.shop)).catch((e) => setError(e.message));
  }, []);

  const firstName = (user.name || '').split(' ')[0] || 'there';

  return (
    <DashShell role="vendor">
      <div className="mb-[22px] flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="eyebrow">{shop?.shop_name || user.shop?.shop_name}</span>
          <h1 className="dash-title mt-2">{greeting()}, <em>{firstName}</em></h1>
        </div>
        <StatusChip tone="g">Shop active</StatusChip>
      </div>
      {error && <p role="alert" className="font-semibold text-bad">{error}</p>}
      {shop && (
        <section className="box max-w-2xl">
          <h2 className="box-title">Your shop</h2>
          <dl className="grid grid-cols-[140px_1fr] gap-x-4 gap-y-2.5 text-[14.5px]">
            <dt className="text-mute">Category</dt><dd className="font-semibold">{shop.main_category_label}</dd>
            <dt className="text-mute">Approved on</dt><dd className="font-semibold">{new Date(shop.approved_at).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })}</dd>
            <dt className="text-mute">Shop address</dt><dd className="font-semibold">/vendors/{shop.slug}</dd>
          </dl>
          <p className="mt-4 text-[14px] text-mute">Products, orders and your Trust Score will appear here as they are added.</p>
        </section>
      )}
    </DashShell>
  );
}
