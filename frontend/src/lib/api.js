/**
 * Small fetch wrapper for the Django API.
 * - Adds the JWT access token.
 * - On a 401, uses the refresh token once to get a new access token and retries;
 *   if the session has ended, retries once without a token (public pages still work).
 * - Throws ApiError with the server's field errors so forms can show them.
 */
const KEYS = { access: 'sbmvs.access', refresh: 'sbmvs.refresh' };

function store() {
  // "Keep me signed in" puts tokens in localStorage; otherwise they end with the tab.
  return localStorage.getItem(KEYS.refresh) ? localStorage : sessionStorage;
}

export const tokens = {
  access: () => store().getItem(KEYS.access),
  refresh: () => store().getItem(KEYS.refresh),
  set({ access, refresh }, remember) {
    const s = remember ? localStorage : sessionStorage;
    if (access) s.setItem(KEYS.access, access);
    if (refresh) s.setItem(KEYS.refresh, refresh);
  },
  setAccess(access) {
    store().setItem(KEYS.access, access);
  },
  clear() {
    [localStorage, sessionStorage].forEach((s) => {
      s.removeItem(KEYS.access);
      s.removeItem(KEYS.refresh);
    });
  },
};

export class ApiError extends Error {
  constructor(status, data) {
    super((data && data.detail) || `Request failed (${status})`);
    this.status = status;
    this.data = data || {};
  }

  /** Message for one form field, or '' if none. */
  field(name) {
    const v = this.data[name];
    return Array.isArray(v) ? v.join(' ') : v || '';
  }
}

async function refreshAccess() {
  const refresh = tokens.refresh();
  if (!refresh) return false;
  const res = await fetch('/api/auth/refresh/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh }),
  });
  if (!res.ok) {
    tokens.clear();
    return false;
  }
  tokens.setAccess((await res.json()).access);
  return true;
}

/**
 * api('/me/')                         GET JSON
 * api('/x/', { method: 'POST', body }) JSON body
 * api('/x/', { method: 'POST', form }) multipart (FormData)
 * api('/x/', { raw: true })           returns the Response (for files)
 */
export async function api(path, { method = 'GET', body, form, auth = true, raw = false } = {}, retried = false) {
  const headers = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (auth && tokens.access()) headers.Authorization = `Bearer ${tokens.access()}`;

  let res;
  try {
    res = await fetch(`/api${path}`, {
      method,
      headers,
      body: form || (body !== undefined ? JSON.stringify(body) : undefined),
    });
  } catch {
    throw new ApiError(0, { detail: 'Cannot reach the server. Check that the backend is running.' });
  }

  if (res.status === 401 && auth && !retried && headers.Authorization) {
    if (await refreshAccess()) return api(path, { method, body, form, auth, raw }, true);
    // The session ended (tokens cleared): try once as a visitor, so public pages still load.
    return api(path, { method, body, form, auth: false, raw }, true);
  }
  if (raw && res.ok) return res;

  const isJson = (res.headers.get('content-type') || '').includes('application/json');
  const data = isJson ? await res.json() : null;
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}
