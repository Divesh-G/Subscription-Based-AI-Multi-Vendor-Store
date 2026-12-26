/** V3 Vendor products (/vendor/products): tabs by status with counts, table, edit links. */
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import DashShell from '../../components/DashShell.jsx';
import Photo from '../../components/Photo.jsx';
import StatusChip from '../../components/StatusChip.jsx';
import Tabs from '../../components/Tabs.jsx';
import { api } from '../../lib/api.js';
import { rs } from '../../lib/format.js';

const TABS = [['', 'All', 'all'], ['active', 'Active', 'active'], ['draft', 'Draft', 'draft'], ['flagged', 'Flagged', 'flagged']];
const CHIP = { active: ['Active', 'g'], draft: ['Draft', 'n'], flagged: ['Flagged', 'a'] };

/** "Flagged: category and price" (waiting for admin) or "Sent back: price" (admin returned it to draft). */
function chip(p) {
  const [label, tone] = CHIP[p.status];
  const why = (p.flags || []).map((f) => f.reason).join(' and ');
  if (!why) return [label, tone];
  return p.status === 'flagged' ? [`Flagged: ${why}`, 'a'] : [`Sent back: ${why}`, 'r'];
}

export default function Products() {
  const [status, setStatus] = useState('');
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api(`/vendor/products/${status ? `?status=${status}` : ''}`).then(setData).catch((e) => setError(e.message));
  }, [status]);

  const counts = data?.counts || {};

  return (
    <DashShell role="vendor">
      <div className="mb-[22px] flex flex-wrap items-end justify-between gap-4">
        <h1 className="dash-title">Products</h1>
        <Link to="/vendor/products/new" className="btn btn-solid btn-sm">Add product</Link>
      </div>
      <Tabs label="Product status" value={status} onChange={setStatus} items={TABS.map(([v, l, k]) => ({ value: v, label: `${l} ${counts[k] ?? ''}` }))} />
      {error && <p role="alert" className="font-semibold text-bad">{error}</p>}
      {data && data.results.length === 0 ? (
        <div className="border-t border-line py-14">
          <p className="text-mute">{status ? 'No products with this status.' : 'You have not added any products yet.'}</p>
          {!status && <Link to="/vendor/products/new" className="btn btn-ghost btn-sm mt-5">Add your first product</Link>}
        </div>
      ) : (
        <div className="overflow-x-auto border border-line">
          <table className="tbl min-w-[720px]">
            <thead>
              <tr><th className="w-[76px]"><span className="sr-only">Photo</span></th><th>Product</th><th>Category</th><th className="text-right">Price</th><th className="text-right">Stock</th><th>Status</th><th><span className="sr-only">Actions</span></th></tr>
            </thead>
            <tbody>
              {data?.results.map((p) => {
                const [label, tone] = chip(p);
                return (
                  <tr key={p.id}>
                    <td><div className="w-11"><Photo src={p.image} alt="" caption="" /></div></td>
                    <td><b>{p.title}</b>{p.flags?.length > 0 && <small className="mt-0.5 block text-[12.5px] text-mute">{p.flags.map((f) => f.text).join(' · ')}</small>}</td>
                    <td>{p.category_path}</td>
                    <td className="whitespace-nowrap text-right tabular-nums">{rs(p.price)}</td>
                    <td className={`text-right tabular-nums ${p.stock <= 5 ? 'font-bold text-bad' : ''}`}>{p.stock}</td>
                    <td><StatusChip tone={tone}>{label}</StatusChip></td>
                    <td className="text-right"><Link to={`/vendor/products/${p.id}/edit`} className="underline underline-offset-4">{p.flags?.length ? 'Fix' : 'Edit'}</Link></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </DashShell>
  );
}
