/** Info strip with an eyebrow label (prototype `.note`). */
export default function Note({ title, children, dark = false, tone = '' }) {
  const box = dark ? 'border-forest bg-forest text-ivory' : tone === 'bad' ? 'border-[#e2b8ae] bg-[#FBEDE9]' : 'border-sand bg-sand-lt/60';
  const head = dark ? 'text-terra-lt' : tone === 'bad' ? 'text-bad' : 'text-terra';
  return (
    <div role="status" className={`mb-4 grid grid-cols-[auto_1fr] items-start gap-3 border p-4 text-[14.5px] ${box}`}>
      <b className={`pt-[3px] text-[11px] font-extrabold uppercase tracking-[.1em] ${head}`}>{title}</b>
      <div>{children}</div>
    </div>
  );
}
