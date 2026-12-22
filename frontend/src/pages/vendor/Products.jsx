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
                const [label, tone] = CHIP[p.status];
                return (
                  <tr key={p.id}>
                    <td><div className="w-11"><Photo src={p.image} alt="" caption="" /></div></td>
                    <td className="font-bold">{p.title}</td>
                    <td>{p.category_path}</td>
                    <td className="whitespace-nowrap text-right tabular-nums">{rs(p.price)}</td>
                    <td className={`text-right tabular-nums ${p.stock <= 5 ? 'font-bold text-bad' : ''}`}>{p.stock}</td>
                    <td><StatusChip tone={tone}>{label}</StatusChip></td>
                    <td className="text-right"><Link to={`/vendor/products/${p.id}/edit`} className="underline underline-offset-4">{p.status === 'flagged' ? 'Fix' : 'Edit'}</Link></td>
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
