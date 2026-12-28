/**
 * A1 Admin overview (/admin): marketplace numbers, what needs a decision, and the measured
 * results of the five algorithms ("Run all evaluations" stores a new EvalRun per algorithm).
 * GET admin/summary/ · GET admin/algorithm-results/ · POST admin/algorithm-results/run/
 */
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import DashShell from '../../components/DashShell.jsx';
import StatusChip from '../../components/StatusChip.jsx';
import { api } from '../../lib/api.js';

const TYPE = { vendor: ['Vendor', 'a'], match: ['Match', 'a'], flag: ['Flagged', 'r'], refund: ['Refund', 'r'] };
const NAMES = { search: 'Search (algorithm 3)', recommend: 'Recommender (algorithm 1)', compare: 'Offer matching and best pick (algorithm 4)', classify: 'Naive Bayes and price check (algorithm 5)' };

function fmt(value, format) {
  if (value === null || value === undefined) return null;
  if (format === 'share') return `${(value * 100).toFixed(1)}%`;
  if (format === 'points') return `${value > 0 ? '+' : ''}${value} points`;
  return String(value);
}

function compareText(h) {
  if (h.compare_with === null || h.compare_with === undefined) return '';
  if (h.format === 'points') return `for ${h.compare_with}${h.compare_label}`;
  return `vs ${fmt(h.compare_with, h.format)} ${h.compare_label}`;
}

const when = (iso) => new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

/** Nested metrics -> [["matching.at_auto.accuracy", 0.93], ...] without the long arrays. */
function flat(obj, prefix = '') {
  return Object.entries(obj || {}).flatMap(([k, v]) => {
    const key = prefix ? `${prefix}.${k}` : k;
    if (Array.isArray(v)) return [];
    if (v && typeof v === 'object') return flat(v, key);
    return [[key, v]];
  });
}

function Confusion({ c }) {
  if (!c?.confusion?.length) return null;
  return (
    <div className="mt-4 overflow-x-auto">
      <p className="field-label mb-2">Confusion matrix (rows: real category, columns: predicted)</p>
      <table className="tbl min-w-[420px] text-[13px]">
        <thead><tr><th>Real \ predicted</th>{c.labels.map((l, j) => <th key={l} className="text-right" title={l}>{j + 1}</th>)}</tr></thead>
        <tbody>
          {c.confusion.map((row, i) => (
            <tr key={c.labels[i]}>
              <td><b>{i + 1}</b> {c.labels[i]}</td>
              {row.map((n, j) => <td key={j} className={`text-right tabular-nums ${i === j ? 'font-bold' : n ? 'text-bad' : 'text-mute'}`}>{n}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Overview() {
  const [summary, setSummary] = useState(null);
  const [results, setResults] = useState(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    api('/admin/summary/').then(setSummary).catch((e) => setError(e.message));
    api('/admin/algorithm-results/').then(setResults).catch((e) => setError(e.message));
  }, []);

  async function runAll() {
    setRunning(true);
    setError('');
    try {
      setResults(await api('/admin/algorithm-results/run/', { method: 'POST' }));
    } catch (e) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  }

  const s = summary?.stats;
  const errors = results?.errors || {};
  return (
    <DashShell role="admin">
      <div className="mb-[22px]">
        <span className="eyebrow">Marketplace admin</span>
        <h1 className="dash-title mt-2">Overview</h1>
      </div>
      {error && <p role="alert" className="mb-4 font-semibold text-bad">{error}</p>}
      {s && (
        <dl className="mb-8 grid gap-px border border-line bg-line sm:grid-cols-2 lg:grid-cols-4">
          {[['Vendors waiting', s.vendors_waiting], ['Active vendors', s.active_vendors], ['Orders today', s.orders_today], ['Plus members', s.plus_members]].map(([label, value]) => (
            <div key={label} className="bg-white px-5 py-[18px]">
              <dt className="mb-2 text-[11px] font-extrabold uppercase tracking-[.1em] text-mute">{label}</dt>
              <dd className="font-serif text-[38px] leading-none tracking-[-.02em] tabular-nums">{value.toLocaleString('en-IN')}</dd>
            </div>
          ))}
        </dl>
      )}

      <div className="grid items-start gap-[clamp(24px,4vw,48px)] xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
        <section aria-labelledby="decide">
          <h2 id="decide" className="mb-4 font-serif text-[26px] leading-none">Needs your decision</h2>
          {summary && summary.decisions.length === 0 ? (
            <p className="border-t border-line py-8 text-mute">Nothing is waiting.</p>
          ) : (
            <div className="overflow-x-auto border border-line bg-white">
              <table className="tbl min-w-[500px]">
                <thead><tr><th>Item</th><th>Type</th><th><span className="sr-only">Open</span></th></tr></thead>
                <tbody>
                  {summary?.decisions.map((d, i) => (
                    <tr key={`${d.type}-${i}`}>
                      <td><b>{d.label}</b>{d.detail && <small className="mt-0.5 block text-[12.5px] text-mute">{d.detail}</small>}</td>
                      <td><StatusChip tone={TYPE[d.type][1]}>{TYPE[d.type][0]}</StatusChip></td>
                      <td className="text-right"><Link to={d.link} className="underline underline-offset-4">Review</Link></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section aria-labelledby="algos">
          <h2 id="algos" className="mb-4 font-serif text-[26px] leading-none">Algorithm results</h2>
          <div className="border border-line bg-white p-5">
            <ul>
              {results?.headlines.map((h) => (
                <li key={h.label} className="grid grid-cols-[1fr_auto] gap-x-4 border-b border-line py-3 text-[14.5px] last:border-b-0">
                  <span>{h.label}{h.ran_at && <small className="block text-[12px] text-mute">{compareText(h)}</small>}</span>
                  <span className={`text-right tabular-nums ${h.value === null ? 'text-[13px] text-mute' : 'font-bold'}`}>
                    {fmt(h.value, h.format) ?? (errors[h.algorithm] ? 'needs data' : 'run evaluation')}
                  </span>
                </li>
              ))}
            </ul>
            <button type="button" className="btn btn-dark btn-sm mt-4" disabled={running} onClick={runAll}>{running ? 'Running…' : 'Run all evaluations'}</button>
            <p className="mt-2.5 text-[12.5px] text-mute">Results are stored for the final report. Each run is kept, so earlier numbers stay available.</p>
            {Object.keys(errors).length > 0 && (
              <ul className="mt-3 text-[13px] text-bad">
                {Object.entries(errors).map(([a, m]) => <li key={a}><b>{a}:</b> {m}</li>)}
              </ul>
            )}
          </div>
        </section>
      </div>

      {results?.runs.length > 0 && (
        <section aria-labelledby="all" className="mt-10">
          <h2 id="all" className="mb-4 font-serif text-[26px] leading-none">All stored numbers</h2>
          <div className="grid gap-6 lg:grid-cols-2">
            {results.runs.map((r) => (
              <details key={r.algorithm} className="border-t-[1.5px] border-forest pt-3" open={r.algorithm === 'classify'}>
                <summary className="cursor-pointer font-bold">{NAMES[r.algorithm] || r.algorithm} <span className="font-normal text-mute">· {when(r.ran_at)}</span></summary>
                <table className="tbl mt-3 text-[13px]">
                  <tbody>
                    {flat(r.metrics).map(([k, v]) => <tr key={k}><td className="font-mono text-[12px] [overflow-wrap:anywhere]">{k}</td><td className="text-right tabular-nums">{v === null ? '—' : String(v)}</td></tr>)}
                  </tbody>
                </table>
                {r.algorithm === 'classify' && <Confusion c={r.metrics.category} />}
                <p className="mt-3 text-[12px] text-mute">Settings: {flat(r.params).filter(([, v]) => typeof v !== 'object').slice(0, 12).map(([k, v]) => `${k} ${v}`).join(' · ')}</p>
              </details>
            ))}
          </div>
        </section>
      )}
    </DashShell>
  );
}
