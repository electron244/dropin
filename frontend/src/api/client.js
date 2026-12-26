/** The one place that talks to the server. */
export class ApiError extends Error {
  constructor(status, code, message, fields = {}) {
    super(message);
    this.status = status;
    this.code = code;
    this.fields = fields;
  }
}

let onSignedOut = () => {};
export const setSignedOutHandler = (fn) => { onSignedOut = fn; };

export async function request(method, path, { body, query, form, signal } = {}) {
  const params = new URLSearchParams(Object.entries(query ?? {}).filter(([, v]) => v !== undefined && v !== null && v !== '' && v !== false));
  const qs = params.size ? `?${params}` : '';
  let res, text;
  try {
    res = await fetch(`/api${path}${qs}`, {
      method, signal, credentials: 'same-origin',
      headers: { 'X-Musicly': '1', ...(body !== undefined && { 'Content-Type': 'application/json' }) },
      body: form ?? (body === undefined ? undefined : JSON.stringify(body)),
    });
    text = await res.text();
  } catch (e) {
    if (e.name === 'AbortError') throw e;
    throw new ApiError(0, 'offline', 'Cannot reach Musicly. Check your connection and try again.');
  }
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { /* not JSON: handled as a failure below */ }
  if (res.ok) return data;
  if (!data?.error) throw new ApiError(res.status, 'offline', 'Musicly is not answering right now. Try again in a moment.');
  const { code, message, fields = [] } = data.error;
  if (res.status === 401 && code === 'not_authenticated') onSignedOut();
  throw new ApiError(res.status, code, message, Object.fromEntries(fields.map((f) => [f.field, f.message])));
}

export const api = {
  get: (path, query, signal) => request('GET', path, { query, signal }),
  post: (path, body) => request('POST', path, { body }),
  put: (path, body) => request('PUT', path, { body }),
  patch: (path, body) => request('PATCH', path, { body }),
  del: (path) => request('DELETE', path),
  form: (method, path, fields) => {
    const form = new FormData();
    Object.entries(fields).forEach(([k, v]) => form.append(k, v));
    return request(method, path, { form });
  },
};
