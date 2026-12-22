import { useId } from 'react';

/** Dashed file picker (prototype `.dz`). Shows the chosen file name. */
export default function DropZone({ label, hint, accept, file, onChange, error, required }) {
  const id = useId();
  return (
    <div className="mb-4">
      <label
        htmlFor={id}
        className={`grid min-h-[80px] cursor-pointer place-items-center border border-dashed bg-white/40 px-4 py-5 text-center text-[14.5px] text-mute hover:border-forest ${
          error ? 'border-bad' : 'border-sand'
        }`}
      >
        <span>
          {file ? <b className="text-forest">{file.name}</b> : label}
          {required && !file && <span aria-hidden="true"> *</span>}
          <small className="mt-1 block text-[12px]">{file ? 'Click to change' : hint}</small>
        </span>
      </label>
      <input id={id} type="file" accept={accept} className="sr-only" onChange={(e) => onChange(e.target.files[0] || null)} />
      {error && <p className="mt-1.5 text-[13px] font-semibold text-bad">{error}</p>}
    </div>
  );
}
