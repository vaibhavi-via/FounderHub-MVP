export const API = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000')
  .replace(/\/+$/, '');

export async function apiFetch(url, options = {}) {
  const headers = new Headers(options.headers || {});
  const token = window.sessionStorage.getItem('founderhub_access_token');
  if (token) headers.set('Authorization', `Bearer ${token}`);
  return fetch(url, { ...options, headers });
}
