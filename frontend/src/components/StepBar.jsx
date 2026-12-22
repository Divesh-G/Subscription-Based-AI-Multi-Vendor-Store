/** Numbered steps with a bar under each (prototype `.steps`). `current` is 0-based. */
export default function StepBar({ steps, current }) {
  return (
    <ol className="mb-[30px] mt-1.5 grid gap-3 sm:gap-0" style={{ gridTemplateColumns: `repeat(${steps.length}, minmax(0,1fr))` }}>
      {steps.map((s, i) => {
        const state = i < current ? 'border-terra text-forest' : i === current ? 'border-forest text-forest' : 'border-line text-mute';
        return (
          <li key={s} aria-current={i === current ? 'step' : undefined} className={`border-b-[3px] pb-3.5 text-[13.5px] font-bold ${state}`}>
            <small className="mb-1 block text-[11px] font-extrabold tracking-[.1em]">{String(i + 1).padStart(2, '0')}</small>
            {s}
          </li>
        );
      })}
    </ol>
  );
}
