import { Link } from 'react-router-dom';
/**
 * Step 1 placeholder. Shows the Atelier tokens working: ivory ground, forest
 * ink, serif display with one italic terracotta word, hairline rules, and the
 * Devanagari tagline. Replaced by C1 Home in a later step.
 */
import SiteHeader from '../components/SiteHeader.jsx';

const SWATCHES = [
  ['forest', 'bg-forest'], ['moss', 'bg-moss'], ['ivory', 'bg-ivory'], ['terra', 'bg-terra'],
  ['terra-lt', 'bg-terra-lt'], ['sand', 'bg-sand'], ['sand-lt', 'bg-sand-lt'], ['line', 'bg-line'],
  ['mute', 'bg-mute'], ['good', 'bg-good'], ['warn', 'bg-warn'], ['bad', 'bg-bad'],
];

export default function Placeholder() {
  return (
    <>
    <SiteHeader />
    <main className="mx-auto max-w-5xl px-6 pb-16">

      <section className="grid gap-10 border-b border-line py-16 md:grid-cols-[2fr_1fr]">
        <div>
          <p className="eyebrow text-mute">Placeholder home</p>
          <h1 className="mt-4 font-serif text-6xl leading-[1.05]">
            Many shops, one <em className="text-terra">market</em>.
          </h1>
          <p className="mt-6 max-w-prose text-[16px] text-mute">
            The real home page (C1) is built in Step 3. Log in, or sign up as a
            vendor to open a shop.
          </p>
          <div className="mt-8 flex gap-3">
            <Link to="/login" className="btn btn-solid">Log in</Link>
            <Link to="/signup?role=vendor" className="btn btn-ghost">Sell on SBMVS</Link>
          </div>
        </div>
        <dl className="self-end text-sm">
          {[['Trust Score', '86', 'text-good border-good'], ['New shop', '64', 'text-warn border-warn'], ['Low', '52', 'text-bad border-bad']].map(([label, n, cls]) => (
            <div key={label} className="flex items-center justify-between border-t border-line py-3">
              <dt className="text-mute">{label}</dt>
              <dd className={`rounded border px-2 font-bold ${cls}`}>{n}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section id="tokens" className="py-12">
        <p className="eyebrow text-mute">Colour tokens</p>
        <ul className="mt-6 grid grid-cols-3 gap-x-6 gap-y-4 sm:grid-cols-6">
          {SWATCHES.map(([name, cls]) => (
            <li key={name}>
              <div className={`h-14 rounded border border-line ${cls}`} />
              <span className="mt-2 block text-xs font-semibold">{name}</span>
            </li>
          ))}
        </ul>
      </section>
    </main>
    </>
  );
}
