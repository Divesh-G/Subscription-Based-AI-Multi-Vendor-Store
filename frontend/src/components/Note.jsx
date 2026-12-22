/** Info strip with an eyebrow label (prototype `.note`). */
export default function Note({ title, children, dark = false }) {
  return (
    <div
      role="status"
      className={`mb-4 grid grid-cols-[auto_1fr] items-start gap-3 border p-4 text-[14.5px] ${
        dark ? 'border-forest bg-forest text-ivory' : 'border-sand bg-sand-lt/60'
      }`}
    >
      <b className={`pt-[3px] text-[11px] font-extrabold uppercase tracking-[.1em] ${dark ? 'text-terra-lt' : 'text-terra'}`}>{title}</b>
      <div>{children}</div>
    </div>
  );
}
