/**
 * Start an online payment for an order and leave the page.
 * Khalti answers {type: 'redirect', url}; eSewa answers {type: 'form', url, fields},
 * which must be POSTed by the browser, so a hidden form is built and submitted.
 */
import { api } from './api.js';

export async function startPayment(number, provider) {
  followStep(await api(`/payments/${provider}/initiate/`, { method: 'POST', body: { number } }));
}

/** Leave for the gateway: {type: 'redirect', url} or {type: 'form', url, fields}. Used by orders and Plus. */
export function followStep(step) {
  if (step.type === 'redirect') {
    window.location.assign(step.url);
    return;
  }
  const form = document.createElement('form');
  form.method = 'POST';
  form.action = step.url;
  for (const [name, value] of Object.entries(step.fields)) {
    const input = document.createElement('input');
    input.type = 'hidden';
    input.name = name;
    input.value = value;
    form.appendChild(input);
  }
  document.body.appendChild(form);
  form.submit();
}
