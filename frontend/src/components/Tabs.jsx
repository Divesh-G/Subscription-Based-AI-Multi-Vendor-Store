/** Underlined text tabs (prototype `.tabs2`). items: [{ value, label }] */
export default function Tabs({ items, value, onChange, label }) {
  return (
    <div role="tablist" aria-label={label} className="mb-[18px] flex gap-[22px] overflow-x-auto border-b border-line">
      {items.map((t) => {
        const on = t.value === value;
        return (
          <button
            key={t.value}
            type="button"
            role="tab"
            aria-selected={on}
            onClick={() => onChange(t.value)}
            className={`min-h-[44px] shrink-0 whitespace-nowrap py-2.5 text-[14.5px] font-bold ${
              on ? 'text-forest shadow-[0_2px_0_var(--terra)]' : 'text-mute hover:text-forest'
            }`}
          >
            {t.label}
          </button>
        );
      })}
    </div>
  );
}
