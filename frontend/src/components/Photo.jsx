/**
 * Product or category photo. With `src` shows the image; without it shows the
 * prototype's tonal two-plane placeholder and a caption naming the shot needed.
 * Aspect ratio is kept either way (4:5 portrait for products).
 */
export const TONES = [
  ['#D4B5A3', '#BF9580'], ['#CBC8BE', '#B4B0A1'], ['#D3C8B2', '#B9A98A'], ['#D9C0B6', '#C29C8F'],
  ['#DCCFA4', '#C5B37E'], ['#BFC7B7', '#A3AE99'], ['#D6C6AC', '#BBA684'], ['#C7CCBA', '#ABB39C'],
];

export function toneFor(text = '') {
  let h = 0;
  for (const ch of text) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return TONES[h % TONES.length];
}

export default function Photo({ src, alt = '', caption, tone, ratio = 'aspect-[4/5]', className = '' }) {
  if (src) {
    return <img src={src} alt={alt} loading="lazy" className={`${ratio} w-full bg-sand-lt object-cover ${className}`} />;
  }
  const [top, bottom] = tone || toneFor(caption || alt);
  return (
    <div role="img" aria-label={alt || caption} className={`relative flex flex-col ${ratio} w-full overflow-hidden ${className}`}>
      <div className="flex-[62]" style={{ background: top }} />
      <div className="flex-[38]" style={{ background: bottom }} />
      {caption && <span className="absolute left-3 top-3 right-3 text-[9.5px] font-bold uppercase tracking-[.08em] text-forest/55">Photo · {caption}</span>}
    </div>
  );
}
