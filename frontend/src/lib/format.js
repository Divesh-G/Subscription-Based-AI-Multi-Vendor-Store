/** Rs. 1,50,000 style (Nepali/Indian digit grouping), no decimals for whole rupees. */
export function rs(value) {
  if (value === null || value === undefined || value === '') return '';
  const n = Number(value);
  return `Rs. ${n.toLocaleString('en-IN', { maximumFractionDigits: n % 1 ? 2 : 0 })}`;
}

/** 'RAM (GB)' from a spec field. */
export function fieldLabel(field) {
  return field.unit ? `${field.label} (${field.unit})` : field.label;
}

/** {colour: 'Black', size: 'M'} -> 'Colour: Black · Size: M' */
export function optionText(options) {
  return Object.entries(options || {}).map(([k, v]) => `${k[0].toUpperCase()}${k.slice(1)}: ${v}`).join(' · ');
}
