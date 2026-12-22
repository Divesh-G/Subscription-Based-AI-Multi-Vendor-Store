/**
 * A2 Vendor approvals (/admin/vendors). Tabs by status, table on the left,
 * the selected application on the right with Approve / Reject with reason.
 */
import { useCallback, useEffect, useState } from 'react';
import DashShell from '../../components/DashShell.jsx';
import StatusChip, { VENDOR_STATUS } from '../../components/StatusChip.jsx';
import Tabs from '../../components/Tabs.jsx';
import { api } from '../../lib/api.js';

const TABS = [['pending', 'Waiting'], ['active', 'Active'], ['rejected', 'Rejected']];

function fmtDate(iso) {
  return iso ? new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : '';
}

export default function Vendors() {
  const [status, setStatus] = useState('pending');
  const [list, setList] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async (keepId) => {
    try {
      const data = await api(`/admin/vendors/?status=${status}`);
      setList(data);
      const ids = data.results.map((r) => r.id);
      setSelectedId(ids.includes(keepId) ? keepId : ids[0] ?? null);
    } catch (e) {
      setError(e.message);
    }
  }, [status]);

  useEffect(() => {
    load(null);
  }, [load]);

  const counts = list?.counts || {};

  return (
    <DashShell role="admin">
      <div className="mb-[22px]"><h1 className="dash-title">Vendors</h1></div>
      <Tabs
        label="Application status"
        value={status}
        onChange={setStatus}
        items={TABS.map(([value, label]) => ({ value, label: `${label} ${counts[value] ?? ''}` }))}
      />
      {error && <p role="alert" className="mb-4 font-semibold text-bad">{error}</p>}
      {list && list.results.length === 0 ? (
        <p className="py-10 text-mute">No {TABS.find((t) => t[0] === status)[1].toLowerCase()} applications.</p>
      ) : (
        <div className="grid items-start gap-[clamp(24px,4vw,56px)] xl:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">
          <div className="overflow-x-auto border border-line">
            <table className="tbl">
              <thead>
                <tr><th>Shop</th><th>Category</th><th>Owner</th><th>Applied</th></tr>
              </thead>
              <tbody>
                {list?.results.map((r) => (
                  <tr key={r.id} className={r.id === selectedId ? '[&>td]:bg-sand-lt' : ''}>
                    <td>
                      <button type="button" onClick={() => setSelectedId(r.id)} aria-pressed={r.id === selectedId} className="min-h-[32px] text-left font-bold hover:underline">
                        {r.shop_name}
                      </button>
                    </td>
                    <td>{r.main_category_label}</td>
                    <td>{r.owner_name || '—'}</td>
                    <td className="whitespace-nowrap">{fmtDate(r.applied_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {selectedId && <Application id={selectedId} onDecided={() => load(selectedId)} />}
        </div>
      )}
    </DashShell>
  );
}

function Application({ id, onDecided }) {
  const [app, setApp] = useState(null);
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setApp(null);
    setRejecting(false);
    setReason('');
    setError('');
    api(`/admin/vendors/${id}/`).then(setApp).catch((e) => setError(e.message));
  }, [id]);

  async function decide(kind) {
    setBusy(true);
    setError('');
    try {
      const body = kind === 'reject' ? { reason } : {};
      setApp(await api(`/admin/vendors/${id}/${kind}/`, { method: 'POST', body }));
      setRejecting(false);
      onDecided();
    } catch (e) {
      setError(e.field('reason') || e.message);
    } finally {
      setBusy(false);
    }
  }

  async function openDocument() {
    const tab = window.open('', '_blank');
    try {
      const res = await api(`/admin/vendors/${id}/document/`, { raw: true });
      tab.location = URL.createObjectURL(await res.blob());
    } catch (e) {
      tab.close();
      setError(e.message);
    }
  }

  if (!app) return <div className="box text-mute">{error || 'Loading…'}</div>;
  const [label, tone] = VENDOR_STATUS[app.status];

  return (
    <section className="box" aria-labelledby="app-title">
      <div className="flex items-start justify-between gap-3">
        <h2 className="box-title">Application</h2>
        <StatusChip tone={tone}>{label}</StatusChip>
      </div>
      <h3 id="app-title" className="mb-4 font-serif text-[34px] leading-none">{app.shop_name}</h3>
      <dl className="grid grid-cols-[110px_1fr] gap-x-4 gap-y-2 text-[14.5px] [&>dd]:font-semibold [&>dt]:text-mute">
        <dt>Owner</dt><dd>{app.owner_name || '—'}</dd>
        <dt>Email</dt><dd className="break-all">{app.owner_email}</dd>
        <dt>PAN</dt><dd>{app.pan_no}</dd>
        <dt>Mobile</dt><dd>{app.contact_mobile}</dd>
        <dt>Category</dt><dd>{app.main_category_label}</dd>
        <dt>About</dt><dd>{app.about}</dd>
        <dt>Applied</dt><dd>{fmtDate(app.applied_at)}</dd>
        {app.reviewed_at && (<><dt>Reviewed</dt><dd>{fmtDate(app.reviewed_at)} by {app.reviewed_by}</dd></>)}
        {app.reject_reason && (<><dt>Reason</dt><dd>{app.reject_reason}</dd></>)}
      </dl>
      {app.has_document && (
        <button type="button" onClick={openDocument} className="my-4 grid min-h-[60px] w-full place-items-center border border-dashed border-sand text-[14.5px] text-mute hover:border-forest hover:text-forest">
          Registration document (view)
        </button>
      )}
      {error && <p role="alert" className="mb-3 text-[14px] font-semibold text-bad">{error}</p>}
      {app.status === 'pending' && (
        rejecting ? (
          <div>
            <label htmlFor="reason" className="field-label">Reason (shown to the vendor)</label>
            <textarea id="reason" className="inp mb-3 mt-1.5" value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} autoFocus />
            <div className="flex flex-wrap gap-2.5">
              <button type="button" className="btn btn-dark btn-sm" disabled={busy || !reason.trim()} onClick={() => decide('reject')}>Reject application</button>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setRejecting(false)}>Cancel</button>
            </div>
          </div>
        ) : (
          <div className="flex flex-wrap gap-2.5">
            <button type="button" className="btn btn-solid btn-sm" disabled={busy} onClick={() => decide('approve')}>Approve</button>
            <button type="button" className="btn btn-ghost btn-sm" disabled={busy} onClick={() => setRejecting(true)}>Reject with reason</button>
          </div>
        )
      )}
    </section>
  );
}
