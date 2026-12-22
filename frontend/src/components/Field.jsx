import { useId } from 'react';

/** Label + control + error. Pass `as="select" | "textarea"` or default input. */
export default function Field({ label, error, as = 'input', children, className = '', ...props }) {
  const id = useId();
  const errId = `${id}-err`;
  const Control = as;
  return (
    <div className={`mb-4 grid gap-1.5 ${className}`}>
      <label htmlFor={id} className="field-label">{label}</label>
      <Control
        id={id}
        className="inp"
        aria-invalid={error ? 'true' : undefined}
        aria-describedby={error ? errId : undefined}
        {...props}
      >
        {children}
      </Control>
      {error && <p id={errId} className="text-[13px] font-semibold text-bad">{error}</p>}
    </div>
  );
}
