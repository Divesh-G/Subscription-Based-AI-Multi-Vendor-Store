/** − qty + control (prototype `.qty`). */
export default function QtyStepper({ value, onChange, max = 10, disabled = false, label = 'Quantity' }) {
  return (
    <div role="group" aria-label={label} className="inline-flex border-[1.5px] border-forest">
      <button type="button" className="min-h-[40px] min-w-[40px] font-bold disabled:opacity-40" aria-label="Decrease" disabled={disabled || value <= 1} onClick={() => onChange(value - 1)}>−</button>
      <span className="grid min-w-[38px] place-items-center font-bold tabular-nums" aria-live="polite">{value}</span>
      <button type="button" className="min-h-[40px] min-w-[40px] font-bold disabled:opacity-40" aria-label="Increase" disabled={disabled || value >= max} onClick={() => onChange(value + 1)}>+</button>
    </div>
  );
}
